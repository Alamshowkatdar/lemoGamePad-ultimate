"""Read the PC's current Wi-Fi details and build a WIFI: setup QR payload.

The QR contains the plaintext network password. Never put the payload in logs,
status files, console banners or clipboard messages; only render/save it when
the user explicitly asks for the Wi-Fi QR.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class WifiNetwork:
    ssid: str
    password: str = ""
    hidden: bool = False

    def payload(self) -> str:
        return wifi_payload(self)


def escape(value: str) -> str:
    """Escape the five characters reserved by the WIFI: QR format."""
    for char in ("\\", ";", ",", ":", '"'):
        value = value.replace(char, "\\" + char)
    return value


def wifi_payload(network: WifiNetwork) -> str:
    if network.password:
        payload = "WIFI:T:WPA;"
    else:
        payload = "WIFI:T:nopass;"
    payload += f"S={escape(network.ssid)};"
    if network.password:
        payload += f"P={escape(network.password)};"
    if network.hidden:
        payload += "H=true;"
    return payload + ";"


def _run(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout


def _value_after(lines: list[str], marker: str) -> str:
    for line in lines:
        stripped = line.strip()
        if stripped.lower().startswith(marker.lower()) and ":" in stripped:
            return stripped.split(":", 1)[1].strip().strip('"')
    return ""


def _detect_linux() -> Optional[WifiNetwork]:
    if not shutil.which("nmcli"):
        return None
    ssid = ""
    for line in _run(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"]).splitlines():
        parts = line.split(":", 1)
        if len(parts) == 2 and parts[0].strip() == "yes" and parts[1].strip():
            ssid = parts[1].strip()
            break
    if not ssid:
        return None
    key_mgmt = _run(
        ["nmcli", "-g", "802-11-wireless-security.key-mgmt", "connection", "show", ssid]
    ).strip()
    if "802-1x" in key_mgmt:
        # Enterprise networks have no shareable pre-shared key.
        return None
    if not key_mgmt or key_mgmt == "none":
        return WifiNetwork(ssid=ssid)
    password = _run(
        ["nmcli", "-s", "-g", "802-11-wireless-security.psk", "connection", "show", ssid]
    ).strip()
    if not password:
        return None
    return WifiNetwork(ssid=ssid, password=password)


def _detect_windows() -> Optional[WifiNetwork]:
    ssid = _value_after(
        _run(["netsh", "wlan", "show", "interfaces"]).splitlines(), "SSID"
    )
    if not ssid:
        return None
    profile = _run(
        ["netsh", "wlan", "show", "profile", f"name={ssid}", "key=clear"]
    ).splitlines()
    password = _value_after(profile, "Key Content")
    auth = _value_after(profile, "Authentication")
    if password:
        return WifiNetwork(ssid=ssid, password=password)
    if "open" in auth.lower() or not auth:
        return WifiNetwork(ssid=ssid)
    # WEP/enterprise or a profile whose key needs Administrator access.
    return None


def detect() -> Optional[WifiNetwork]:
    """Return the active Wi-Fi network, or None when it cannot be read."""
    if sys.platform.startswith("linux"):
        return _detect_linux()
    if sys.platform == "win32":
        return _detect_windows()
    return None


def prepare_private_png(path: str) -> None:
    """Create/restrict a PNG before writing so a PSK is never briefly world-readable."""
    if os.name != "posix":
        return
    try:
        if os.path.exists(path):
            os.chmod(path, 0o600)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.close(fd)
    except OSError:
        pass


def save_png(payload: str, path: str) -> bool:
    """Save a QR PNG with owner-only permissions; the payload contains a PSK."""
    from vpad_server import save_qr_png

    prepare_private_png(path)
    ok = save_qr_png(payload, path)
    if ok:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    return ok
