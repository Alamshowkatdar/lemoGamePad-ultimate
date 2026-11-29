#!/usr/bin/env python3
"""
lemoGamePad ultimate (by Alam showkat) - turns your Android phone into a
PS3-style gamepad.

The phone sends compact UDP packets (see protocol below); this program feeds
them into a real virtual gamepad: ViGEmBus on Windows, or the kernel's
uinput/evdev interface on Linux. Games see a normal controller with analog
sticks, pressure-sensitive triggers and rumble.

Protocol (little endian)
------------------------
header (12 bytes):  magic "VPAD" | ver u8 | type u8 | seq u16 | token u32

  type 1 INPUT   : header + buttons u32 + lx i16 + ly i16 + rx i16 + ry i16
                   + l2 u8 + r2 u8 + battery u8 + pad u8
  type 2 DISCOVER: header (broadcast to find servers)
  type 3 OFFER   : header + name_len u8 + name utf8 + pad_type u8
                   + ip_count u8 + ip_count * 4 bytes (IPv4, added in 1.3)
  type 5 PING    : header + client_clock u32 (ms)
  type 6 PONG    : header + same u32 echoed back
  type 7 RUMBLE  : header + small_motor u8 + large_motor u8
  type 8 SLOT_REQUEST: header + target pad u8 (1..8)
  type 9 SLOT_ASK   : header + request_id u32 + requester pad u8
  type 10 SLOT_VOTE : header + request_id u32 + accept u8
  type 11 SLOT_RESULT: header + request_id u32 + code u8 + pad u8

1.6.9 adds types 8-11. They are optional: an old app ignores them, and a
request to a client that cannot answer simply times out, so the protocol stays
backward compatible.

Button bits (PS3 naming) are defined in BUTTON_BITS below.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import os
import queue
import secrets
import select
import shutil
import signal
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Optional

from web_ui import WebGamepadServer, build_tls_context
from wifi_qr import detect as detect_wifi, prepare_private_png

MAGIC = b"VPAD"
VERSION = 1

MSG_INPUT = 1
MSG_DISCOVER = 2
MSG_OFFER = 3
MSG_PING = 5
MSG_PONG = 6
MSG_RUMBLE = 7
MSG_SLOT_REQUEST = 8
MSG_SLOT_ASK = 9
MSG_SLOT_VOTE = 10
MSG_SLOT_RESULT = 11
MSG_PARTY_LOCK = 12

SLOT_ACCEPTED = 1
SLOT_DECLINED = 2
SLOT_TIMEOUT = 3
SLOT_UNAVAILABLE = 4
SLOT_CANCELLED = 5

HEADER = struct.Struct("<4sBBHI")
INPUT = struct.Struct("<4sBBHIIhhhhBBBB")  # 28 bytes
INPUT_SIZE = INPUT.size

# PS3 button layout -> bit index
BUTTON_BITS = {
    "select": 0,
    "l3": 1,
    "r3": 2,
    "start": 3,
    "up": 4,
    "right": 5,
    "down": 6,
    "left": 7,
    "l2": 8,
    "r2": 9,
    "l1": 10,
    "r1": 11,
    "triangle": 12,
    "circle": 13,
    "cross": 14,
    "square": 15,
    "ps": 16,
}


@dataclass
class InputState:
    buttons: int = 0
    lx: int = 0
    ly: int = 0
    rx: int = 0
    ry: int = 0
    l2: int = 0
    r2: int = 0
    battery: int = 255
    seq: int = 0

    def pressed(self, name: str) -> bool:
        return bool(self.buttons >> BUTTON_BITS[name] & 1)

    def is_neutral(self) -> bool:
        return (
            self.buttons == 0
            and self.lx == 0
            and self.ly == 0
            and self.rx == 0
            and self.ry == 0
            and self.l2 == 0
            and self.r2 == 0
        )


@dataclass
class Peer:
    token: int = 0
    addr: tuple = ("", 0)
    name: str = "phone"
    label: str = "phone"
    slot: int = -1
    last_packet: float = 0.0
    last_seen: float = 0.0
    packet_count: int = 0
    rate: float = 0.0
    battery: int = 255
    seq: int = 0
    lost: int = 0
    released: bool = False
    rate_mark: int = 0
    rate_mark_time: float = 0.0
    # Browser pads do not have a UDP address to send rumble to; this callback
    # pushes the motor speeds down their WebSocket instead. None for phones.
    web_send: Optional[object] = None
    # Last input sequence actually pushed into the virtual pad. UDP can deliver
    # packets late or twice; applying an older state after a newer one is what
    # players feel as a one-frame "snap back".
    applied_seq: Optional[int] = None
    last_apply: float = 0.0
    # After the PC moves a player by accepting a swap (or an immediate move to
    # a free pad), the phone's next input packet still names the old pad. The
    # old pad is now empty, so honouring that stale request would bounce the
    # player straight back. Ignore slot requests for a moment until the result
    # has reached the client.
    move_guard: float = 0.0
    # The pad this player was just moved away from. The first input frames
    # written before the result arrived still name it; ignore those until the
    # client asks for a different slot (or this short guard expires, so an
    # older client that only speaks input can still deliberately move back).
    stale_slot: int = 0
    stale_until: float = 0.0

    def describe(self) -> str:
        return f"{self.name} @ {self.addr[0]}"


@dataclass
class SwapRequest:
    """One player asking another for their pad; both must agree."""

    id: int
    requester: "Peer"
    target: "Peer"
    from_slot: int
    to_slot: int
    created_at: float
    last_ask: float = 0.0
    asks: int = 0


class WindowsVirtualPad:
    """Virtual pad backed by ViGEmBus, the Windows kernel driver."""

    MAX_UPDATE_RETRIES = 3

    def __init__(self, kind: str, on_rumble=None):
        self.kind = kind
        self.ok = False
        self.pad = None
        self.vg = None
        self.on_rumble = on_rumble
        self.rumble_error = ""
        self.error = ""
        self._update_failures = 0
        self._lock = threading.Lock()
        self._last = InputState()
        with self._lock:
            self._create_pad_locked()

    def _create_pad_locked(self) -> bool:
        """Create (or recreate) the ViGEm pad; caller holds _lock."""
        try:
            import vgamepad as vg
        except Exception as exc:  # pragma: no cover
            self.error = f"vgamepad not available ({exc})"
            self.ok = False
            return False

        try:
            pad = vg.VDS4Gamepad() if self.kind == "ds4" else vg.VX360Gamepad()
            self.pad = pad
            self.vg = vg
            self.rumble_error = ""
            self._register_rumble(vg)
            self.ok = True
            self.error = ""
            return True
        except Exception as exc:  # pragma: no cover
            self.error = (
                f"could not create virtual pad ({exc}). "
                "Is ViGEmBus installed and is the driver running?"
            )
            self.pad = None
            self.ok = False
            return False

    def _close_pad_locked(self) -> None:
        """Unplug the current pad without re-entering _lock."""
        pad, self.pad = self.pad, None
        self.ok = False
        if pad is None:
            return
        # vgamepad has no close(): __del__ removes and frees the ViGEm target
        # when the last reference goes away. Drop the stored ctypes callback
        # first so no self-reference keeps the pad alive past this call.
        try:
            pad.unregister_notification()
        except Exception:
            pass
        try:
            pad.cmp_func = None
        except Exception:
            pass
        del pad

    def _write_pad_locked(self, s: InputState) -> None:
        if self.kind == "ds4":
            self._apply_ds4(self.pad, s)
        else:
            self._apply_x360(self.pad, s)
        self.pad.update()

    def _register_rumble(self, vg):
        # vgamepad's notification callback receives the motor speeds directly:
        #   X360: (client, target, large_motor, small_motor, led_number, user_data)
        #   DS4 : (client, target, large_motor, small_motor, lightbar_color, user_data)
        try:
            if self.kind == "ds4":
                self.pad.register_notification(self._ds4_notification)
            else:
                self.pad.register_notification(self._x360_notification)
        except Exception as exc:
            self.rumble_error = str(exc) or exc.__class__.__name__

    def _x360_notification(self, client, target, large_motor, small_motor, led, user_data):  # pragma: no cover
        try:
            if self.on_rumble:
                self.on_rumble(small_motor, large_motor)
        except Exception:
            pass

    def _ds4_notification(self, client, target, large_motor, small_motor, lightbar, user_data):  # pragma: no cover
        try:
            if self.on_rumble:
                self.on_rumble(small_motor, large_motor)
        except Exception:
            pass

    def close(self) -> None:
        """Unplug the pad so Windows drops the device node instead of keeping
        a ghost "Unknown" controller after the server exits."""
        with self._lock:
            self._close_pad_locked()

    def apply(self, s: InputState) -> None:
        if not self.ok:
            self._last = s
            return
        with self._lock:
            try:
                self._write_pad_locked(s)
                # A clean frame ends the burst; only consecutive failures with
                # no successful update in between should exhaust the retries.
                self._update_failures = 0
            except Exception as exc:  # pragma: no cover
                print(f"\n[!] pad update failed: {exc}")
                self._update_failures += 1
                if self._update_failures <= self.MAX_UPDATE_RETRIES:
                    # A transient driver hiccup must not permanently kill the
                    # pad. Replug once per retry, then resend this same frame.
                    failures = self._update_failures
                    self._close_pad_locked()
                    if self._create_pad_locked():
                        try:
                            self._write_pad_locked(s)
                            self._update_failures = 0
                        except Exception as retry_exc:
                            print(f"\n[!] pad retry failed: {retry_exc}")
                            self._update_failures = failures
                else:
                    self.ok = False
                    self.error = f"virtual pad updates keep failing ({exc})"
            self._last = s

    def _apply_x360(self, p, s: InputState) -> None:
        vg = self.vg
        b = vg.XUSB_BUTTON
        mapping = {
            "cross": b.XUSB_GAMEPAD_A,
            "circle": b.XUSB_GAMEPAD_B,
            "square": b.XUSB_GAMEPAD_X,
            "triangle": b.XUSB_GAMEPAD_Y,
            "l1": b.XUSB_GAMEPAD_LEFT_SHOULDER,
            "r1": b.XUSB_GAMEPAD_RIGHT_SHOULDER,
            "l3": b.XUSB_GAMEPAD_LEFT_THUMB,
            "r3": b.XUSB_GAMEPAD_RIGHT_THUMB,
            "select": b.XUSB_GAMEPAD_BACK,
            "start": b.XUSB_GAMEPAD_START,
            "ps": b.XUSB_GAMEPAD_GUIDE,
            "up": b.XUSB_GAMEPAD_DPAD_UP,
            "down": b.XUSB_GAMEPAD_DPAD_DOWN,
            "left": b.XUSB_GAMEPAD_DPAD_LEFT,
            "right": b.XUSB_GAMEPAD_DPAD_RIGHT,
        }
        for name, btn in mapping.items():
            if s.pressed(name):
                p.press_button(btn)
            else:
                p.release_button(btn)

        # L2/R2 are analog on a PS3 pad; on the virtual X360 pad they are triggers.
        # The bit is kept in sync so a quick tap still registers.
        l2 = max(s.l2, 255 if s.pressed("l2") else 0)
        r2 = max(s.r2, 255 if s.pressed("r2") else 0)
        p.left_trigger_float(l2 / 255.0)
        p.right_trigger_float(r2 / 255.0)
        p.left_joystick_float(_axis(s.lx), _axis(s.ly))
        p.right_joystick_float(_axis(s.rx), _axis(s.ry))

    def _apply_ds4(self, p, s: InputState) -> None:
        vg = self.vg
        b = vg.DS4_BUTTONS
        mapping = {
            "cross": b.DS4_BUTTON_CROSS,
            "circle": b.DS4_BUTTON_CIRCLE,
            "square": b.DS4_BUTTON_SQUARE,
            "triangle": b.DS4_BUTTON_TRIANGLE,
            "l1": b.DS4_BUTTON_SHOULDER_LEFT,
            "r1": b.DS4_BUTTON_SHOULDER_RIGHT,
            "l2": b.DS4_BUTTON_TRIGGER_LEFT,
            "r2": b.DS4_BUTTON_TRIGGER_RIGHT,
            "l3": b.DS4_BUTTON_THUMB_LEFT,
            "r3": b.DS4_BUTTON_THUMB_RIGHT,
            "select": b.DS4_BUTTON_SHARE,
            "start": b.DS4_BUTTON_OPTIONS,
        }
        for name, btn in mapping.items():
            if s.pressed(name):
                p.press_button(btn)
            else:
                p.release_button(btn)

        # PS button lives in a separate "special buttons" namespace in vgamepad.
        special = vg.DS4_SPECIAL_BUTTONS
        if s.pressed("ps"):
            p.press_special_button(special.DS4_SPECIAL_BUTTON_PS)
        else:
            p.release_special_button(special.DS4_SPECIAL_BUTTON_PS)

        d = vg.DS4_DPAD_DIRECTIONS
        up, down = s.pressed("up"), s.pressed("down")
        left, right = s.pressed("left"), s.pressed("right")
        if up and right:
            direction = d.DS4_BUTTON_DPAD_NORTHEAST
        elif up and left:
            direction = d.DS4_BUTTON_DPAD_NORTHWEST
        elif down and right:
            direction = d.DS4_BUTTON_DPAD_SOUTHEAST
        elif down and left:
            direction = d.DS4_BUTTON_DPAD_SOUTHWEST
        elif up:
            direction = d.DS4_BUTTON_DPAD_NORTH
        elif down:
            direction = d.DS4_BUTTON_DPAD_SOUTH
        elif left:
            direction = d.DS4_BUTTON_DPAD_WEST
        elif right:
            direction = d.DS4_BUTTON_DPAD_EAST
        else:
            direction = d.DS4_BUTTON_DPAD_NONE
        p.directional_pad(direction)

        p.left_trigger_float(max(s.l2, 255 if s.pressed("l2") else 0) / 255.0)
        p.right_trigger_float(max(s.r2, 255 if s.pressed("r2") else 0) / 255.0)
        # InputState uses positive = up, like XInput and the phone's touch stick.
        # vgamepad writes the float straight into the DS4 report's bThumbL/RY,
        # where 0 = up and 255 = down, so Y needs flipping for DS4 only. Without
        # this, SDL/game auto-mapping for a PS4 controller reads up as down.
        p.left_joystick_float(_axis(s.lx), -_axis(s.ly))
        p.right_joystick_float(_axis(s.rx), -_axis(s.ry))


def _axis(value: int) -> float:
    """Convert a signed 16 bit axis value to the -1..1 range ViGEm expects."""
    if value >= 0:
        return min(value / 32767.0, 1.0)
    return max(value / 32768.0, -1.0)


def _seq_newer(seq: int, previous: Optional[int]) -> bool:
    """
    True when a 16 bit sequence number is newer than the last one applied.

    The compare wraps at 65536, so a phone can run for hours without its
    sequence counter confusing the receiver. Anything more than half the
    range away is treated as a restart instead of a forward step.
    """
    if previous is None:
        return True
    delta = (int(seq) - int(previous)) & 0xFFFF
    return 0 < delta < 0x8000


def _raise_thread_priority() -> None:
    """
    Ask the OS to schedule the UDP loop ahead of background work.

    Screen capture and JPEG encoding are the heaviest things this process does
    and they run on other threads. Without this, a busy PC can delay the input
    thread by several milliseconds, which is exactly the jitter this pass is
    meant to remove. Both calls are best effort: a restricted shell or a
    locked-down Windows session may refuse them.
    """
    if os.name == "nt":
        try:
            import ctypes

            k32 = ctypes.windll.kernel32
            # THREAD_PRIORITY_HIGHEST == 2 (the normal priority is 0).
            k32.SetThreadPriority(k32.GetCurrentThread(), 2)
        except Exception:
            pass
        return
    try:
        os.nice(-5)
    except Exception:
        pass


def _begin_high_res_timer() -> None:
    """
    Windows rounds sleeps and timeouts up to ~15.6 ms by default. The screen
    stream paces itself with ``time.sleep``, so on a machine without a game
    running that granularity turns 20 fps into 12 fps and adds jitter to the
    receive timeout. Requesting 1 ms resolution is what most game servers do.
    """
    global _high_res_timer_active
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.winmm.timeBeginPeriod(1)
        _high_res_timer_active = True
    except Exception:
        pass


def _end_high_res_timer() -> None:
    """Release the 1 ms timer request so the PC can idle normally again."""
    global _high_res_timer_active
    if os.name != "nt" or not _high_res_timer_active:
        return
    try:
        import ctypes

        ctypes.windll.winmm.timeEndPeriod(1)
    except Exception:
        pass
    _high_res_timer_active = False


_high_res_timer_active = False


class _MissingPad:
    """Stands in when a platform backend cannot even be imported."""

    def __init__(self, kind: str, on_rumble=None, error: str = ""):
        self.kind = kind
        self.ok = False
        self.pad = None
        self.on_rumble = on_rumble
        self.rumble_error = ""
        self.error = error or "virtual gamepad backend unavailable"
        self._last = InputState()

    def apply(self, state: InputState) -> None:
        self._last = state

    def close(self) -> None:
        pass


def create_virtual_pad(kind: str, on_rumble=None):
    """
    Return this platform's virtual gamepad implementation.

    Windows keeps using ViGEmBus through ``vgamepad``. Linux creates a standard
    evdev device through ``/dev/uinput`` (see ``linux_pad.py``), which needs no
    kernel module of its own. The import is lazy so neither platform pulls in
    the other's dependencies.
    """
    if sys.platform.startswith("linux"):
        try:
            from linux_pad import LinuxVirtualPad
        except Exception as exc:  # pragma: no cover - broken installation
            return _MissingPad(
                kind,
                on_rumble,
                error=(
                    f"could not load the Linux virtual pad ({exc}). "
                    "Run: sudo sh pc/linux/install-linux.sh"
                ),
            )
        return LinuxVirtualPad(kind, on_rumble=on_rumble)
    return WindowsVirtualPad(kind, on_rumble=on_rumble)


class PadSlot:
    """
    One virtual controller slot. Up to eight phones can share a PC; each gets
    its own pad, created when the slot is assigned and unplugged when the
    player moves away or leaves. Only occupied slots appear as gamepads.
    """

    def __init__(self, index: int, kind: str, on_rumble):
        self.index = index
        self.kind = kind
        self.on_rumble = on_rumble
        self.peer: Optional["Peer"] = None
        self.pad = None  # WindowsVirtualPad or LinuxVirtualPad
        # The pad backend re-reports the current motor speeds periodically, so
        # keep the last value to avoid duplicate packets to the phone. A per-slot
        # lock keeps state updates and their outgoing packets in order: a late
        # refresh must never re-send a level the game has already stopped.
        self.rumble_state = (0, 0)
        self.rumble_lock = threading.Lock()

    def ensure_pad(self):
        if self.pad is None:
            self.pad = create_virtual_pad(self.kind, on_rumble=self._rumble)
        return self.pad

    def _rumble(self, small: int, large: int) -> None:
        if self.on_rumble:
            self.on_rumble(self, small, large)

    def release(self) -> None:
        """Neutralise the pad without unplugging it (brief idle phones)."""
        if self.pad is not None:
            try:
                self.pad.apply(InputState())
            except Exception:
                pass

    def close(self) -> None:
        """Unplug the pad so the OS stops listing an unused controller."""
        pad, self.pad = self.pad, None
        if pad is None:
            return
        try:
            pad.apply(InputState())
        except Exception:
            pass
        try:
            pad.close()
        except Exception:
            pass

    def reset(self) -> None:
        self.release()
        self.peer = None
        self.rumble_state = (0, 0)


# ---------------------------------------------------------------- screen capture
#
# Windows and X11 grab the screen with mss. A native Wayland session does not
# let ordinary programs read the screen (mss only sees XWayland windows, often
# as black), so on Wayland the server asks a screenshot tool for each frame.
# Set LEMO_CAPTURE=mss|grim|spectacle|gnome-screenshot to force one backend.

_WAYLAND_TOOLS = (
    # name, argv ("{file}" is replaced by a temp path), writes image to stdout?
    ("grim", ["grim", "-t", "ppm", "-"], True),  # Sway, Hyprland, wlroots, COSMIC
    ("spectacle", ["spectacle", "-b", "-n", "-f", "-o", "{file}"], False),  # KDE Plasma
    ("gnome-screenshot", ["gnome-screenshot", "-f", "{file}"], False),  # GNOME (best effort)
)

_WAYLAND_HELP = (
    "install grim (Sway/Hyprland/wlroots), spectacle (KDE) or gnome-screenshot (GNOME), "
    "or log in with an X11 session"
)


def linux_session_type() -> str:
    """'wayland', 'x11' or '' (unknown / headless)."""
    kind = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if kind in ("wayland", "x11"):
        return kind
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return ""


class _MssCapture:
    """Windows and X11: grab the primary monitor with mss."""

    name = "mss"

    def __init__(self) -> None:
        import mss
        from PIL import Image

        self._image = Image
        self._grabber = getattr(mss, "MSS", mss.mss)()
        # monitors[0] is the union of every screen, [1] is the primary.
        if len(self._grabber.monitors) < 2:
            self._grabber.close()
            raise RuntimeError("no monitor found (headless session?)")
        self._monitor = self._grabber.monitors[1]

    def grab(self):
        shot = self._grabber.grab(self._monitor)
        return self._image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    def close(self) -> None:
        try:
            self._grabber.close()
        except Exception:
            pass


class _CommandCapture:
    """Wayland: run a screenshot command for every frame."""

    def __init__(self, name: str, argv: list, to_stdout: bool) -> None:
        self.name = name
        self._argv = argv
        self._to_stdout = to_stdout
        self._tmp = ""
        if not to_stdout:
            fd, self._tmp = tempfile.mkstemp(prefix="lemo-shot-", suffix=".png")
            os.close(fd)

    def grab(self):
        from PIL import Image

        argv = [arg.replace("{file}", self._tmp) for arg in self._argv]
        proc = subprocess.run(
            argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8, check=False
        )
        if proc.returncode != 0:
            tail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(f"{self.name} exited with {proc.returncode}" + (f": {tail[-1]}" if tail else ""))
        if self._to_stdout:
            data = proc.stdout
        else:
            with open(self._tmp, "rb") as handle:
                data = handle.read()
        if not data:
            raise RuntimeError(f"{self.name} returned no image")
        img = Image.open(io.BytesIO(data))
        img.load()
        return img.convert("RGB")

    def close(self) -> None:
        if self._tmp:
            try:
                os.remove(self._tmp)
            except OSError:
                pass


def open_screen_capture():
    """Return (capture, notes) for the first backend that really produces a frame."""
    forced = os.environ.get("LEMO_CAPTURE", "").strip().lower()
    session = linux_session_type() if sys.platform.startswith("linux") else ""
    tools = {name: (argv, to_stdout) for name, argv, to_stdout in _WAYLAND_TOOLS}

    if forced:
        order = [forced]
    elif session == "wayland":
        order = [name for name, argv, _ in _WAYLAND_TOOLS if shutil.which(argv[0])] + ["mss"]
    else:
        order = ["mss"]

    problems = []
    for name in order:
        capture = None
        try:
            if name == "mss":
                capture = _MssCapture()
            elif name in tools:
                argv, to_stdout = tools[name]
                if not shutil.which(argv[0]):
                    raise RuntimeError("not installed")
                capture = _CommandCapture(name, argv, to_stdout)
            else:
                raise RuntimeError("unknown backend")
            capture.grab()  # probe now, so a broken tool is skipped before any phone connects
            notes = list(problems)
            if name == "mss" and session == "wayland":
                notes.append("Wayland session: mss only sees XWayland windows (" + _WAYLAND_HELP + ")")
            return capture, notes
        except Exception as exc:
            problems.append(f"{name}: {exc}")
            if capture is not None:
                capture.close()

    hint = f" - {_WAYLAND_HELP}" if session == "wayland" else ""
    raise RuntimeError("; ".join(problems) + hint)


class VideoClient:
    """One PiP viewer with a latest-frame queue and a negotiated quality profile."""

    def __init__(self, server: "VideoServer", sock: socket.socket, addr: tuple, quality: str = "balanced"):
        self.server = server
        self.sock = sock
        self.addr = addr
        self.quality = quality
        self.queue: "queue.Queue[bytes]" = queue.Queue(maxsize=1)
        self.alive = True

    def start(self) -> None:
        threading.Thread(
            target=self._run,
            name=f"lemo-video-{self.addr[0]}",
            daemon=True,
        ).start()

    def offer(self, frame: bytes) -> None:
        if not self.alive:
            return
        try:
            while True:
                self.queue.get_nowait()
        except queue.Empty:
            pass
        try:
            self.queue.put_nowait(frame)
        except queue.Full:
            pass

    def close(self) -> None:
        self.alive = False
        try:
            self.sock.close()
        except OSError:
            pass

    def _send_frame(self, frame: bytes) -> bool:
        """
        Send one length-prefixed frame without ever corrupting the stream.

        ``socket.sendall`` can time out after writing part of the buffer. The
        old code then continued with the next frame, so that frame's 4-byte
        length prefix landed in the middle of the truncated JPEG and every
        later frame was misparsed. A partial write is therefore fatal for this
        viewer; the phone reconnects and starts from a clean frame boundary.
        """
        view = memoryview(frame)
        sent = 0
        while sent < len(view):
            try:
                count = self.sock.send(view[sent:])
            except socket.timeout:
                if sent:
                    raise
                return False
            if count <= 0:
                raise OSError("socket closed while sending")
            sent += count
        return True

    def _run(self) -> None:
        try:
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            # Bound kernel buffering so slow phones don't accumulate seconds of
            # stale video behind the one-frame application queue.
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 32 * 1024)
            # Long enough for a weak Wi-Fi / USB link to drain one frame.
            self.sock.settimeout(5.0)
            while self.alive and self.server.running:
                try:
                    frame = self.queue.get(timeout=1.0)
                except queue.Empty:
                    continue
                try:
                    if not self._send_frame(frame):
                        continue
                except socket.timeout:
                    # Part of a frame is already on the wire; stop now rather
                    # than let the next frame's header corrupt the stream.
                    break
                except OSError:
                    break
        finally:
            self.close()
            self.server.drop_client(self)


class VideoServer:
    """
    Streams length-prefixed JPEG frames over TCP. Phones may request low,
    balanced or high quality independently. Each viewer has a one-frame queue,
    so a slow phone cannot hold up capture or other viewers.
    """

    QUALITY_IDS = {0: "low", 1: "balanced", 2: "high"}

    def __init__(
        self,
        port: int,
        fps: int = 60,
        width: int = 480,
        quality: int = 42,
        max_viewers: int = 4,
    ):
        self.port = port
        # 60 fps is the smoothness-first ceiling. Allowing a higher CLI value
        # would only make the capture loop encode frames the phone cannot show.
        self.fps = max(1, min(fps, 60))
        # All three profiles are derived from this balanced width. HIGH is
        # 1.25x, LOW is 0.625x, so keeping the base moderate leaves headroom for
        # a steady 60 fps encode instead of dropping frames at 1080p.
        self.width = max(160, min(width, 1280))
        self.quality = max(20, min(quality, 90))
        self.max_viewers = max(1, max_viewers)
        self.enabled = False
        # Fatal listener/backend setup errors stay sticky. A transient grab
        # failure is tracked separately so it cannot mask a failed TCP bind.
        self.error = ""
        self.capture_error = ""
        self.capture_backend = ""
        self.running = False
        self._thread: Optional[threading.Thread] = None
        self._capture: Optional[threading.Thread] = None
        self._server: Optional[socket.socket] = None
        self._client_lock = threading.Lock()
        self._clients: list[VideoClient] = []
        self._handshakes = 0

    @property
    def viewers(self) -> int:
        with self._client_lock:
            return len(self._clients)

    @property
    def problem(self) -> str:
        """Any current reason the screen stream cannot be offered."""
        return self.error or self.capture_error

    def _profile_options(self, profile: str) -> tuple[int, int, int]:
        """All profiles target the same 60 fps cadence; only sharpness varies."""
        if profile == "low":
            return (
                self.fps,
                max(160, round(self.width * 0.625)),
                max(20, self.quality - 12),
            )
        if profile == "high":
            return (
                self.fps,
                min(1280, round(self.width * 1.25)),
                min(75, self.quality + 10),
            )
        return self.fps, self.width, self.quality

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.running = True
        self._thread = threading.Thread(target=self._serve, name="lemo-video", daemon=True)
        self._thread.start()
        self._capture = threading.Thread(target=self._capture_loop, name="lemo-video-capture", daemon=True)
        self._capture.start()

    def stop(self) -> None:
        self.running = False
        with self._client_lock:
            clients, self._clients = self._clients, []
        for client in clients:
            client.close()
        try:
            if self._server is not None:
                self._server.close()
        except OSError:
            pass
        self._server = None

    def drop_client(self, client: VideoClient) -> None:
        with self._client_lock:
            if client in self._clients:
                self._clients.remove(client)
                print(f"[video] viewer disconnected ({client.addr[0]})")

    # ------------------------------------------------------------------ socket
    def _serve(self) -> None:
        try:
            from PIL import Image  # noqa: F401
        except Exception as exc:  # pragma: no cover
            self.error = f"screen capture needs pillow ({exc})"
            return

        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("0.0.0.0", self.port))
            srv.listen(8)
            srv.settimeout(0.5)
            self._server = srv
        except OSError as exc:
            self.error = f"video port {self.port} unavailable ({exc})"
            try:
                srv.close()
            except Exception:
                pass
            return

        self.enabled = True
        while self.running:
            try:
                client_sock, addr = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            # The hello read below takes up to 0.25 s. Doing it inline let one
            # client that connects and stays silent stall every other viewer,
            # so each connection gets its own short-lived handshake thread.
            with self._client_lock:
                full = len(self._clients) >= self.max_viewers
                if not full and self._handshakes < self.max_viewers + 2:
                    self._handshakes += 1
                else:
                    full = True
            if full:
                try:
                    client_sock.close()
                except OSError:
                    pass
                continue

            threading.Thread(
                target=self._handshake,
                args=(client_sock, addr),
                name=f"lemo-video-hello-{addr[0]}",
                daemon=True,
            ).start()

    def _handshake(self, client_sock: socket.socket, addr: tuple) -> None:
        try:
            # New phones send LGVQ + a profile byte. Older apps send nothing;
            # after a short timeout they keep receiving the legacy defaults.
            profile = "balanced"
            client_sock.settimeout(0.25)
            hello = bytearray()
            try:
                while len(hello) < 5:
                    chunk = client_sock.recv(5 - len(hello))
                    if not chunk:
                        break
                    hello.extend(chunk)
            except socket.timeout:
                pass
            except OSError:
                client_sock.close()
                return

            if len(hello) == 5 and hello[:4] == b"LGVQ":
                profile_id = hello[4]
                profile = self.QUALITY_IDS.get(profile_id, "balanced")
                resolved_id = next(
                    (key for key, name in self.QUALITY_IDS.items() if name == profile),
                    1,
                )
                try:
                    # Negative frame length is reserved for the one-time
                    # quality acknowledgement; ordinary frames are positive.
                    # Echo the profile actually used, not an unknown request.
                    client_sock.sendall(struct.pack(">iB", -1, resolved_id))
                except OSError:
                    client_sock.close()
                    return

            try:
                client_sock.settimeout(None)
            except OSError:
                client_sock.close()
                return

            client = VideoClient(self, client_sock, addr, profile)
            with self._client_lock:
                if len(self._clients) >= self.max_viewers:
                    client_sock.close()
                    return
                self._clients.append(client)
            print(f"[video] phone viewing the PC screen from {addr[0]} ({profile})")
            client.start()
        finally:
            with self._client_lock:
                self._handshakes = max(0, self._handshakes - 1)

    def _capture_loop(self) -> None:
        try:
            from PIL import Image
        except Exception as exc:  # pragma: no cover
            self.error = f"screen capture needs pillow ({exc})"
            print(f"  !! {self.error}")
            return

        # Capture and JPEG encoding are on this thread; ask the OS to schedule
        # it ahead of background work just like the UDP input loop.
        _raise_thread_priority()
        # BOX is roughly 40% faster than BILINEAR when downscaling a full
        # 1080p grab, which is the difference between a steady 60 fps and 40.
        resampling = getattr(Image, "Resampling", Image).BOX
        frame_index = 0
        deadline = time.monotonic()
        last_target_fps = 0

        try:
            capture, notes = open_screen_capture()
        except Exception as exc:  # pragma: no cover - headless/RDP/Wayland
            self.error = f"screen capture unavailable ({exc})"
            print(f"  !! {self.error}")
            return
        self.capture_backend = capture.name
        for note in notes:
            print(f"  !! screen capture: {note}")

        try:
            while self.running:
                with self._client_lock:
                    clients = list(self._clients)
                if not clients:
                    # Nobody is watching: do not burn CPU capturing.
                    time.sleep(0.2)
                    frame_index = 0
                    deadline = time.monotonic()
                    last_target_fps = 0
                    continue

                groups: dict[str, list[VideoClient]] = {}
                for client in clients:
                    groups.setdefault(client.quality, []).append(client)
                options = {profile: self._profile_options(profile) for profile in groups}
                target_fps = max(item[0] for item in options.values())
                interval = 1.0 / target_fps
                if target_fps != last_target_fps:
                    deadline = time.monotonic()
                    last_target_fps = target_fps

                # Fixed cadence: sleep to the next 1/60 s slot instead of
                # measuring the previous frame and sleeping the remainder.
                # After a stall, jump to a future slot rather than firing a
                # burst of stale frames that the phone would only discard.
                now = time.monotonic()
                if now < deadline:
                    wait = deadline - now
                    # Sleeping to the exact deadline leaves ~1 ms of scheduler
                    # slack on Linux, enough to turn 60 fps into 55. Sleep until
                    # 2 ms out, then spin the final slice.
                    if wait > 0.003:
                        time.sleep(wait - 0.002)
                    while time.monotonic() < deadline:
                        pass
                else:
                    missed = int((now - deadline) / interval) + 1
                    deadline += missed * interval

                try:
                    img = capture.grab()
                    # A transient recovery must not clear a fatal listener or
                    # capture-backend error recorded during startup.
                    if self.capture_error:
                        self.capture_error = ""
                    frame_index += 1

                    for profile, viewers in groups.items():
                        profile_fps, width, jpeg_quality = options[profile]
                        # Distribute lower-rate profiles evenly across
                        # capture ticks without rounding 12 fps down to 9.
                        if (frame_index * profile_fps) // target_fps <= ((frame_index - 1) * profile_fps) // target_fps:
                            continue

                        variant = img
                        if img.width > width:
                            height = max(1, round(img.height * width / img.width))
                            variant = img.resize((width, height), resampling)

                        buffer = io.BytesIO()
                        variant.save(
                            buffer,
                            format="JPEG",
                            quality=jpeg_quality,
                            subsampling=2,
                            optimize=False,
                        )
                        payload = buffer.getvalue()
                        packet = struct.pack(">I", len(payload)) + payload
                        for client in viewers:
                            client.offer(packet)
                except Exception as exc:  # pragma: no cover
                    message = f"screen capture failed ({exc})"
                    if message != self.capture_error:
                        self.capture_error = message
                        print(f"  !! {message}")
                    time.sleep(0.5)
                    deadline = time.monotonic()
                    continue

                deadline += interval
                lateness = time.monotonic() - deadline
                if lateness > interval:
                    skipped = int(lateness / interval) + 1
                    deadline += skipped * interval
        finally:
            capture.close()

def qr_payload(ip: str, port: int, name: str, auto: bool = False) -> str:
    values = {"h": ip, "p": port, "n": name}
    if auto:
        # Guest code: the app goes to AUTO and the PC picks the next free pad.
        values["a"] = 1
    query = urllib.parse.urlencode(values)
    return f"vpad://connect?{query}"


def _make_qr(payload: str):
    """Build a QR object, raising ImportError when qrcode is missing."""
    import qrcode

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    return qr


def print_qr_block(payload: str, out_dir: str, filename: str,
                   link_label: str = "Pairing link",
                   hide_payload: bool = False) -> bool:
    """
    Draw [payload] as a QR in the console, save it as [filename], and print the
    link. Returns False when the optional qrcode/Pillow packages are missing.
    """
    try:
        qr = _make_qr(payload)
    except Exception as exc:  # pragma: no cover - optional dependency
        print(f"  QR code unavailable ({exc}). Install with: pip install qrcode pillow")
        if hide_payload:
            print(f"  {link_label}: QR unavailable; password hidden")
        return False

    print()
    try:
        qr.print_ascii(invert=True)
    except Exception:
        pass

    try:
        img = qr.make_image(fill_color="black", back_color="white")
        png = os.path.join(out_dir, filename)
        if hide_payload:
            # The Wi-Fi QR carries the plaintext PSK; restrict it before the
            # first byte is written, not just afterwards.
            prepare_private_png(png)
        img.save(png)
        if hide_payload:
            try:
                os.chmod(png, 0o600)
            except OSError:
                pass
        print(f"  QR image saved: {png}")
    except Exception as exc:  # pragma: no cover
        print(f"  could not save QR image: {exc}")

    if hide_payload:
        print(f"  {link_label}: scan this first, then the browser/app QR")
    else:
        print(f"  {link_label}: {payload}")
    return True


def print_qr(ip: str, port: int, name: str, out_dir: str) -> bool:
    """Draws a scannable QR in the console and saves a PNG for each address."""
    safe = ip.replace(":", "-").replace(".", "_")
    return print_qr_block(
        qr_payload(ip, port, name),
        out_dir,
        f"lemoGamePad-qr-{safe}.png",
        "Pairing link",
    )


def save_qr_png(payload: str, path: str) -> bool:
    """Write one QR PNG; returns False when qrcode/Pillow is unavailable."""
    try:
        qr = _make_qr(payload)
        qr.make_image(fill_color="black", back_color="white").save(path)
        return True
    except Exception:  # pragma: no cover - optional dependency
        return False


class Server:
    """
    UDP control server for up to eight phones at once.

    Phones are keyed by their 32 bit token, which they keep for the whole
    session, so a phone that drops off and comes back reuses the same peer. Each
    peer owns one [PadSlot]. A slot's virtual pad is created when it is assigned
    and unplugged when the player moves away or leaves, so switching to P2 does
    not leave an idle P1 connected as a second gamepad.

    P1 is the party host seat: the first phone owns it, and if P1 swaps pads the
    host role follows the new occupant.

    Eight is the supported maximum and the default. Windows' XInput API still
    exposes only four pads; with the default ``x360`` backend, slots 5-8
    automatically use the DualShock 4/HID backend so they remain usable by
    DirectInput/Raw Input games and emulators. XInput-only games stay capped at
    four, which is a Windows limit rather than a server limit.
    """

    # The CLI/storage limit. Raising it further needs no protocol change, but
    # XInput's four-controller ceiling makes more than eight pads impractical.
    MAX_PHONES = 8

    PEER_TIMEOUT = 8.0
    STATUS_INTERVAL = 0.5
    HOUSEKEEPING_INTERVAL = 0.2
    # How long a player has to answer a swap popup before it expires.
    SWAP_TIMEOUT = 10.0
    # The ask is resent until answered; UDP may drop one or two datagrams.
    SWAP_ASK_INTERVAL = 1.5
    # Late request retries must not reopen a popup the player just declined.
    SWAP_COOLDOWN = 2.0
    # Input frames written before a move result got back still name the old
    # pad. Ignore that exact request for this long; it comfortably outlives a
    # LAN round trip without blocking a deliberate move back for long.
    STALE_SLOT_GUARD = 5.0
    # How long select() waits with no traffic before housekeeping runs again.
    SOCKET_TIMEOUT = 0.25
    # Upper bound on datagrams handled in one wakeup. A bounded drain keeps a
    # flood (or a bad Wi-Fi link replaying packets) from starving housekeeping.
    MAX_DRAIN = 512
    # A token may move to a different source address once its old address has
    # been silent for this long. Same-IP port changes are accepted at once.
    # Without this grace any LAN host that learns a token could hijack a live
    # controller slot with one spoofed packet.
    ADDRESS_GRACE = 1.5

    @staticmethod
    def _slot_kinds(pad_kind: str, count: int, windows: Optional[bool] = None) -> list:
        """
        Backend name for each controller slot.

        Windows' XInput API exposes exactly four pads, so on Windows a request
        for more than four phones keeps Xbox 360 pads for P1-P4 and switches
        P5-P8 to the DualShock 4/HID backend. Those extra pads still appear to
        DirectInput/Raw Input games and emulators; XInput-only games remain
        capped at four by Windows itself. Linux has no such ceiling, so every
        slot keeps the requested backend.

        [windows] exists so the choice can be tested on any platform.
        """
        if windows is None:
            windows = os.name == "nt"
        kinds = [pad_kind] * count
        if windows and pad_kind == "x360" and count > 4:
            for index in range(4, count):
                kinds[index] = "ds4"
        return kinds

    def __init__(
        self,
        port: int,
        pad_kind: str,
        release_after: float = 1.5,
        video_port: Optional[int] = None,
        video_fps: int = 60,
        video_width: int = 480,
        video_quality: int = 42,
        video_enabled: bool = True,
        qr_enabled: bool = True,
        wifi_qr: bool = False,
        max_phones: int = 8,
        web_port: Optional[int] = None,
        web_enabled: bool = True,
        web_key: str = "",
        web_tls_context=None,
        web_plain_port: Optional[int] = None,
        web_android_tls_context=None,
    ):
        self.port = port
        self.pad_kind = pad_kind
        self.release_after = release_after
        self.max_phones = max(1, min(int(max_phones), self.MAX_PHONES))
        self.slot_kinds = self._slot_kinds(pad_kind, self.max_phones)
        self.lock = threading.RLock()
        # Serialises pad creation/removal. Only the main loop changes which
        # slots have a live device, after taking this lock and reading the
        # dirty flag set by input/web threads.
        self._pad_lock = threading.Lock()
        self._pads_dirty = False
        self.peers: dict[int, Peer] = {}
        self.slots = [
            PadSlot(index, self.slot_kinds[index], self._slot_rumble)
            for index in range(self.max_phones)
        ]
        # Create the first pad up front so a missing driver is reported in the
        # banner instead of the first time a phone presses a button.
        with self._pad_lock:
            self.slots[0].ensure_pad()

        self.qr_enabled = qr_enabled
        self.wifi_qr = wifi_qr
        self.web_port = int(web_port) if web_port else port + 2
        self.web_key = web_key or secrets.token_urlsafe(6)
        self.web_tls = bool(web_tls_context)
        self.web_android_tls = bool(web_android_tls_context)
        # The main port serves iOS; the second port is Android's own pad. It can
        # be plain HTTP or carry a separate certificate.
        self.web_plain_port = (
            int(web_plain_port)
            if web_plain_port
            else (
                self.web_port + 1
                if (self.web_tls or self.web_android_tls) and self.web_port < 65535
                else 0
            )
        )
        self.web: Optional[WebGamepadServer] = None
        if web_enabled:
            self.web = WebGamepadServer(
                self.web_port,
                self.web_key,
                on_input=self._web_input,
                on_ping=self._web_ping,
                on_close=self._drop_web_peer,
                on_token=self._new_web_token,
                on_swap=self._web_swap,
                on_vote=self._web_vote,
                on_lock=self._web_lock,
                party_state=self._party_state,
                log=self._log,
                server_name=socket.gethostname()[:32],
                max_players=self.max_phones,
                screen_info=self._screen_info,
                tls_context=web_tls_context,
                plain_port=self.web_plain_port,
                android_tls_context=web_android_tls_context,
            )
        self.video = None
        if video_enabled:
            # The phone assumes "control port + 1" unless the user overrides it.
            self.video = VideoServer(
                video_port if video_port else port + 1,
                fps=video_fps,
                width=video_width,
                quality=video_quality,
                max_viewers=self.max_phones,
            )
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            # Refuse a second instance instead of silently sharing the port.
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # On Linux/BSD, SO_REUSEADDR lets a second server bind the same UDP
        # port and split the phone's packets between two processes, so it is
        # deliberately not set here.
        try:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError:
            pass
        # The default receive buffer is 64 KB. A 250 Hz phone stream is tiny,
        # but a Wi-Fi retransmit can deliver a burst at once and a full buffer
        # silently drops the newest input. Ask for room to absorb it.
        for option in (socket.SO_RCVBUF, socket.SO_SNDBUF):
            try:
                self.sock.setsockopt(socket.SOL_SOCKET, option, 512 * 1024)
            except OSError:
                pass
        self.sock.bind(("0.0.0.0", port))
        # Non-blocking + select(): one wakeup can drain everything the kernel
        # has queued, instead of applying one packet per 250 ms timeout.
        self.sock.setblocking(False)
        # Browser input arrives on the HTTP/WebSocket threads, which the UDP
        # select() cannot see. Without a wakeup channel a tab would wait for
        # the 250 ms select timeout before its pad state was applied.
        try:
            self._wake_recv, self._wake_send = socket.socketpair()
            self._wake_recv.setblocking(False)
            self._wake_send.setblocking(False)
        except OSError:  # pragma: no cover - exotic platform without socketpair
            self._wake_recv = None
            self._wake_send = None
        self.running = True
        # token -> (peer, newest InputState) waiting for the pad to be updated.
        # Collapsing a burst to its newest state is the single biggest win for
        # "latency spikes": the game never replays input from 150 ms ago.
        self._pending: dict[int, tuple[Peer, InputState]] = {}
        # UDP, Web and main loop all touch _pending. Always take self.lock
        # before this one; _flush_inputs swaps and releases it before using
        # helpers that take self.lock.
        self._pending_lock = threading.Lock()
        self._status_thread: Optional[threading.Thread] = None
        self.hostname = socket.gethostname()[:32]
        self.started = time.time()
        self.rumble_enabled = True
        self._tty = sys.stdout.isatty()
        self._status_live = False
        self._last_plain_status = 0.0
        self._last_housekeeping = 0.0
        self._full_logged_at = 0.0
        # Computed once here and refreshed by the status thread: discovery must
        # never do DNS or route lookups on the packet-receive thread.
        self._ip_cache = self._pack_addresses(local_ips())
        self._ip_cache_at = time.time()
        # Input/idle log lines are produced on the receive thread; printing
        # there can block for seconds in a Windows console with QuickEdit
        # selection active. The status thread drains this queue instead.
        self._log_queue: "queue.Queue[str]" = queue.Queue(maxsize=256)
        # Pad swaps waiting for the other player's answer, keyed by request id.
        # Requests are only created after the requester's own pad is known, so
        # a swap never has to guess which seat either player is in.
        self._swaps: dict[int, SwapRequest] = {}
        self._swap_seq = 0
        # (requester token, target token) -> time until which the target must
        # not be asked again. Retries already in flight must not reopen a
        # popup that was just declined.
        self._swap_cooldown: dict[tuple[int, int], float] = {}
        # Party lock is a host-only brake on seat changes. New guests may still
        # claim a free pad; only moves/swaps by non-hosts are refused.
        self.locked = False
        self.host_token: Optional[int] = None

    @staticmethod
    def _pack_addresses(addresses) -> list:
        out = []
        for text in addresses:
            try:
                packed = socket.inet_aton(text)
            except OSError:
                continue
            if len(packed) == 4 and packed not in out:
                out.append(packed)
        return out[:8]

    def _refresh_offer_addresses(self) -> bool:
        """Reload the cached LAN addresses; True when the set changed."""
        current = self._pack_addresses(local_ips())
        self._ip_cache_at = time.time()
        changed = current != self._ip_cache
        self._ip_cache = current
        return changed

    # ---------------------------------------------------------------- discovery
    def _handle_discover(self, data: bytes, addr: tuple) -> None:
        if len(data) < HEADER.size:
            return
        _, _, _, seq, token = HEADER.unpack_from(data)

        # Echo the phone's own token when it already has one: a phone that
        # re-pairs (or switches Wi-Fi -> USB) must keep its slot instead of
        # being handed a second controller.
        if token == 0:
            # Never hand out 0 (reserved for "assign me") and never collide
            # with a phone that is already connected.
            with self.lock:
                while token == 0 or token in self.peers:
                    token = secrets.randbits(32)
        # A DISCOVER carrying a known token is only an echo request now.
        # Rebinding a live peer here let any LAN host move a controller to its
        # own address with one spoofed packet. Address changes are handled by
        # _register_peer/_handle_ping after the old address goes quiet.

        name = self.hostname.encode("utf-8")[:32]
        payload = HEADER.pack(MAGIC, VERSION, MSG_OFFER, seq, token)
        payload += bytes([len(name)]) + name + bytes([1 if self.pad_kind == "ds4" else 0])
        # Trailing address list: a PC with VPN / virtual adapters answers from
        # one address but the phone must pick the one on its own subnet.
        # Old app versions simply stop parsing before this block.
        addrs = self._offer_addresses()
        payload += bytes([len(addrs)]) + b"".join(addrs)
        try:
            self.sock.sendto(payload, addr)
        except OSError:
            pass

    def _offer_addresses(self):
        """Cached packed IPv4 addresses of this machine (max 8).

        The cache is refreshed from the status thread, never here: local_ips()
        can perform route/DNS lookups and must stay off the receive path.
        """
        return self._ip_cache

    # ------------------------------------------------------------------- peers
    def _sync_pads(self) -> None:
        """
        Match live virtual pads to the slots that currently have a player.

        Called once per main-loop wakeup after slot ownership changes. Creating
        and unplugging pads here, instead of from the UDP/WebSocket threads that
        assign slots, keeps device order deterministic and avoids holding the
        main lock while a driver creates a device.
        """
        with self.lock:
            if not self._pads_dirty:
                return
            self._pads_dirty = False
            active = tuple(slot.index for slot in self.slots if slot.peer is not None)
            if not active:
                # Keep the idle P1 the banner probed, but never alongside an
                # occupied slot: that idle pad is what looked like a second
                # gamepad after moving to P2.
                active = (0,)
        with self._pad_lock:
            # Close first: moving P1 -> P2 must not leave P1 connected as an
            # extra gamepad while P2 is being created.
            for slot in self.slots:
                if slot.index not in active and slot.pad is not None:
                    slot.close()
            for index in active:
                slot = self.slots[index]
                if slot.pad is None:
                    slot.ensure_pad()

    def _slot_of(self, peer: Peer) -> Optional[PadSlot]:
        with self.lock:
            if 0 <= peer.slot < len(self.slots):
                slot = self.slots[peer.slot]
                if slot.peer is peer:
                    return slot
            for slot in self.slots:
                if slot.peer is peer:
                    return slot
        return None

    def _can_rebind(self, peer: Peer, addr: tuple, now: float) -> bool:
        """
        Whether a token is allowed to move to [addr].

        A new source port on the same interface is the normal reconnect path
        and is accepted immediately. A different IP (Wi-Fi -> USB, a new DHCP
        lease) waits until the old address has been quiet for ADDRESS_GRACE,
        so a spoofed packet cannot steal a controller that is still active.
        """
        if peer.addr[0] == addr[0]:
            return True
        return now - peer.last_seen >= self.ADDRESS_GRACE

    def _register_peer(self, token: int, addr: tuple, now: float, want_slot: int = 0,
                       label: str = "phone", web_send=None):
        """
        Finds or creates the peer for a token.

        [want_slot] is the 1-based pad number the phone asked for (0 = auto).
        A free requested slot is honoured; when it is taken the phone keeps its
        current pad (or takes the next free one) and tries again on the next
        packet, so a slot frees up without reconnecting. [label] names the
        source in logs ("phone" or "browser"). [web_send] installs a callback
        so rumble reaches a browser tab instead of a UDP address.

        Returns (peer, is_new, reason). peer is None when the PC already serves
        [max_phones] controllers ("full") or when the token tried to move from
        a still-active address it does not own ("move").
        """
        moved_from = -1
        is_new = False
        host_changed = False
        notices: list[tuple[Peer, int, int, int]] = []
        with self.lock:
            peer = self.peers.get(token)
            if peer is not None:
                if peer.addr != addr:
                    if not self._can_rebind(peer, addr, now):
                        return None, False, "move"
                    # Same phone, new source port or a different interface.
                    # The new socket starts its sequence counter fresh, so the
                    # old position must not mark its first packets as "late".
                    peer.addr = addr
                    peer.applied_seq = None
                    peer.seq = 0
                    with self._pending_lock:
                        self._pending.pop(token, None)
                if web_send is not None:
                    peer.web_send = web_send
                peer.last_seen = now
                # A phone can ask for a different pad from the settings sheet
                # while it is already connected. Move it only when the wanted
                # slot is free; otherwise it stays where it is and retries.
                # The stale-slot guard only needs to outlive the result packet;
                # after that a deliberate request for the old pad is valid.
                if now >= peer.stale_until:
                    peer.stale_slot = 0
                # The host can still rearrange seats while the party is locked;
                # everyone else keeps the pad they already have. New guests are
                # handled below and may still claim a free pad.
                if not (self.locked and token != self.host_token):
                    if 1 <= want_slot <= self.max_phones:
                        if want_slot == peer.stale_slot:
                            # Frame written before the swap result reached the
                            # phone; honouring it would undo the move.
                            pass
                        elif now < peer.move_guard:
                            pass
                        else:
                            index = want_slot - 1
                            if self.slots[index].peer is None:
                                old = self._slot_of(peer)
                                # Use the same guarded path as swap/consent moves so
                                # stale frames and move guards behave identically.
                                if self._move_peer_locked(peer, index):
                                    moved_from = old.index if old is not None else -1
            else:
                if len(self.peers) >= self.max_phones:
                    return None, False, "full"

                # P1 is the host seat. The first phone owns it even when its
                # settings still ask for another pad; later guests keep theirs.
                if self.slots[0].peer is None:
                    slot = self.slots[0]
                else:
                    slot = None
                    if 1 <= want_slot <= self.max_phones:
                        wanted = self.slots[want_slot - 1]
                        if wanted.peer is None:
                            slot = wanted
                    if slot is None:
                        slot = next((s for s in self.slots if s.peer is None), None)
                if slot is None:
                    return None, False, "full"

                peer = Peer(
                    token=token,
                    addr=addr,
                    name=f"{label} {slot.index + 1}",
                    label=label,
                    slot=slot.index,
                    last_seen=now,
                    rate_mark=0,
                    rate_mark_time=now,
                    web_send=web_send,
                )
                slot.peer = peer
                self.peers[token] = peer
                self._pads_dirty = True
                is_new = True

            host_changed, notices = self._sync_host_locked(
                peer.token if moved_from == 0 else None
            )

        for notice in notices:
            self._swap_result(*notice)
        if host_changed:
            self._log("party host is now the player on P1")
            self._broadcast_party_state()

        # Pad creation/removal happens in the main loop so it cannot race with
        # another assignment. _flush_inputs skips a slot until its pad exists.
        if moved_from >= 0:
            self._log(
                f"controller moved: {peer.describe()} "
                f"(pad {moved_from + 1} -> {peer.slot + 1})"
            )
        return peer, is_new, ""

    def _drop_peer(self, peer: Peer) -> None:
        cancelled: list[tuple[Peer, int, int, int]] = []
        host_left = False
        host_locked = False
        host_changed = False
        with self.lock:
            self.peers.pop(peer.token, None)
            if peer.token == self.host_token:
                # Never leave the party stuck behind a host that walked away.
                host_locked = self.locked
                self.locked = False
                host_left = True
            slot = self._slot_of(peer)
            if slot is not None:
                slot.reset()
                self._pads_dirty = True
            peer.released = True
            for swap in list(self._swaps.values()):
                if swap.requester is not peer and swap.target is not peer:
                    continue
                self._swaps.pop(swap.id, None)
                other = swap.target if swap.requester is peer else swap.requester
                other_slot = self._slot_of(other) if other is not peer else None
                if other_slot is None:
                    continue
                code = SLOT_UNAVAILABLE if swap.target is peer else SLOT_CANCELLED
                cancelled.append((other, swap.id, code, other_slot.index + 1))
            host_changed, notices = self._sync_host_locked()
            cancelled.extend(notices)
        for other, rid, code, slot_index in cancelled:
            self._swap_result(other, rid, code, slot_index)
        self._log(f"controller disconnected: {peer.describe()}")
        if host_left and host_locked:
            self._log("party host left; lock released")
        if host_changed:
            self._log("party host is now the player on P1")
            # The surviving peer inherits the role, so browser tabs need the
            # new flag even when the party was never locked.
            self._broadcast_party_state()

    # --------------------------------------------------------------- browser pad
    def _new_web_token(self) -> int:
        """A fresh token for one browser connection, never colliding with a peer."""
        with self.lock:
            while True:
                token = secrets.randbits(32)
                if token and token not in self.peers:
                    return token

    def _screen_info(self):
        """Where the browser screen relay can reach the local video server."""
        video = self.video
        if video is None or not video.running or video.problem:
            return None
        return {
            "host": "127.0.0.1",
            "port": video.port,
            "fps": video.fps,
            "width": video.width,
        }

    def _web_input(self, token: int, ip: str, state: dict, want_slot: int, send_rumble):
        """Adapt a browser message to the same path UDP phone input uses."""
        frame = InputState(
            buttons=int(state.get("buttons", 0)),
            lx=int(state.get("lx", 0)),
            ly=int(state.get("ly", 0)),
            rx=int(state.get("rx", 0)),
            ry=int(state.get("ry", 0)),
            l2=int(state.get("l2", 0)),
            r2=int(state.get("r2", 0)),
            battery=int(state.get("battery", 100)),
            seq=int(state.get("seq", 0)),
        )
        peer = self._submit_input(
            token,
            (ip, 0),
            time.time(),
            frame,
            want_slot,
            label="browser",
            web_send=send_rumble,
        )
        # The web connection runs on its own thread. Wake the UDP select loop
        # so this state is flushed to the pad now instead of at the next
        # 250 ms timeout.
        self._wake_loop()
        return peer.slot + 1 if peer is not None else 0

    def _web_ping(self, token: int) -> int:
        with self.lock:
            peer = self.peers.get(token)
            if peer is None:
                return 0
            peer.last_seen = time.time()
            return peer.slot + 1

    def _drop_web_peer(self, token: int) -> None:
        with self.lock:
            peer = self.peers.get(token)
            if peer is None or peer.web_send is None:
                return
        self._drop_peer(peer)

    # ----------------------------------------------------------------- pad swap
    #
    # Changing to a pad another player owns needs their consent. The request
    # lives on the server so it works the same for phones (UDP) and browser
    # tabs (WebSocket), and so neither player's input path ever waits for the
    # other: requests are handled by the existing receive/housekeeping loops.
    def _next_swap_id(self) -> int:
        with self.lock:
            self._swap_seq = (self._swap_seq + 1) & 0xFFFFFFFF
            if self._swap_seq == 0:  # 0 is reserved for unrelated status packets
                self._swap_seq = 1
            return self._swap_seq

    def _send_udp(self, peer: Peer, mtype: int, payload: bytes = b"") -> None:
        if peer is None or peer.web_send is not None:
            return
        packet = HEADER.pack(MAGIC, VERSION, mtype, 0, peer.token) + payload
        try:
            self.sock.sendto(packet, peer.addr)
        except OSError:
            pass

    def _web_event(self, token: int, message: dict) -> None:
        web = self.web
        if web is None:
            return
        try:
            web.send_event(token, message)
        except Exception:
            pass

    def _send_slot_ask(self, swap: SwapRequest) -> None:
        if swap.target.web_send is not None:
            self._web_event(
                swap.target.token,
                {"t": "ask", "id": swap.id, "f": swap.from_slot},
            )
            return
        self._send_udp(
            swap.target,
            MSG_SLOT_ASK,
            struct.pack("<IB", swap.id & 0xFFFFFFFF, swap.from_slot & 0xFF),
        )

    def _swap_result(self, peer: Optional[Peer], request_id: int, code: int,
                     slot: int) -> None:
        if peer is None:
            return
        if peer.web_send is not None:
            self._web_event(
                peer.token,
                {"t": "sr", "id": request_id, "c": code, "n": slot},
            )
            return
        packet = HEADER.pack(MAGIC, VERSION, MSG_SLOT_RESULT, 0, peer.token)
        packet += struct.pack("<IBB", request_id & 0xFFFFFFFF, code & 0xFF,
                              slot & 0xFF)
        # Three copies (plus the phone's own retries) make a lost result much
        # less likely to leave the requester waiting for the full timeout.
        for _ in range(3):
            try:
                self.sock.sendto(packet, peer.addr)
            except OSError:
                break

    def _move_peer_locked(self, peer: Peer, index: int) -> bool:
        """Move [peer] to a free slot; caller holds the lock."""
        index = max(0, min(int(index), len(self.slots) - 1))
        current = self._slot_of(peer)
        target = self.slots[index]
        if current is target:
            return False
        if target.peer is not None and target.peer is not peer:
            return False
        if current is not None:
            peer.stale_slot = current.index + 1
            peer.stale_until = time.time() + self.STALE_SLOT_GUARD
            current.reset()
        target.peer = peer
        peer.slot = index
        peer.name = f"{peer.label} {index + 1}"
        self._pads_dirty = True
        peer.applied_seq = None
        peer.move_guard = max(peer.move_guard, time.time() + 1.5)
        with self._pending_lock:
            self._pending.pop(peer.token, None)
        return True

    def _sync_host_locked(self, skip_token: Optional[int] = None
                          ) -> tuple[bool, list[tuple[Peer, int, int, int]]]:
        """
        Keep P1 filled and make its occupant the party host; caller holds lock.

        Moving out of P1 leaves the role behind. The next peer takes P1 and gets
        a swap result so its app stops asking for the old pad. [skip_token] is
        the player that just left P1: promoting them straight back would undo
        their move. Returns (host_changed, results to send outside the lock).
        """
        results: list[tuple[Peer, int, int, int]] = []
        if self.peers and self.slots[0].peer is None:
            candidates = [
                p for p in self.peers.values() if p.token != skip_token
            ] or list(self.peers.values())
            promoted = min(candidates, key=lambda p: p.token)
            if self._move_peer_locked(promoted, 0):
                results.append((promoted, self._next_swap_id(), SLOT_ACCEPTED, 1))

        host = self.slots[0].peer if self.slots else None
        new_token = host.token if host is not None else None
        changed = new_token != self.host_token
        self.host_token = new_token
        if new_token is None:
            self.locked = False
        return changed, results

    def _apply_swap_locked(self, swap: SwapRequest):
        """Swap both players' pads; caller holds the lock. None on a race."""
        requester = self.peers.get(swap.requester.token)
        target = self.peers.get(swap.target.token)
        if requester is not swap.requester or target is not swap.target:
            return None
        first = self._slot_of(requester)
        second = self._slot_of(target)
        if first is None or second is None or first is second:
            return None
        if first.index != swap.from_slot - 1 or second.index != swap.to_slot - 1:
            return None

        # Release both pads first: whatever the game last saw must not linger
        # on the pad that is about to belong to the other player.
        requester.stale_slot = first.index + 1
        target.stale_slot = second.index + 1
        stale_until = time.time() + self.STALE_SLOT_GUARD
        requester.stale_until = stale_until
        target.stale_until = stale_until
        first.reset()
        second.reset()
        first.peer = target
        target.slot = first.index
        target.name = f"{target.label} {first.index + 1}"
        second.peer = requester
        requester.slot = second.index
        requester.name = f"{requester.label} {second.index + 1}"
        self._pads_dirty = True
        for peer in (requester, target):
            peer.applied_seq = None
            peer.released = False
            peer.move_guard = max(peer.move_guard, time.time() + 1.5)
            with self._pending_lock:
                self._pending.pop(peer.token, None)
        return requester.slot + 1, target.slot + 1

    def _cancel_pending(self, requester: Peer) -> None:
        """Withdraw this player's pending ask and close the target's card."""
        results: list[tuple[Peer, int, int, int]] = []
        with self.lock:
            existing = next(
                (s for s in self._swaps.values() if s.requester is requester),
                None,
            )
            if existing is not None:
                self._swaps.pop(existing.id, None)
                results.append((existing.target, existing.id, SLOT_CANCELLED,
                                existing.target.slot + 1))
        for peer, request_id, code, slot in results:
            self._swap_result(peer, request_id, code, slot)

    def _begin_swap(self, requester: Peer, target_slot: int, now: float) -> None:
        """Handle one request from a phone or browser, then send the answers."""
        # AUTO, an out-of-range pad, and a plain withdrawal all mean "drop any
        # ask this player still has pending". Do that before taking the lock
        # for the rest, so replying to a slow browser never stalls input.
        if not (1 <= target_slot <= self.max_phones):
            self._cancel_pending(requester)
            return
        # A locked party refuses seat changes from everyone but the host. Reply
        # with UNAVAILABLE so the client clears its pending card immediately.
        with self.lock:
            locked_for_requester = self.locked and requester.token != self.host_token
            current = self._slot_of(requester)
        if locked_for_requester:
            if current is not None:
                self._swap_result(
                    requester, self._next_swap_id(), SLOT_UNAVAILABLE,
                    current.index + 1,
                )
            return
        asks: list[SwapRequest] = []
        results: list[tuple[Peer, int, int, int]] = []
        host_changed = False
        with self.lock:
            if self.peers.get(requester.token) is not requester:
                return
            current = self._slot_of(requester)
            if current is None:
                return
            from_slot = current.index + 1
            existing = next(
                (s for s in self._swaps.values() if s.requester is requester),
                None,
            )

            def cancel_existing() -> None:
                """Drop this player's pending ask and close the target's card.

                The requester withdrew it (or asked for a different pad), so it
                already cleared its own pending UI; echoing a result here would
                race with the new request's pending state.
                """
                if existing is None:
                    return
                self._swaps.pop(existing.id, None)
                results.append((existing.target, existing.id, SLOT_CANCELLED,
                                existing.target.slot + 1))

            # Any pending ask from this player must be withdrawn when the new
            # request is handled, so only one card can ever be on screen.
            requester.stale_slot = 0
            if self.locked and requester.token != self.host_token:
                # The host may have locked the party after the earlier check.
                # Re-check here so no seat change is created or applied late.
                cancel_existing()
                results.append(
                    (requester, self._next_swap_id(), SLOT_UNAVAILABLE, from_slot)
                )
            elif target_slot == from_slot:
                cancel_existing()
                results.append((requester, self._next_swap_id(), SLOT_ACCEPTED,
                                from_slot))
            else:
                target_index = target_slot - 1
                target = self.slots[target_index].peer
                key = (requester.token, target.token if target else 0)

                if target is None:
                    # The pad is free: this is an ordinary move, not a swap.
                    cancel_existing()
                    self._move_peer_locked(requester, target_index)
                    results.append((requester, self._next_swap_id(),
                                    SLOT_ACCEPTED, target_slot))
                elif target is requester:
                    cancel_existing()
                    results.append((requester, self._next_swap_id(),
                                    SLOT_ACCEPTED, from_slot))
                else:
                    mutual = next(
                        (s for s in self._swaps.values()
                         if s.requester is target and s.target is requester),
                        None,
                    )
                    if mutual is not None:
                        # Both players asked for each other's pad at the same
                        # time. That is already consent: swap immediately.
                        self._swaps.pop(mutual.id, None)
                        if existing is not None and existing is not mutual:
                            self._swaps.pop(existing.id, None)
                            results.append((existing.target, existing.id,
                                            SLOT_CANCELLED,
                                            existing.target.slot + 1))
                        applied = self._apply_swap_locked(mutual)
                        if applied is None:
                            results.append((requester, mutual.id,
                                            SLOT_UNAVAILABLE, from_slot))
                            results.append((target, mutual.id,
                                            SLOT_UNAVAILABLE,
                                            target.slot + 1))
                        else:
                            requester_new, target_new = applied
                            results.append((requester, mutual.id,
                                            SLOT_ACCEPTED, requester_new))
                            results.append((target, mutual.id, SLOT_ACCEPTED,
                                            target_new))
                    elif self._swap_cooldown.get(key, 0.0) > now:
                        results.append((requester, self._next_swap_id(),
                                        SLOT_DECLINED, from_slot))
                    elif existing is not None and existing.target is target:
                        # A retry of a request that is already on screen. Do
                        # not create a second popup; just refresh the ask.
                        if now - existing.last_ask >= self.SWAP_ASK_INTERVAL:
                            existing.last_ask = now
                            existing.asks += 1
                            asks.append(existing)
                    elif any(
                        s is not existing
                        and (
                            s.requester in (requester, target)
                            or s.target in (requester, target)
                        )
                        for s in self._swaps.values()
                    ):
                        # One player cannot be in two swaps at once. The
                        # existing same-pair ask was handled above, and a
                        # mutual pair was applied above, so this is a genuine
                        # conflict rather than a retry.
                        results.append((requester, self._next_swap_id(),
                                        SLOT_UNAVAILABLE, from_slot))
                    else:
                        cancel_existing()
                        request_id = self._next_swap_id()
                        swap = SwapRequest(
                            id=request_id,
                            requester=requester,
                            target=target,
                            from_slot=from_slot,
                            to_slot=target_slot,
                            created_at=now,
                            last_ask=now,
                            asks=1,
                        )
                        self._swaps[request_id] = swap
                        asks.append(swap)

            skip = requester.token if (
                self.slots[0].peer is None and requester.slot != 0
            ) else None
            host_changed, notices = self._sync_host_locked(skip)
            results.extend(notices)

        for swap in asks:
            self._send_slot_ask(swap)
        for peer, request_id, code, slot in results:
            self._swap_result(peer, request_id, code, slot)
        if host_changed:
            self._log("party host is now the player on P1")
            self._broadcast_party_state()

    def _resolve_swap(self, voter: Peer, request_id: int, accept: bool,
                      now: float) -> None:
        """Record the target player's answer and, on accept, trade pads."""
        results: list[tuple[Peer, int, int, int]] = []
        host_changed = False
        with self.lock:
            if self.locked and voter.token != self.host_token:
                return
            swap = self._swaps.get(request_id)
            if swap is None or swap.target is not voter:
                return
            self._swaps.pop(request_id, None)
            if accept:
                applied = self._apply_swap_locked(swap)
                if applied is None:
                    results.append((swap.requester, request_id,
                                    SLOT_UNAVAILABLE,
                                    swap.requester.slot + 1))
                    results.append((voter, request_id, SLOT_UNAVAILABLE,
                                    voter.slot + 1))
                else:
                    requester_new, target_new = applied
                    results.append((swap.requester, request_id, SLOT_ACCEPTED,
                                    requester_new))
                    results.append((voter, request_id, SLOT_ACCEPTED,
                                    target_new))
            else:
                self._swap_cooldown[(swap.requester.token, voter.token)] = (
                    now + self.SWAP_COOLDOWN
                )
                results.append((swap.requester, request_id, SLOT_DECLINED,
                                swap.requester.slot + 1))

            skip = swap.requester.token if (
                self.slots[0].peer is None and swap.requester.slot != 0
            ) else None
            host_changed, notices = self._sync_host_locked(skip)
            results.extend(notices)

        for peer, rid, code, slot in results:
            self._swap_result(peer, rid, code, slot)
        if host_changed:
            self._log("party host is now the player on P1")
            self._broadcast_party_state()

    def _service_swaps(self, now: float) -> None:
        """Resend unanswered asks and expire requests whose players left."""
        asks: list[SwapRequest] = []
        results: list[tuple[Peer, int, int, int]] = []
        with self.lock:
            for swap in list(self._swaps.values()):
                requester = self.peers.get(swap.requester.token)
                target = self.peers.get(swap.target.token)
                first = self._slot_of(swap.requester) if requester else None
                second = self._slot_of(swap.target) if target else None
                if (
                    requester is not swap.requester
                    or target is not swap.target
                    or first is None
                    or second is None
                    or first.index != swap.from_slot - 1
                    or second.index != swap.to_slot - 1
                ):
                    self._swaps.pop(swap.id, None)
                    if first is not None:
                        results.append((requester, swap.id, SLOT_UNAVAILABLE,
                                        first.index + 1))
                    if second is not None:
                        results.append((target, swap.id, SLOT_CANCELLED,
                                        second.index + 1))
                    continue

                if now - swap.created_at >= self.SWAP_TIMEOUT:
                    self._swaps.pop(swap.id, None)
                    self._swap_cooldown[(requester.token, target.token)] = (
                        now + self.SWAP_COOLDOWN
                    )
                    results.append((requester, swap.id, SLOT_TIMEOUT,
                                    first.index + 1))
                    results.append((target, swap.id, SLOT_CANCELLED,
                                    second.index + 1))
                    continue

                if now - swap.last_ask >= self.SWAP_ASK_INTERVAL:
                    swap.last_ask = now
                    swap.asks += 1
                    asks.append(swap)

            for key, until in list(self._swap_cooldown.items()):
                if until <= now:
                    self._swap_cooldown.pop(key, None)

        for swap in asks:
            self._send_slot_ask(swap)
        for peer, rid, code, slot in results:
            self._swap_result(peer, rid, code, slot)

    def _handle_slot_request(self, data: bytes, addr: tuple, now: float) -> None:
        if len(data) < HEADER.size + 1:
            return
        token = HEADER.unpack_from(data)[4]
        target_slot = data[HEADER.size]
        with self.lock:
            peer = self.peers.get(token)
            if peer is None or peer.web_send is not None or peer.addr != addr:
                return
        self._begin_swap(peer, target_slot, now)

    def _handle_slot_vote(self, data: bytes, addr: tuple, now: float) -> None:
        if len(data) < HEADER.size + 5:
            return
        token = HEADER.unpack_from(data)[4]
        request_id, accept = struct.unpack_from("<IB", data, HEADER.size)
        with self.lock:
            voter = self.peers.get(token)
            if voter is None or voter.web_send is not None or voter.addr != addr:
                return
        self._resolve_swap(voter, request_id, bool(accept), now)

    def _web_swap(self, token: int, wanted: int) -> None:
        with self.lock:
            peer = self.peers.get(token)
        if peer is None:
            self._web_event(
                token,
                {"t": "sr", "id": self._next_swap_id(),
                 "c": SLOT_UNAVAILABLE, "n": 0},
            )
            return
        self._begin_swap(peer, int(wanted), time.time())

    def _web_vote(self, token: int, request_id: int, accept: bool) -> None:
        with self.lock:
            voter = self.peers.get(token)
        if voter is None:
            return
        self._resolve_swap(voter, int(request_id), bool(accept), time.time())

    # --------------------------------------------------------------- party lock
    def _party_state(self):
        """Snapshot consumed by the browser hello and broadcast helper."""
        with self.lock:
            return bool(self.locked), self.host_token

    def _broadcast_party_state(self) -> None:
        web = self.web
        if web is not None:
            try:
                web.broadcast_party(self._party_state())
            except Exception:
                pass

    def _set_lock(self, token: int, enabled: bool) -> None:
        """Toggle the host-only seat lock, cancelling any ask in flight."""
        cancelled: list[tuple[Peer, int, int, int]] = []
        changed = False
        enabled = bool(enabled)
        with self.lock:
            if token != self.host_token:
                return
            if self.locked != enabled:
                self.locked = enabled
                changed = True
            if enabled:
                for swap in list(self._swaps.values()):
                    self._swaps.pop(swap.id, None)
                    cancelled.append(
                        (swap.requester, swap.id, SLOT_UNAVAILABLE,
                         swap.requester.slot + 1)
                    )
                    # The target had a live Accept prompt too. Without this it
                    # could accept a swap the server had already discarded.
                    cancelled.append(
                        (swap.target, swap.id, SLOT_CANCELLED,
                         swap.target.slot + 1)
                    )
        for peer, request_id, code, slot in cancelled:
            self._swap_result(peer, request_id, code, slot)
        if changed:
            self._log("party lock on" if enabled else "party lock off")
        self._broadcast_party_state()

    def _handle_party_lock(self, data: bytes, addr: tuple) -> None:
        if len(data) < HEADER.size + 1:
            return
        token = HEADER.unpack_from(data)[4]
        enabled = bool(data[HEADER.size] & 1)
        with self.lock:
            peer = self.peers.get(token)
            if peer is None or peer.web_send is not None or peer.addr != addr:
                return
        self._set_lock(token, enabled)

    def _web_lock(self, token: int, enabled: bool) -> None:
        self._set_lock(int(token), bool(enabled))

    # ------------------------------------------------------------------- rumble
    def _send_rumble(self, peer: Peer, small: int, large: int) -> None:
        """Send one level. Caller holds the slot's rumble lock for ordering."""
        if peer.web_send is not None:
            try:
                peer.web_send(small, large)
            except Exception:
                pass
            return
        packet = HEADER.pack(MAGIC, VERSION, MSG_RUMBLE, 0, peer.token)
        packet += bytes([small, large])
        try:
            self.sock.sendto(packet, peer.addr)
        except OSError:
            pass

    def _slot_rumble(self, slot: PadSlot, small: int, large: int) -> None:
        if not self.rumble_enabled:
            return
        small = min(max(int(small), 0), 255)
        large = min(max(int(large), 0), 255)
        # Keep the state change, peer lookup and send atomic per slot. A game can
        # report a new level while a refresh is in flight; without this lock the
        # older packet could arrive after a zero stop and buzz forever.
        with slot.rumble_lock:
            # Backends repeat their current level; suppress those copies, but a
            # refresh reads the state directly and can still re-send a live one.
            if (small, large) == slot.rumble_state:
                return
            slot.rumble_state = (small, large)
            peer = slot.peer
            if peer is None:
                return
            self._send_rumble(peer, small, large)

    def _refresh_active_rumble(self) -> None:
        """Re-send every non-zero motor level so a long game effect stays alive.

        The phone treats a gap in these refreshes as a lost link and cancels the
        motor. Zeros are never refreshed: a stop is a one-shot transition and
        repeating it would only waste packets. The level is re-read under the
        slot lock, so a stop that lands during this loop wins.
        """
        if not self.rumble_enabled:
            return
        with self.lock:
            slots = tuple(self.slots)
        for slot in slots:
            with slot.rumble_lock:
                small, large = slot.rumble_state
                if small == 0 and large == 0:
                    continue
                peer = slot.peer
                if peer is None:
                    continue
                self._send_rumble(peer, small, large)

    # ------------------------------------------------------------------- input
    def _handle_input(self, data: bytes, addr: tuple, now: float) -> None:
        (_, _, _, seq, token, buttons, lx, ly, rx, ry, l2, r2, batt, _pad) = (
            INPUT.unpack_from(data)
        )
        if token == 0:
            # 0 means "assign me": a phone must run discovery before sending
            # input. Accepting it would let several phones share one peer.
            return
        if _pad not in (0, 1):
            _pad = 0
        # 1.5 adds an optional trailing byte: the 1-based pad number the phone
        # would like. Old phones omit it (auto), old servers ignore it.
        want_slot = data[INPUT_SIZE] if len(data) > INPUT_SIZE else 0
        state = InputState(
            buttons=buttons, lx=lx, ly=ly, rx=rx, ry=ry,
            l2=l2, r2=r2, battery=batt, seq=seq,
        )
        self._submit_input(token, addr, now, state, want_slot)

    def _submit_input(self, token: int, addr: tuple, now: float, state: InputState,
                      want_slot: int = 0, label: str = "phone",
                      web_send=None):
        """
        Apply one already-parsed input frame from a phone or a browser tab.

        Both transports share this path so slot assignment, sequence handling,
        idle release and coalescing stay identical.
        """
        if token == 0:
            return None
        peer, fresh, reason = self._register_peer(
            token, addr, now, want_slot, label=label, web_send=web_send
        )
        if peer is None:
            if now - self._full_logged_at > 10.0:
                self._full_logged_at = now
                if reason == "move":
                    self._log(
                        f"ignored {addr[0]}: token is still active at another address"
                    )
                else:
                    self._log(
                        f"ignored {addr[0]}: all {self.max_phones} controller slots are in use"
                    )
            return None

        with self.lock:
            gap = now - peer.last_packet if peer.last_packet else 0.0
            peer.last_packet = now
            peer.last_seen = now
            peer.packet_count += 1
            peer.battery = state.battery
            if web_send is not None:
                peer.web_send = web_send
            prev = peer.seq
            if peer.released:
                peer.released = False
            # A phone that restarts (or reconnects after a pause) begins again
            # at sequence 0. Forget the old position so its first packet is not
            # mistaken for an out-of-order duplicate.
            if gap > 2.0:
                peer.applied_seq = None
                peer.seq = state.seq
            elif prev == 0 or _seq_newer(state.seq, prev):
                # Only advance the metric counter for packets that are actually
                # newer. A late duplicate must not make the next forward gap
                # look like a huge loss on the settings sparkline.
                distance = (int(state.seq) - int(prev)) & 0xFFFF
                if prev and 0 < distance < 300:
                    peer.lost += distance - 1
                peer.seq = state.seq

        if fresh:
            self._log(
                f"controller connected: {peer.describe()} "
                f"(pad {peer.slot + 1}/{self.max_phones})"
            )

        # Keep only the newest state for this peer until the next flush. A
        # burst of queued datagrams then costs one pad update, not one per
        # packet, and the game always sees the freshest input.
        with self._pending_lock:
            queued = self._pending.get(token)
            if queued is None or _seq_newer(state.seq, queued[1].seq):
                self._pending[token] = (peer, state)
        return peer

    def _wake_loop(self) -> None:
        """Nudge the select() loop after input arrived on a web thread."""
        if self._wake_send is None:
            return
        try:
            self._wake_send.send(b"\0")
        except (BlockingIOError, OSError):
            pass

    def _drain_wake(self) -> None:
        if self._wake_recv is None:
            return
        while True:
            try:
                if not self._wake_recv.recv(4096):
                    return
            except (BlockingIOError, OSError):
                return

    def _flush_inputs(self, now: float) -> None:
        """
        Push one pad update per phone for everything received since the last
        call. This is what turns a stalled link into a single catch-up frame
        instead of a visible replay of the last few hundred milliseconds.
        """
        with self._pending_lock:
            if not self._pending:
                return
            pending, self._pending = self._pending, {}
        for peer, state in pending.values():
            slot = self._slot_of(peer)
            if slot is None or slot.pad is None or slot.peer is not peer:
                continue
            if not _seq_newer(state.seq, peer.applied_seq):
                # Late duplicate from before the last update; dropping it is
                # better than snapping the sticks backwards. If nothing has
                # been applied for half a second, treat it as a phone whose
                # sequence restarted on the same address and resync instead.
                if now - peer.last_apply < 0.5:
                    continue
                # Follow the new counter so later loss stats stay meaningful.
                peer.seq = state.seq
            try:
                slot.pad.apply(state)
            except Exception as exc:  # pragma: no cover - backend failure
                print(f"\n[!] pad update failed: {exc}")
                continue
            peer.applied_seq = state.seq
            peer.last_apply = now

    # -------------------------------------------------------------- housekeeping
    def _housekeeping(self, now: float) -> None:
        if now - self._last_housekeeping < self.HOUSEKEEPING_INTERVAL:
            return
        self._last_housekeeping = now

        idle: list[Peer] = []
        gone: list[Peer] = []
        with self.lock:
            for peer in list(self.peers.values()):
                if (
                    peer.last_packet
                    and not peer.released
                    and now - peer.last_packet > self.release_after
                ):
                    peer.released = True
                    idle.append(peer)

                span = now - peer.rate_mark_time
                if span >= 1.0:
                    peer.rate = (peer.packet_count - peer.rate_mark) / span
                    peer.rate_mark = peer.packet_count
                    peer.rate_mark_time = now
                    peer.lost = 0

                if now - peer.last_seen > self.PEER_TIMEOUT:
                    gone.append(peer)

        for peer in idle:
            slot = self._slot_of(peer)
            if slot is not None:
                slot.release()
            self._log(f"controller idle: {peer.describe()} - buttons released")

        for peer in gone:
            self._drop_peer(peer)

        # Swap requests are serviced here so the receive thread never sleeps
        # waiting for an answer; resends and timeouts ride on housekeeping.
        self._service_swaps(now)

    # --------------------------------------------------------------------- main
    def run(self) -> None:
        _begin_high_res_timer()
        _raise_thread_priority()
        if self.video is not None:
            self.video.start()
        if self.web is not None:
            self.web.start()
        self._print_banner()
        self._status_thread = threading.Thread(
            target=self._status_loop, name="lemo-status", daemon=True
        )
        self._status_thread.start()

        watch = [self.sock]
        if self._wake_recv is not None:
            watch.append(self._wake_recv)

        while self.running:
            try:
                ready, _, _ = select.select(watch, [], [], self.SOCKET_TIMEOUT)
            except (OSError, ValueError):
                break

            now = time.time()
            if ready:
                if self._wake_recv is not None and self._wake_recv in ready:
                    self._drain_wake()
                if self.sock in ready:
                    self._drain(now)
            # Give newly assigned slots their pad and unplug pads whose player
            # moved away before writing this batch's input.
            self._sync_pads()
            # One pad update per phone per wakeup, using only the newest state
            # that arrived in this batch.
            self._flush_inputs(now)
            self._housekeeping(now)

        self.shutdown()

    def _dispatch(self, data: bytes, addr: tuple, now: float) -> None:
        """Route one datagram. Cheap packets (ping/discover) are answered inline."""
        if len(data) < HEADER.size:
            return
        magic, _ver, mtype, seq, token = HEADER.unpack_from(data)
        if magic != MAGIC:
            return
        if mtype == MSG_DISCOVER:
            self._handle_discover(data, addr)
            return
        if mtype == MSG_PING:
            self._handle_ping(data, addr, now, seq, token)
            return
        if mtype == MSG_INPUT and len(data) >= INPUT_SIZE:
            self._handle_input(data, addr, now)
            return
        if mtype == MSG_SLOT_REQUEST:
            self._handle_slot_request(data, addr, now)
            return
        if mtype == MSG_SLOT_VOTE:
            self._handle_slot_vote(data, addr, now)
            return
        if mtype == MSG_PARTY_LOCK:
            self._handle_party_lock(data, addr)

    def _drain(self, now: float) -> None:
        """
        Read every datagram the kernel has queued, without blocking.

        The old loop handled one packet per iteration and then ran
        housekeeping, so a Wi-Fi retransmit burst queued 10-30 input frames.
        Each was applied in turn, making the game replay stale stick positions
        for a moment. Draining first and applying the newest state once removes
        that backlog entirely.
        """
        for _ in range(self.MAX_DRAIN):
            try:
                data, addr = self.sock.recvfrom(2048)
            except (BlockingIOError, socket.timeout):
                return
            except OSError:
                return
            self._dispatch(data, addr, now)

    def _handle_ping(self, data: bytes, addr: tuple, now: float, seq: int, token: int) -> None:
        loss_permille = -1
        assigned_slot = 0
        peer_present = False
        party_locked = 0
        is_host = 0
        with self.lock:
            peer = self.peers.get(token)
            if peer is not None:
                if peer.addr != addr:
                    if not self._can_rebind(peer, addr, now):
                        # Do not answer a ping from an address that does not
                        # own this token yet; answering would also leak the
                        # peer's loss statistics to the sender.
                        return
                    # A ping from a new socket usually means the phone rebuilt
                    # its link; its sequence counter starts over too.
                    peer.addr = addr
                    peer.applied_seq = None
                    peer.seq = 0
                    with self._pending_lock:
                        self._pending.pop(token, None)
                peer.last_seen = now
                peer_present = True
                assigned_slot = peer.slot + 1
                party_locked = 1 if self.locked else 0
                is_host = 1 if token == self.host_token else 0
                received = max(0, peer.packet_count - peer.rate_mark)
                total = received + peer.lost
                if total > 0:
                    loss_permille = min(1000, round(peer.lost * 1000 / total))

        pong = HEADER.pack(MAGIC, VERSION, MSG_PONG, seq, token)
        if len(data) >= HEADER.size + 4:
            pong += data[HEADER.size : HEADER.size + 4]
        if peer_present:
            # Trailing fields added after 1.4. The phone shows the real uplink
            # loss, then the pad the PC actually assigned (the requested one
            # may have been busy). Older apps stop after the clock echo.
            pong += struct.pack("<H", max(0, loss_permille))
            pong += bytes([assigned_slot & 0xFF])
            # Party state. Old apps stop after the slot byte and ignore these,
            # just as they did when loss/slot were appended after the clock.
            pong += bytes([party_locked, is_host])
        try:
            self.sock.sendto(pong, addr)
        except OSError:
            pass

    def release_pads(self) -> None:
        """
        Unplug every virtual pad so Windows drops the device nodes instead of
        keeping greyed-out "Unknown" controllers after the server stops.

        Safe to call twice, and safe to call from the console-close handler.
        """
        for slot in self.slots:
            slot.close()

    def shutdown(self) -> None:
        self.running = False
        self._wake_loop()
        with self._pending_lock:
            self._pending.clear()
        with self.lock:
            peers = list(self.peers.values())
            self.peers.clear()
        for peer in peers:
            slot = self._slot_of(peer)
            if slot is not None:
                slot.reset()
        if self.web is not None:
            try:
                self.web.stop()
            except Exception:
                pass
        self.release_pads()
        if self.video is not None:
            try:
                self.video.stop()
            except Exception:
                pass
        try:
            self.sock.close()
        except Exception:
            pass
        for sock in (self._wake_recv, self._wake_send):
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
        self._wake_recv = None
        self._wake_send = None
        thread = self._status_thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)
        self._drain_logs()
        _end_high_res_timer()

    # ------------------------------------------------------------------ display
    def _banner_lines(self):
        ips = local_ips()
        mixed = len(set(self.slot_kinds)) > 1
        if mixed:
            first_ds4 = self.slot_kinds.index("ds4") + 1
            pad_name = (
                f"Xbox 360 (P1-{first_ds4 - 1}) + "
                f"DualShock 4 (P{first_ds4}-P{self.max_phones})"
            )
        else:
            pad_name = "DualShock 4" if self.pad_kind == "ds4" else "Xbox 360"
        lines = [
            "",
            f"  lemoGamePad ultimate  -  virtual {pad_name} gamepad",
            "  by Alam showkat",
            "  " + "-" * 58,
        ]
        errors = self._pad_errors()
        for error in errors:
            lines.append(f"  !! {error}")
        lines.append(f"  Control port : {self.port} (UDP)")
        if self.video is not None:
            lines.append(f"  Screen stream: {self.video.port} (TCP)")
        else:
            lines.append("  Screen stream: disabled")
        if self.web is not None:
            lines.append(f"  Browser pad  : {self.web.port} (TCP, Wi-Fi only)")
        else:
            lines.append("  Browser pad  : disabled")
        lines.append(f"  Controllers  : up to {self.max_phones} phones at once")
        if mixed:
            lines.append(
                "  Pads 5-8     : DS4/DirectInput (XInput only allows four pads)"
            )
        if os.name == "nt":
            driver = "OK (virtual gamepad driver installed)"
            if not _vigem_installed():
                driver = "MISSING - install it once (see messages above)"
            lines.append(f"  ViGEmBus     : {driver}")
        elif sys.platform.startswith("linux"):
            ready, reason = _uinput_status()
            status = "OK (virtual gamepad via /dev/uinput)" if ready else f"MISSING - {reason}"
            lines.append(f"  uinput       : {status}")
        for ip in ips:
            lines.append(f"  PC IP        : {ip}")
        if self.web is not None:
            label = "iOS Web pad " if self.web_tls else "Web pad     "
            for ip in ips:
                lines.append(f"  {label}: {self.web_url(ip)}")
            if self.web_plain_port:
                label = "Android HTTPS" if self.web_android_tls else "Android pad  "
                for ip in ips:
                    lines.append(f"  {label}: {self.web_plain_url(ip)}")
        checks = [("UDP", self.port)]
        if self.video is not None:
            checks.append(("TCP", self.video.port))
        if self.web is not None:
            checks.append(("TCP", self.web.port))
            if self.web_plain_port:
                checks.append(("TCP", self.web_plain_port))
        lines.extend(_firewall_lines(checks))
        lines.append("")
        lines.append("  Phone: open lemoGamePad ultimate, tap the status pill,")
        lines.append("         then tap 'Scan QR' and point the camera at the code below.")
        if self.web is not None:
            lines.append("  Browser: open the Web pad URL on any device on the same Wi-Fi.")
        lines.append("  " + "-" * 58)
        return lines

    def _pad_errors(self):
        errors = []
        for slot in self.slots:
            pad = slot.pad
            if pad is None:
                continue
            message = ""
            if not pad.ok:
                message = pad.error or "virtual gamepad unavailable"
            elif pad.rumble_error:
                message = f"rumble feedback unavailable: {pad.rumble_error}"
            if message and message not in errors:
                errors.append(message)
        return errors

    def web_url(self, ip: str, auto: bool = False) -> str:
        key = urllib.parse.quote(self.web_key, safe="")
        scheme = "https" if self.web_tls else "http"
        url = f"{scheme}://{ip}:{self.web_port}/?k={key}"
        return f"{url}&auto=1" if auto else url

    def web_plain_url(self, ip: str, auto: bool = False) -> str:
        key = urllib.parse.quote(self.web_key, safe="")
        scheme = "https" if self.web_android_tls else "http"
        url = f"{scheme}://{ip}:{self.web_plain_port}/?k={key}"
        return f"{url}&auto=1" if auto else url

    def _print_banner(self) -> None:
        for line in self._banner_lines():
            print(line)

        if self.qr_enabled:
            self._print_qr_codes(local_ips())

        if self.video is not None and self.video.problem:
            print(f"  !! {self.video.problem}")
        if self.web is not None and self.web.error:
            print(f"  !! {self.web.error}")
        print()

    def _print_qr_codes(self, ips) -> None:
        """Draw app/browser pairing codes and the guest auto-join variants."""
        if not ips:
            return
        first = ips[0]
        safe = first.replace(":", "-").replace(".", "_")
        print_qr(first, self.port, self.hostname, os.getcwd())
        print_qr_block(
            qr_payload(first, self.port, self.hostname, auto=True),
            os.getcwd(),
            f"lemoGamePad-guest-qr-{safe}.png",
            "Guest join link",
        )
        for extra in ips[1:]:
            extra_safe = extra.replace(":", "-").replace(".", "_")
            print(f"  Other address: {qr_payload(extra, self.port, self.hostname)}")
            save_qr_png(
                qr_payload(extra, self.port, self.hostname, auto=True),
                os.path.join(os.getcwd(), f"lemoGamePad-guest-qr-{extra_safe}.png"),
            )
        if self.wifi_qr:
            network = None
            reason = ""
            try:
                network = detect_wifi()
            except Exception as exc:  # pragma: no cover - OS command failure
                reason = str(exc)
            if network:
                print_qr_block(
                    network.payload(),
                    os.getcwd(),
                    "lemoGamePad-wifi-qr.png",
                    "Wi-Fi join QR",
                    hide_payload=True,
                )
            else:
                print(
                    "  Wi-Fi QR unavailable: "
                    + (reason or "active network details could not be read")
                )
        if self.web is None:
            return
        # The browser pad gets its own scannable code: point any phone camera
        # at it and the page opens directly. The guest variant lands in AUTO.
        print_qr_block(
            self.web_url(first),
            os.getcwd(),
            f"lemoGamePad-web-qr-{safe}.png",
            "Browser link",
        )
        print_qr_block(
            self.web_url(first, auto=True),
            os.getcwd(),
            f"lemoGamePad-web-guest-qr-{safe}.png",
            "Browser guest link",
        )
        for extra in ips[1:]:
            extra_safe = extra.replace(":", "-").replace(".", "_")
            name = f"lemoGamePad-web-qr-{extra_safe}.png"
            if save_qr_png(self.web_url(extra), os.path.join(os.getcwd(), name)):
                print(f"  Browser QR   : {name}")
            save_qr_png(
                self.web_url(extra, auto=True),
                os.path.join(
                    os.getcwd(), f"lemoGamePad-web-guest-qr-{extra_safe}.png"
                ),
            )

    def _announce_network_change(self) -> None:
        """
        Re-print the advertised addresses after the PC's IP changes.

        The banner, the printed links and the saved QR images were produced
        once at startup, so a laptop that joined another Wi-Fi network kept
        advertising an address that no longer existed: the old link and its QR
        code then failed on the phone and on the PC alike. The sockets listen
        on every interface, so only the advertised address needs refreshing.
        """
        ips = [socket.inet_ntoa(packed) for packed in self._ip_cache]
        print()
        print("  " + "-" * 58)
        print("  Network changed - phones must use the new address:")
        for ip in ips:
            print(f"  PC IP        : {ip}")
        if self.web is not None:
            label = "iOS Web pad " if self.web_tls else "Web pad     "
            for ip in ips:
                print(f"  {label}: {self.web_url(ip)}")
            if self.web_plain_port:
                label = "Android HTTPS" if self.web_android_tls else "Android pad  "
                for ip in ips:
                    print(f"  {label}: {self.web_plain_url(ip)}")
        print("  " + "-" * 58)
        if self.qr_enabled:
            self._print_qr_codes(ips)
        print()

    def _log(self, message: str) -> None:
        """Queue a log line; never print on the packet-receive thread."""
        line = f"[{time.strftime('%H:%M:%S')}] {message}"
        try:
            self._log_queue.put_nowait(line)
        except queue.Full:
            pass

    def _drain_logs(self) -> None:
        while True:
            try:
                line = self._log_queue.get_nowait()
            except queue.Empty:
                return
            if self._tty and self._status_live:
                sys.stdout.write("\r\x1b[K")
                self._status_live = False
            print(line)

    def _status_text(self) -> str:
        with self.lock:
            peers = sorted(self.peers.values(), key=lambda p: p.slot)
        if not peers:
            return "  waiting for controller..."

        parts = []
        for peer in peers:
            battery = f"{peer.battery}%" if peer.battery != 255 else "?"
            loss = ""
            if peer.lost:
                loss = f" {peer.lost} lost"
            parts.append(
                f"P{peer.slot + 1} {peer.addr[0]} "
                f"{peer.rate:4.0f} pkt/s{loss} bat {battery}"
            )
        head = f"  {len(peers)}/{self.max_phones} "
        return head + " | ".join(parts)

    def _status_loop(self) -> None:
        """
        Write the live status line from its own thread.

        Windows consoles block writes while the user has selected text
        (QuickEdit mode). With the old code that blocked the UDP receive loop
        itself, so the gamepad froze until the console was un-clicked. Status is
        cosmetic; input never waits for it.
        """
        while self.running:
            try:
                self._refresh_active_rumble()
                self._drain_logs()
                if time.time() - self._ip_cache_at >= 10.0:
                    if self._refresh_offer_addresses():
                        self._announce_network_change()
                self._status()
            except Exception:
                # A detached console can make stdout unusable; keep serving input.
                pass
            time.sleep(self.STATUS_INTERVAL)

    def _status(self) -> None:
        if not self._tty:
            # Log files and pipes: emit a line at most every 15 seconds. Check
            # before building the line so the other 29 ticks stay cheap.
            now = time.time()
            if now - self._last_plain_status < 15.0:
                return
            self._last_plain_status = now
            print(self._status_text().strip())
            return

        line = self._status_text()
        width = 110
        try:
            width = max(40, os.get_terminal_size().columns - 1)
        except OSError:
            pass
        if len(line) > width:
            line = line[: width - 3] + "..."

        sys.stdout.write("\r\x1b[K" + line)
        sys.stdout.flush()
        self._status_live = True


