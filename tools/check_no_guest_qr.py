#!/usr/bin/env python3
"""Guard against reintroducing guest QR / auto-join links.

    python3 tools/check_no_guest_qr.py

Historical CHANGELOG and REVIEW entries are allowed to mention the old 2.1.0
feature. This check only covers active runtime sources and current docs, where
a guest code would silently override a player's saved seat again.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

ACTIVE_FILES = (
    "README.md",
    "docs/ANDROID.md",
    "docs/BUILDING.md",
    "docs/COMMAND-LINE.md",
    "docs/PROTOCOL.md",
    "docs/WEB.md",
    "docs/index.html",
    "docs/TROUBLESHOOTING.md",
    "rust/src/cli.rs",
    "rust/src/proto.rs",
    "rust/src/server.rs",
    "rust/src/web.rs",
    "rust/src/gui/main.rs",
    "android/app/src/main/java/com/alamshowkat/lemogamepad/MainActivity.kt",
    "android/app/src/main/java/com/alamshowkat/lemogamepad/ScanActivity.kt",
    "android/app/src/main/java/com/alamshowkat/lemogamepad/SettingsPanel.kt",
    "pc/desktop_gui.py",
    "pc/vpad_server.py",
    "pc/web/app.js",
    "pc/web/index.html",
)

FORBIDDEN = (
    "a=1",
    "&a=",
    "auto=1",
    "&auto=",
    "auto=true",
    "extra_auto",
    "auto_join",
    "guest_pad",
    "guest_web",
    "guest-qr",
    "guest qr",
    "guest join link",
    "browser guest",
    "app guest",
)


def main() -> int:
    failures: list[str] = []
    for relative in ACTIVE_FILES:
        path = ROOT / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lowered = text.lower()
        for marker in FORBIDDEN:
            needle = marker.lower()
            start = 0
            while True:
                index = lowered.find(needle, start)
                if index < 0:
                    break
                line = lowered.count("\n", 0, index) + 1
                failures.append(f"{relative}:{line}: {marker}")
                start = index + len(needle)

    if failures:
        print("guest QR guard FAILED:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print(f"guest QR guard passed: {len(ACTIVE_FILES)} active files clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
