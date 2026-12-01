#!/usr/bin/env python3
"""Smoke-test a built receiver without a phone, browser or display.

    python3 tools/smoke_test.py --binary rust/target/release/lemoGamePad-server

The check starts the real binary on random ports with a temporary home, then
verifies the stable key file, the browser page gate, the WebSocket handshake,
the embedded build identity, the no-guest/net pad assets, and that this
process does not bind UDP 5353.
"""

from __future__ import annotations

import argparse
import base64
import glob
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HANDSHAKE_TIMEOUT = 1.5
START_TIMEOUT = 12.0


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def ports() -> tuple[int, int, int]:
    picked: set[int] = set()
    while len(picked) < 3:
        picked.add(free_port())
    values = sorted(picked)
    return values[0], values[1], values[2]


def http_status(port: int, query: str) -> int:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request("GET", f"/{query}")
        return connection.getresponse().status
    finally:
        connection.close()


def http_body(port: int, path: str) -> str:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request("GET", f"/{path}")
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"GET /{path} returned HTTP {response.status}")
        return response.read().decode("utf-8", "replace")
    finally:
        connection.close()


def wait_ready(port: int, key: str) -> None:
    deadline = time.monotonic() + START_TIMEOUT
    last = "not responding"
    while time.monotonic() < deadline:
        try:
            good = http_status(port, f"?k={key}")
            bad = http_status(port, "")
            if good == 200 and bad == 401:
                return
            last = f"HTTP {good}/{bad}"
        except OSError as error:
            last = str(error)
        time.sleep(0.15)
    raise RuntimeError(f"receiver did not become ready: {last}")


def read_exact(sock: socket.socket, count: int, buf: bytes) -> tuple[bytes, bytes]:
    while len(buf) < count:
        chunk = sock.recv(4096)
        if not chunk:
            raise RuntimeError("socket closed during WebSocket handshake")
        buf += chunk
    return buf[:count], buf[count:]


def ws_handshake(port: int, key: str) -> dict:
    nonce = base64.b64encode(os.urandom(16)).decode("ascii")
    request = (
        f"GET /ws?k={key} HTTP/1.1\r\n"
        f"Host: 127.0.0.1:{port}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {nonce}\r\n"
        "Sec-WebSocket-Version: 13\r\n"
        f"Origin: http://127.0.0.1:{port}\r\n\r\n"
    )
    with socket.create_connection(("127.0.0.1", port), 3) as sock:
        sock.settimeout(HANDSHAKE_TIMEOUT)
        sock.sendall(request.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = sock.recv(4096)
            if not chunk:
                raise RuntimeError("socket closed before HTTP 101")
            buf += chunk
        head, buf = buf.split(b"\r\n\r\n", 1)
        status = head.splitlines()[0].decode("ascii", "replace")
        if "101" not in status:
            raise RuntimeError(f"WebSocket upgrade failed: {status}")

        first, buf = read_exact(sock, 2, buf)
        length = first[1] & 0x7F
        offset = 2
        if length == 126:
            size, buf = read_exact(sock, 2, buf)
            length = int.from_bytes(size, "big")
            offset = 2
        elif length == 127:
            size, buf = read_exact(sock, 8, buf)
            length = int.from_bytes(size, "big")
            offset = 8
        payload, _ = read_exact(sock, length, buf)
        message = json.loads(payload.decode("utf-8"))
        if message.get("t") != "h":
            raise RuntimeError(f"unexpected first WebSocket message: {message}")
        return message


def udp_5353_pids() -> set[int]:
    """Return PIDs with an IPv4/IPv6 UDP 5353 socket (best effort)."""
    pids: set[int] = set()
    if sys.platform.startswith("linux"):
        inodes: set[str] = set()
        for path in ("/proc/net/udp", "/proc/net/udp6"):
            try:
                lines = Path(path).read_text(encoding="utf-8").splitlines()[1:]
            except OSError:
                continue
            for line in lines:
                fields = line.split()
                if len(fields) < 10:
                    continue
                try:
                    port = int(fields[1].rsplit(":", 1)[1], 16)
                except (IndexError, ValueError):
                    continue
                if port == 5353:
                    inodes.add(fields[9])
        for proc in glob.glob("/proc/[0-9]*"):
            pid = int(os.path.basename(proc))
            try:
                fds = os.listdir(os.path.join(proc, "fd"))
            except OSError:
                continue
            for fd in fds:
                try:
                    target = os.readlink(os.path.join(proc, "fd", fd))
                except OSError:
                    continue
                match = re.fullmatch(r"socket:\[(\d+)\]", target)
                if match and match.group(1) in inodes:
                    pids.add(pid)
    elif sys.platform == "win32":
        output = subprocess.run(
            ["netstat", "-ano", "-p", "udp"], capture_output=True, text=True
        ).stdout
        for line in output.splitlines():
            fields = line.split()
            if len(fields) >= 5 and re.search(r":5353$", fields[1]):
                try:
                    pids.add(int(fields[-1]))
                except ValueError:
                    pass
    return pids


def stop(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=4)
    except subprocess.TimeoutExpired:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False)
        else:
            process.kill()
        process.wait(timeout=4)