def _firewall_rule(port: int, proto: str) -> dict:
    """Ask Windows about the inbound rule allow_firewall.ps1 creates.

    Returns {} when the state cannot be determined (not Windows, netsh
    missing, no permission), so a real machine is never told a lie.
    """
    if os.name != "nt":
        return {}
    name = f"lemoGamePad ultimate ({proto} {port})"
    try:
        res = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", f"name={name}", "verbose"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return {}
    text = f"{res.stdout or ''}\n{res.stderr or ''}"
    if res.returncode != 0 or "no rules match" in text.lower():
        return {"name": name, "port": port, "proto": proto, "present": False}
    fields = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip().lower()] = value.strip()
    # Localized Windows (or a different netsh build) uses translated keys. If
    # none of the expected fields parsed, report "unknown" instead of assuming
    # a healthy rule from the defaults below.
    if not any(k in fields for k in ("enabled", "action", "program", "profiles", "dir")):
        return {}
    program = fields.get("program", "").strip()
    if program.lower() in ("any", "*"):
        program = ""
    return {
        "name": name,
        "port": port,
        "proto": proto,
        "present": True,
        "enabled": fields.get("enabled", "yes").lower().startswith("yes"),
        "allow": fields.get("action", "allow").lower().startswith("allow"),
        "program": program,
    }


def _firewall_lines(checks) -> list:
    """Banner lines describing whether phones can actually reach this PC."""
    unknown = True
    problems = []
    for proto, port in checks:
        rule = _firewall_rule(port, proto)
        if not rule:
            continue
        unknown = False
        if not rule["present"]:
            problems.append((rule["name"], proto, port, "no inbound rule"))
        elif not rule["enabled"]:
            problems.append((rule["name"], proto, port, "rule is disabled"))
        elif not rule["allow"]:
            problems.append((rule["name"], proto, port, "rule does not allow traffic"))
        elif rule["program"] and getattr(sys, "frozen", False):
            want = os.path.normcase(os.path.abspath(sys.executable))
            have = os.path.normcase(os.path.abspath(rule["program"]))
            if want != have:
                problems.append((rule["name"], proto, port, f"rule points at {rule['program']}"))

    if unknown:
        return []
    if not problems:
        listing = " / ".join(f"{proto} {port}" for proto, port in checks)
        return [f"  Firewall     : OK ({listing} allowed)"]

    lines = ["  !! Windows Firewall is NOT open for this app."]
    lines.append("     Phones will scan forever with \"no reply\". Run once, as Administrator:")
    for name, proto, port, why in problems:
        # A rule that exists but points at another copy of the EXE has to go
        # first: "add" would only create a second rule with the same name.
        if why.startswith("rule points at"):
            lines.append(f"       netsh advfirewall firewall delete rule name=\"{name}\"")
        lines.append(f"       netsh advfirewall firewall add rule name=\"{name}\" dir=in " +
                     f"action=allow protocol={proto} localport={port} profile=any")
    lines.append(f"     ({problems[0][3]} - the line above recreates the rule)")
    return lines