def wait_for_key(home: Path) -> str:
    path = home / "lemoGamePad-web.key"
    deadline = time.monotonic() + START_TIMEOUT
    while not path.is_file() and time.monotonic() < deadline:
        time.sleep(0.05)
    if not path.is_file():
        raise RuntimeError(f"no stable key file at {path}")
    if os.name == "posix" and (path.stat().st_mode & 0o077):
        raise RuntimeError(f"key file is not owner-only: {oct(path.stat().st_mode & 0o777)}")
    return path.read_text(encoding="ascii").strip()


def launch(binary: Path, home: Path, ports_: tuple[int, int, int]) -> subprocess.Popen:
    control, video, web = ports_
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    env["LEMO_GAMEPAD_STATUS_FILE"] = str(home / "status.json")
    args = [
        str(binary),
        "--no-qr",
        "--no-video",
        "--no-install-deps",
        "--port", str(control),
        "--video-port", str(video),
        "--web-port", str(web),
    ]
    return subprocess.Popen(
        args,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, help="built lemoGamePad-server binary")
    parser.add_argument("--expected-version", help="semver printed by --version")
    args = parser.parse_args()

    binary = Path(args.binary).resolve()
    if not binary.is_file():
        print(f"smoke test FAILED: no binary at {binary}", file=sys.stderr)
        return 1

    try:
        identity = subprocess.run(
            [str(binary), "--version"], capture_output=True, text=True, timeout=5
        ).stdout.strip()
        if "git" not in identity:
            raise RuntimeError(f"--version did not report a git SHA: {identity!r}")
        if args.expected_version and args.expected_version not in identity:
            raise RuntimeError(f"--version is {identity!r}, expected {args.expected_version}")
        print(f"  version ok: {identity}")

        chosen = ports()
        with tempfile.TemporaryDirectory(prefix="lmgb-smoke-") as tmp:
            home = Path(tmp)
            first = launch(binary, home, chosen)
            try:
                key = wait_for_key(home)
                wait_ready(chosen[2], key)
                handshake = ws_handshake(chosen[2], key)
                url = handshake.get("url", "")
                if f":{chosen[2]}" not in url or "?" not in url:
                    raise RuntimeError(f"handshake URL is missing port/key: {url!r}")
                if not isinstance(handshake.get("ips"), list) or not handshake["ips"]:
                    raise RuntimeError(f"handshake has no LAN IPs: {handshake}")
                if first.pid in udp_5353_pids():
                    raise RuntimeError("receiver bound UDP 5353")
                page_script = http_body(chosen[2], "app.js")
                for marker in ("AUTO_JOIN", 'get("auto")', "auto=1"):
                    if marker in page_script:
                        raise RuntimeError(f"browser pad still has guest marker {marker!r}")
                if 'message.t === "net"' not in page_script:
                    raise RuntimeError("browser pad no longer handles the net notice")
                print(f"  key/page/ws ok: {url}")
                print("  no-guest/net ok: embedded pad has no auto-join and keeps the net card")
                print("  plain-only ok: no UDP 5353 listener from this process")
            finally:
                stop(first)

            second = launch(binary, home, chosen)
            try:
                if wait_for_key(home) != key:
                    raise RuntimeError("key changed across restarts")
                wait_ready(chosen[2], key)
                print("  restart ok: stable key and URL")
                if second.pid in udp_5353_pids():
                    raise RuntimeError("receiver bound UDP 5353 after restart")
            finally:
                stop(second)
    except Exception as error:
        print(f"smoke test FAILED: {error}", file=sys.stderr)
        return 1

    print("smoke test passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