# --------------------------------------------------------------- dependencies
# A fresh PC needs three things before a phone can drive a game: the Python
# packages (source runs only - the EXE bundles them), the signed ViGEmBus
# kernel driver, and inbound firewall rules.  All three are handled below so
# "download the EXE and double-click it" is genuinely the whole install.
#
# ViGEmBus is pinned to the official Nefarius build and checked against its
# SHA-256 instead of asking GitHub for "latest": a driver that Windows is about
# to trust should never change silently.

VIGEM_VERSION = "1.22.0"
VIGEM_SETUP_URL = (
    "https://github.com/nefarius/ViGEmBus/releases/download/"
    f"v{VIGEM_VERSION}/ViGEmBus_{VIGEM_VERSION}_x64_x86_arm64.exe"
)
VIGEM_SETUP_SHA256 = "89220a7865076b342892f98865f3499fb7c4cfd673159e89d352c360fd014c6a"
VIGEM_SETUP_SIZE = 6_278_576
VIGEM_PAGE = f"https://github.com/nefarius/ViGEmBus/releases/tag/v{VIGEM_VERSION}"


def _vigem_installed() -> bool:
    """True when the signed ViGEmBus kernel driver is registered."""
    if os.name != "nt":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\ViGEmBus"
        ):
            return True
    except OSError:
        return False


def _run_elevated(program: str, params: str, workdir: str = "") -> int:
    """Run [program] behind a UAC prompt and wait for it to finish.

    Returns the exit code, -1 if it could not start, or -2 if the user
    declined the UAC prompt.
    """
    if os.name != "nt":
        return -1
    try:
        import ctypes
        from ctypes import wintypes

        SEE_MASK_NOCLOSEPROCESS = 0x00000040
        ERROR_CANCELLED = 1223

        class SHELLEXECUTEINFOW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("fMask", ctypes.c_ulong),
                ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR),
                ("lpFile", wintypes.LPCWSTR),
                ("lpParameters", wintypes.LPCWSTR),
                ("lpDirectory", wintypes.LPCWSTR),
                ("nShow", ctypes.c_int),
                ("hInstApp", wintypes.HINSTANCE),
                ("lpIDList", ctypes.c_void_p),
                ("lpClass", wintypes.LPCWSTR),
                ("hkeyClass", wintypes.HKEY),
                ("dwHotKey", wintypes.DWORD),
                ("hIcon", wintypes.HANDLE),
                ("hProcess", wintypes.HANDLE),
            ]

        info = SHELLEXECUTEINFOW()
        info.cbSize = ctypes.sizeof(info)
        info.fMask = SEE_MASK_NOCLOSEPROCESS
        info.lpVerb = "runas"
        info.lpFile = program
        info.lpParameters = params
        info.lpDirectory = workdir or None
        info.nShow = 0  # SW_HIDE; the installer itself runs with /qn
        shell32 = ctypes.windll.shell32
        shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(SHELLEXECUTEINFOW)]
        shell32.ShellExecuteExW.restype = wintypes.BOOL
        kernel32 = ctypes.windll.kernel32
        if not shell32.ShellExecuteExW(ctypes.byref(info)):
            # ctypes.GetLastError() does not exist; read it from kernel32 before
            # another call can overwrite the thread's last-error value.
            kernel32.GetLastError.argtypes = []
            kernel32.GetLastError.restype = wintypes.DWORD
            return -2 if kernel32.GetLastError() == ERROR_CANCELLED else -1

        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.GetExitCodeProcess.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        try:
            kernel32.WaitForSingleObject(info.hProcess, 0xFFFFFFFF)
            code = wintypes.DWORD()
            kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
            return int(code.value)
        finally:
            kernel32.CloseHandle(info.hProcess)
    except Exception:
        return -1


def _system32() -> str:
    """A system-owned folder to use as the working directory for elevated tools.

    Launching an installer or shell with a user-writable cwd (``%LOCALAPPDATA%``
    or ``%TEMP%``) lets a low-privilege process plant a DLL that the elevated
    process then loads. System32 is ACL-protected, so it is the safe default.
    """
    root = os.environ.get("SystemRoot") or r"C:\Windows"
    path = os.path.join(root, "System32")
    return path if os.path.isdir(path) else root


def _setup_folder() -> str:
    base = os.path.join(
        os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(), "lemoGamePad"
    )
    try:
        os.makedirs(base, exist_ok=True)
        return base
    except OSError:
        # A locked-down LOCALAPPDATA must not stop the server from starting.
        fallback = os.path.join(tempfile.gettempdir(), "lemoGamePad")
        os.makedirs(fallback, exist_ok=True)
        return fallback


def _file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_vigem_setup() -> str:
    """Download the pinned ViGEmBus setup, verifying its size and SHA-256."""
    dest = os.path.join(_setup_folder(), f"ViGEmBus_{VIGEM_VERSION}.exe")
    if os.path.isfile(dest) and os.path.getsize(dest) == VIGEM_SETUP_SIZE:
        if _file_sha256(dest) == VIGEM_SETUP_SHA256:
            return dest
        try:
            os.remove(dest)
        except OSError:
            pass

    part = dest + ".part"
    print(f"  ViGEmBus     : downloading {VIGEM_VERSION} from GitHub (6 MB) ...")
    request = urllib.request.Request(
        VIGEM_SETUP_URL, headers={"User-Agent": "lemoGamePad-ultimate"}
    )
    digest = hashlib.sha256()
    size = 0
    try:
        with urllib.request.urlopen(request, timeout=60) as response, open(part, "wb") as out:
            while True:
                chunk = response.read(128 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > VIGEM_SETUP_SIZE + 1024 * 1024:
                    raise OSError("download is larger than expected")
                digest.update(chunk)
                out.write(chunk)
        if size != VIGEM_SETUP_SIZE or digest.hexdigest() != VIGEM_SETUP_SHA256:
            raise OSError(
                f"checksum mismatch (got {size} bytes, sha256 {digest.hexdigest()})"
            )
        os.replace(part, dest)
    except Exception:
        try:
            os.remove(part)
        except OSError:
            pass
        raise
    return dest


def _ensure_vigem(install: bool) -> None:
    """Install the virtual gamepad driver when it is missing."""
    if os.name != "nt" or _vigem_installed():
        return
    print("  ViGEmBus     : MISSING - this signed driver creates the virtual pad.")
    if not install:
        print(f"     Install it once from {VIGEM_PAGE}")
        print("     (or run without --no-install-deps to let this server do it)")
        return
    try:
        setup = _download_vigem_setup()
    except Exception as exc:
        print(f"  !! ViGEmBus download failed: {exc}")
        print(f"     Install it manually from {VIGEM_PAGE}")
        return

    # The download lives under %LOCALAPPDATA%\lemoGamePad, which the current
    # user (and any process running as that user) can modify. Re-check the
    # hash immediately before handing the file to the elevated installer so a
    # swap between download and launch is at least detected.
    try:
        if (
            os.path.getsize(setup) != VIGEM_SETUP_SIZE
            or _file_sha256(setup) != VIGEM_SETUP_SHA256
        ):
            raise OSError("installer changed on disk after download")
    except OSError as exc:
        print(f"  !! ViGEmBus installer could not be verified: {exc}")
        print(f"     Install it manually from {VIGEM_PAGE}")
        return

    log = os.path.join(_setup_folder(), "ViGEmBus-install.log")
    code = -1
    for attempt in (1, 2):
        if attempt == 2:
            print("  ViGEmBus     : driver did not register, trying once more ...")
        print("  ViGEmBus     : installing - Windows will ask for administrator permission.")
        code = _run_elevated(setup, f'/qn /norestart /l*v "{log}"', _system32())
        if code == -2:
            print("  !! ViGEmBus install was cancelled at the Windows prompt.")
            print(f"     Install it manually from {VIGEM_PAGE}")
            return
        if _vigem_installed():
            print("  ViGEmBus     : installed")
            return
        # 1.22.0 is documented to need two passes on some systems (e.g. when it
        # replaces an older driver), so try once more before giving up.
    print(f"  !! ViGEmBus could not be installed (setup exit code {code}).")
    print(f"     Install it manually from {VIGEM_PAGE}")
    print(f"     Setup log: {log}")


def _firewall_fix_commands(checks):
    """Return (netsh commands, unknown checks) for [checks].

    ``unknown`` lists the ports whose state netsh could not report (missing
    tool, no permission, localized output). Callers must not treat an unknown
    result as "already open".
    """
    commands = []
    unknown = []
    for proto, port in checks:
        rule = _firewall_rule(port, proto)
        if not rule:
            unknown.append((proto, port))
            continue
        good = rule["present"] and rule.get("enabled") and rule.get("allow")
        if good and rule.get("program") and getattr(sys, "frozen", False):
            want = os.path.normcase(os.path.abspath(sys.executable))
            have = os.path.normcase(os.path.abspath(rule["program"]))
            good = want == have
        if good:
            continue
        name = rule["name"]
        if rule["present"]:
            # "add" would only create a second rule with the same name.
            commands.append(f'netsh advfirewall firewall delete rule name="{name}"')
        commands.append(
            f'netsh advfirewall firewall add rule name="{name}" dir=in '
            f"action=allow protocol={proto} localport={port} profile=any"
        )
    return commands, unknown


def _ensure_firewall(checks, install: bool) -> None:
    """Open the inbound ports so phones can actually reach this PC."""
    if os.name != "nt":
        return
    try:
        commands, unknown = _firewall_fix_commands(checks)
    except Exception as exc:
        print(f"  Firewall     : could not query Windows Firewall ({exc})")
        return

    listing = " / ".join(f"{proto} {port}" for proto, port in checks)
    if not commands:
        if unknown:
            # Never print OK when netsh gave us nothing to go on.
            print(f"  Firewall     : unknown for {listing} (could not query Windows Firewall)")
            print("     If phones cannot connect, run pc\\allow_firewall.ps1 as Administrator.")
        return
    if not install:
        print(f"  Firewall     : NOT open for {listing} (auto-install disabled).")
        return

    print("  Firewall     : adding inbound rules - Windows will ask for administrator permission.")
    # Run the netsh lines through PowerShell -EncodedCommand. The previous
    # version wrote a .cmd file into %LOCALAPPDATA% and launched it elevated;
    # a local process could replace that file before the UAC prompt was
    # accepted. Encoding the script into the command line removes the
    # writable script, and System32 as the working directory removes the
    # DLL-planting hazard for the elevated process.
    script = "$ErrorActionPreference = 'Stop'\r\n" + "\r\n".join(commands)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    powershell = os.path.join(_system32(), "WindowsPowerShell", "v1.0", "powershell.exe")
    try:
        code = _run_elevated(
            powershell,
            f"-NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand {encoded}",
            _system32(),
        )
    except Exception as exc:
        print(f"  !! Could not start the firewall helper: {exc}")
        print("     Run pc\\allow_firewall.ps1 as Administrator.")
        return
    if code == -2:
        print("  !! Firewall rules were cancelled at the Windows prompt.")
        print("     Run pc\\allow_firewall.ps1 as Administrator.")
        return
    try:
        remaining, unknown = _firewall_fix_commands(checks)
    except Exception:
        remaining, unknown = [], []
    if remaining:
        print("  !! Could not add the firewall rules automatically.")
        print("     Run pc\\allow_firewall.ps1 as Administrator.")
        return
    if unknown:
        print(f"  Firewall     : rules submitted for {listing} (state could not be confirmed).")
        return
    print(f"  Firewall     : OK ({listing} allowed)")


def _python_packages_missing() -> list:
    """Packages needed when running from source (the EXE bundles them)."""
    import importlib.util

    wanted = []
    if os.name == "nt":
        wanted.append(("vgamepad", "vgamepad>=0.2.0"))
    else:
        wanted.append(("evdev", "evdev>=2.0.0"))
    wanted += [
        ("mss", "mss>=10.2.0"),
        ("PIL", "pillow>=13.0.0"),
        ("qrcode", "qrcode>=8.2"),
    ]
    missing = []
    for module, package in wanted:
        try:
            found = importlib.util.find_spec(module) is not None
        except Exception:
            found = False
        if not found:
            missing.append(package)
    return missing


def _ensure_python_packages(install: bool) -> None:
    """Source runs install their own requirements; frozen runs skip this."""
    if getattr(sys, "frozen", False):
        return
    missing = _python_packages_missing()
    if not missing:
        return
    names = ", ".join(package.split(">")[0] for package in missing)
    print(f"  Python deps  : missing {names}")
    if os.name != "nt":
        # Never pip-install behind the user's back on Linux: distributions
        # since PEP 668 refuse it in the system interpreter, and the fix is
        # usually a distro package or a virtualenv.
        print("     Install with: sudo sh pc/linux/install-linux.sh")
        print("     Then start it with: pc/linux/run.sh")
        print("     (or use your distribution's python-evdev / python-pillow packages)")
        return
    if not install:
        print("     Install with: python -m pip install -r pc\\requirements.txt")
        return
    print("  Python deps  : installing with pip ...")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *missing],
            capture_output=True,
            text=True,
            timeout=600,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception as exc:
        print(f"  !! pip failed: {exc}")
        return
    still = _python_packages_missing()
    if still:
        tail = (result.stderr or result.stdout or "").strip().splitlines()[-4:]
        print(f"  !! Could not install: {', '.join(p.split('>')[0] for p in still)}")
        for line in tail:
            print(f"     {line}")
        return
    print("  Python deps  : installed")


def _uinput_status() -> tuple[bool, str]:
    """(ready, reason) for the Linux virtual-pad backend."""
    try:
        from linux_pad import uinput_status
    except Exception as exc:  # pragma: no cover - broken installation
        return False, f"the Linux backend could not be loaded ({exc})"
    return uinput_status()


def _ensure_uinput() -> None:
    """Explain the one-time Linux setup needed to create a virtual pad."""
    ready, reason = _uinput_status()
    if ready:
        return
    print(f"  uinput       : {reason}")
    print("     One-time setup: sudo sh pc/linux/install-linux.sh")
    print("     Then run: pc/linux/run.sh")
    print("     Log out and back in if the new 'input' group is not active yet.")


def _ensure_dependencies(
    port: int, video_port, web_port, install: bool, web_plain_port=None
) -> None:
    """Bring a fresh PC up to the point where a phone can connect."""
    _ensure_python_packages(install)
    if os.name == "nt":
        _ensure_vigem(install)
    elif sys.platform.startswith("linux"):
        _ensure_uinput()
    checks = [("UDP", port)]
    if video_port:
        checks.append(("TCP", video_port))
    if web_port:
        checks.append(("TCP", web_port))
    if web_plain_port:
        checks.append(("TCP", web_plain_port))
    _ensure_firewall(checks, install)


def local_ips():
    ips = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ips.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith("127."):
                ips.append(ip)
    except OSError:
        pass
    return ips or ["127.0.0.1"]


def _install_console_close_handler(on_close):
    """
    Run [on_close] when the user closes the console window (or logs off).

    A console window's X button terminates the process without running
    ``finally`` blocks, which used to leave the ViGEm pads plugged in as
    "Unknown" devices. Windows gives the handler a few seconds to tidy up.
    """
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        routine = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)

        def _handler(event: int) -> bool:
            # Ctrl+Break (1): tidy up, then let the default handler kill us.
            if event == 1:
                try:
                    on_close()
                except Exception:
                    pass
                return False
            # 2 = close, 5 = logoff, 6 = shutdown. Ctrl+C stays with Python.
            if event in (2, 5, 6):
                try:
                    on_close()
                except Exception:
                    pass
                return True
            return False

        callback = routine(_handler)
        if not ctypes.windll.kernel32.SetConsoleCtrlHandler(callback, True):
            return None
        # The callback must outlive this function or Windows calls freed memory.
        return callback
    except Exception:
        return None


def valid_web_key(key: str) -> bool:
    """True for a key that is safe to embed in a URL query string."""
    return (
        8 <= len(key) <= 64
        and all(char.isalnum() or char in "-_" for char in key)
    )


def load_or_create_web_key(path: str) -> str:
    """Load a persistent browser key, creating one on first use.

    An iPhone Home Screen shortcut keeps its original ``?k=`` URL. A key that
    changes on every server run therefore breaks that shortcut. ``--web-key-file``
    stores the generated key and reuses it on later runs. An explicit
    ``--web-key`` still wins, and an unreadable file degrades to a random key
    rather than stopping the server.
    """
    if not path:
        return ""
    try:
        with open(path, "r", encoding="ascii") as handle:
            key = handle.read().strip()
        if valid_web_key(key):
            return key
        print(f"Ignoring invalid browser key in {path}; generating a new one.")
    except FileNotFoundError:
        pass
    except OSError as exc:
        print(f"Could not read browser key file {path}: {exc}")
        return ""

    key = secrets.token_urlsafe(6)
    try:
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, exist_ok=True)
        # 0600: the key grants access to the local gamepad page.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as handle:
            handle.write(key + "\n")
    except OSError as exc:
        print(f"Could not save browser key file {path}: {exc}")
        return ""
    return key


def resolve_web_key(explicit: str, path: str) -> str:
    """Explicit ``--web-key`` wins; otherwise reuse/create the saved key."""
    return explicit or load_or_create_web_key(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="lemoGamePad ultimate - virtual gamepad server (by Alam showkat)"
    )
    ap.add_argument("--port", type=int, default=9876, help="control UDP port (default 9876)")
    ap.add_argument(
        "--pad",
        choices=["x360", "ds4"],
        default="x360",
        help="virtual pad type: x360 (best compatibility) or ds4",
    )
    ap.add_argument(
        "--max-phones",
        type=int,
        default=8,
        help="how many phones can share this PC at once, 1-8 (default 8)",
    )
    ap.add_argument("--no-rumble", action="store_true", help="do not forward rumble to the phone")
    ap.add_argument("--no-video", action="store_true", help="disable the PC screen stream")
    ap.add_argument(
        "--video-port",
        type=int,
        default=None,
        help="screen stream TCP port (default: control port + 1)",
    )
    ap.add_argument(
        "--no-web",
        action="store_true",
        help="disable the browser gamepad (local web page)",
    )
    ap.add_argument(
        "--web-port",
        type=int,
        default=None,
        help="browser gamepad HTTP/WebSocket port (default: control port + 2)",
    )
    ap.add_argument(
        "--web-plain-port",
        type=int,
        default=None,
        help="extra HTTP/WSS port when TLS is on (default: web port + 1, 0 disables)",
    )
    ap.add_argument(
        "--web-key",
        default="",
        help="fixed browser pairing key (default: random for each run)",
    )
    ap.add_argument(
        "--web-key-file",
        default="",
        metavar="PATH",
        help=(
            "store/reuse the browser key in PATH, so Home Screen and bookmarked "
            "URLs keep working after a restart (ignored when --web-key is set)"
        ),
    )
    ap.add_argument(
        "--web-tls-cert",
        default="",
        metavar="PATH",
        help="serve the browser pad over HTTPS using this PEM certificate (needs --web-tls-key)",
    )
    ap.add_argument(
        "--web-tls-key",
        default="",
        metavar="PATH",
        help="private key for --web-tls-cert, used for HTTPS/WSS and iOS offline launch",
    )
    ap.add_argument(
        "--web-android-tls-cert",
        default="",
        metavar="PATH",
        help="separate PEM certificate for the Android pad on the extra port",
    )
    ap.add_argument(
        "--web-android-tls-key",
        default="",
        metavar="PATH",
        help="private key for --web-android-tls-cert",
    )
    ap.add_argument("--video-fps", type=int, default=60, help="screen stream frame rate, capped at 60 (default 60)")
    ap.add_argument("--video-width", type=int, default=480, help="balanced-profile stream width in pixels (default 480)")
    ap.add_argument("--video-quality", type=int, default=42, help="balanced-profile JPEG quality 20-90 (default 42)")
    ap.add_argument("--no-qr", action="store_true", help="do not print the pairing QR code")
    ap.add_argument(
        "--wifi-qr",
        action="store_true",
        help="also print a QR for the active Wi-Fi network (contains the password)",
    )
    ap.add_argument(
        "--no-install-deps",
        action="store_true",
        help="do not auto-install Python packages / ViGEmBus or open the firewall (Windows)",
    )
    ap.add_argument("--list-ip", action="store_true", help="print local IPs and exit")
    args = ap.parse_args(argv)

    if args.web_key and args.web_key_file:
        print("Both --web-key and --web-key-file given; using --web-key.")

    # Validate before --list-ip so a bad configuration is never silently
    # accepted for that invocation.
    if not 1 <= args.max_phones <= Server.MAX_PHONES:
        ap.error(f"--max-phones must be between 1 and {Server.MAX_PHONES}")
    if not 1 <= args.video_fps <= 60:
        ap.error("--video-fps must be between 1 and 60 (60 is the ceiling)")
    if not 160 <= args.video_width <= 1280:
        ap.error("--video-width must be between 160 and 1280")
    if not 20 <= args.video_quality <= 90:
        ap.error("--video-quality must be between 20 and 90")
    if not 1 <= args.port <= 65535:
        ap.error("--port must be between 1 and 65535")
    if args.video_port is not None and not 1 <= args.video_port <= 65535:
        ap.error("--video-port must be between 1 and 65535")
    video_port = None if args.no_video else (args.video_port or args.port + 1)
    if video_port is not None and video_port > 65535:
        ap.error(
            "the default video port would be 65536; "
            "use a lower --port or pass --video-port"
        )
    web_port = None
    if not args.no_web:
        web_port = args.web_port or args.port + 2
        if not 1 <= web_port <= 65535:
            ap.error("--web-port must be between 1 and 65535")
        if web_port == video_port:
            ap.error("--web-port must differ from the screen stream port")
        if web_port == args.port:
            # UDP and TCP can share a number, but using different ports keeps
            # firewall rules and logs unambiguous.
            ap.error("--web-port must differ from the control port")

    if bool(args.web_tls_cert) != bool(args.web_tls_key):
        ap.error("--web-tls-cert and --web-tls-key must be given together")

    if args.list_ip:
        for ip in local_ips():
            print(ip)
        return 0

    # An explicit key always wins; the file is only a fallback for installs
    # that want a stable Home Screen URL on an iPhone.
    web_key = resolve_web_key(args.web_key, args.web_key_file)

    if not sys.stdout.isatty():
        try:
            sys.stdout.reconfigure(line_buffering=True)
        except Exception:
            pass

    web_tls_context = None
    if args.web_tls_cert:
        try:
            web_tls_context = build_tls_context(args.web_tls_cert, args.web_tls_key)
        except (OSError, ssl.SSLError) as exc:
            print(f"Could not load browser pad TLS certificate: {exc}")
            return 1
    if bool(args.web_tls_cert) != bool(args.web_tls_key):
        ap.error("--web-tls-cert and --web-tls-key must be given together")

    android_tls_context = None
    if args.web_android_tls_cert:
        try:
            android_tls_context = build_tls_context(
                args.web_android_tls_cert, args.web_android_tls_key
            )
        except (OSError, ssl.SSLError) as exc:
            print(f"Could not load Android pad TLS certificate: {exc}")
            return 1
    if bool(args.web_android_tls_cert) != bool(args.web_android_tls_key):
        ap.error("--web-android-tls-cert and --web-android-tls-key must be given together")

    web_plain_port = None
    if web_port is not None:
        if args.web_plain_port is not None:
            if not 0 <= args.web_plain_port <= 65535:
                ap.error("--web-plain-port must be between 1 and 65535 (0 disables it)")
            web_plain_port = args.web_plain_port or None
        elif (web_tls_context is not None or android_tls_context is not None) and web_port < 65535:
            web_plain_port = web_port + 1
        if web_plain_port is not None:
            if web_plain_port == args.port:
                ap.error("--web-plain-port must differ from the control port")
            if video_port is not None and web_plain_port == video_port:
                ap.error("--web-plain-port must differ from the screen stream port")
            if web_plain_port == web_port:
                ap.error("--web-plain-port must differ from the browser pad port")

    # One-time setup: Python packages (source only), the platform's virtual
    # pad driver (ViGEmBus on Windows, uinput on Linux) and the firewall.
    _ensure_dependencies(
        args.port,
        video_port,
        web_port,
        install=not args.no_install_deps,
        web_plain_port=web_plain_port,
    )

    try:
        server = Server(
            args.port,
            args.pad,
            video_port=args.video_port,
            video_fps=args.video_fps,
            video_width=args.video_width,
            video_quality=args.video_quality,
            video_enabled=not args.no_video,
            qr_enabled=not args.no_qr,
            wifi_qr=args.wifi_qr,
            max_phones=args.max_phones,
            web_port=web_port,
            web_enabled=not args.no_web,
            web_key=web_key,
            web_tls_context=web_tls_context,
            web_plain_port=web_plain_port,
            web_android_tls_context=android_tls_context,
        )
    except OSError as exc:
        print(f"Could not listen on UDP {args.port}: {exc}")
        print("Another copy of lemoGamePad-server may already be running.")
        return 1

    server.rumble_enabled = not args.no_rumble

    def _stop(_signum, _frame):
        raise KeyboardInterrupt

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _stop)
        except Exception:
            pass

    # Keep a reference for the lifetime of the process.
    _console_handler = _install_console_close_handler(server.release_pads)

    try:
        server.run()
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        # Unplug the virtual pads so the OS drops the device nodes instead of
        # leaving "Unknown" ghost controllers behind.
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
