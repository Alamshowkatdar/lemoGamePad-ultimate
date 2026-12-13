#!/usr/bin/env python3
"""One build entrypoint for local releases and CI.

    python3 tools/build_release.py
    python3 tools/build_release.py --target host --android auto
    python3 tools/build_release.py --target linux --android skip --skip-tests
    python3 tools/build_release.py --check-only

The script checks versions, runs the core tests, builds the native panel (the
receiver is embedded in it), optionally builds Android, then assembles a
predictable tree:

    dist/<version>/<target>/...       binaries, scripts, licenses, manifest
    dist/<version>/*.tar.gz|zip       installable packages
    dist/<version>/SHA256SUMS.txt     every file in the release tree

No tag, commit, upload or dependency installation is performed here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
CORE_TESTS = (
    "test_protocol.py",
    "test_web.py",
    "test_desktop_gui.py",
    "test_multi.py",
    "test_latency.py",
)


def run(command: list[str], *, cwd: Path | None = None, env: dict | None = None) -> None:
    print(f"==> {' '.join(command)}", flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def output(command: list[str], *, cwd: Path | None = None) -> str:
    result = subprocess.run(
        command, cwd=cwd, check=False, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "command failed")
    return result.stdout.strip()


def version() -> str:
    text = (ROOT / "rust/Cargo.toml").read_text(encoding="utf-8")
    match = re.search(r'(?m)^version\s*=\s*"([0-9.]+)"', text)
    if match is None:
        raise RuntimeError("rust/Cargo.toml has no package version")
    value = match.group(1)
    parts = value.split(".")
    if len(parts) == 3 and parts[2] == "0":
        return f"{parts[0]}.{parts[1]}"
    return value


def arch() -> str:
    machine = platform.machine().lower()
    if machine in {"x86_64", "amd64"}:
        return "x86_64"
    if machine in {"aarch64", "arm64"}:
        return "arm64"
    return machine or "unknown"


def host_target() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    raise RuntimeError(f"unsupported host platform: {sys.platform}")


def tool_version(command: str, flag: str = "--version") -> str:
    try:
        return output([command, flag]).splitlines()[0]
    except (OSError, RuntimeError, IndexError):
        return "unknown"


def git_sha() -> str:
    try:
        return output(["git", "rev-parse", "--short=12", "HEAD"])
    except (OSError, RuntimeError):
        return "unknown"


def is_dirty() -> bool:
    try:
        return bool(output(["git", "status", "--porcelain"]))
    except (OSError, RuntimeError):
        return False


def run_checks(expected: str | None) -> None:
    check = [PY, str(ROOT / "tools/check_versions.py")]
    if expected:
        check += ["--expected", expected]
    run(check, cwd=ROOT)


def run_tests(*, offline: bool) -> None:
    cargo = shutil.which("cargo")
    if cargo is None:
        raise RuntimeError("cargo is required for a release build")
    command = [cargo, "test", "--locked", "--manifest-path", "rust/Cargo.toml"]
    if offline:
        command.append("--offline")
    run(command, cwd=ROOT)
    for suite in CORE_TESTS:
        run([PY, suite], cwd=ROOT / "pc")
    run([PY, str(ROOT / "tools/check_no_guest_qr.py")], cwd=ROOT)
    node = shutil.which("node")
    if node:
        run([node, "--check", "pc/web/app.js"], cwd=ROOT)
        run([node, "--check", "pc/web/sw.js"], cwd=ROOT)
    else:
        print("==> node not found; skipped JavaScript syntax check")


def build_rust(*, offline: bool) -> tuple[Path, Path]:
    # Cargo builds both binaries: the panel is shipped, the console receiver is
    # kept for smoke tests and source builds only and is never packaged.
    cargo = shutil.which("cargo")
    if cargo is None:
        raise RuntimeError("cargo is required for a release build")
    command = [cargo, "build", "--release", "--locked", "--manifest-path", "rust/Cargo.toml"]
    if offline:
        command.append("--offline")
    run(command, cwd=ROOT)
    suffix = ".exe" if sys.platform == "win32" else ""
    receiver = ROOT / "rust/target/release" / f"lemoGamePad-server{suffix}"
    panel = ROOT / "rust/target/release" / f"lemoGamePad-app{suffix}"
    for path in (receiver, panel):
        if not path.is_file():
            raise RuntimeError(f"missing build output: {path}")
    return receiver, panel


def android_mode(requested: str) -> str:
    if requested != "auto":
        return requested
    keystore = ROOT / "android/keystore/vpad.jks"
    props = ROOT / "android/keystore/keystore.properties"
    return "release" if keystore.is_file() and props.is_file() else "debug"


def build_android(requested: str, expected: str | None, release_root: Path, *, offline: bool) -> Path | None:
    mode = android_mode(requested)
    if mode == "skip":
        return None
    gradlew = ROOT / "android" / ("gradlew.bat" if sys.platform == "win32" else "gradlew")
    if not gradlew.is_file():
        raise RuntimeError(f"missing Android wrapper: {gradlew}")
    if sys.platform != "win32":
        gradlew.chmod(0o755)
    task = "assembleRelease" if mode == "release" else "assembleDebug"
    command = [str(gradlew), "--no-daemon", task]
    if offline:
        command.append("--offline")
    run(command, cwd=ROOT / "android")
    filename = "app-release.apk" if mode == "release" else "app-debug.apk"
    apk = ROOT / "android/app/build/outputs/apk" / mode / filename
    if not apk.is_file():
        raise RuntimeError(f"missing APK: {apk}")
    label = expected or version()
    name = f"lemoGamePad-{label}.apk" if mode == "release" else f"lemoGamePad-{label}-debug.apk"
    out = release_root / "android" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(apk, out)
    files = [out]
    files.append(write_manifest(out.parent, "android", files, label))
    write_checksums(out.parent, out.parent)
    print(f"  APK ready: {out}")
    return out


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_checksums(directory: Path, base: Path) -> Path:
    lines: list[str] = []
    for path in sorted(p for p in directory.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"):
        lines.append(f"{sha256(path)}  {path.relative_to(base).as_posix()}")
    checksums = directory / "SHA256SUMS.txt"
    checksums.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return checksums


def write_manifest(target_dir: Path, target: str, files: list[Path], version_label: str) -> Path:
    manifest = {
        "version": version_label,
        "target": target,
        "arch": arch(),
        "commit": git_sha(),
        "dirty": is_dirty(),
        "built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "rustc": tool_version("rustc"),
        "cargo": tool_version("cargo"),
        "java": tool_version("java"),
        "transport": "plain LAN UDP/TCP; no TLS, certs or mDNS",
        "files": [path.name for path in files],
    }
    path = target_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def copy_into(paths: list[tuple[Path, Path]]) -> list[Path]:
    copied: list[Path] = []
    for source, destination in paths:
        if not source.is_file():
            raise RuntimeError(f"missing release input: {source}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        copied.append(destination)
    return copied


def assemble_linux(target_dir: Path, panel: Path, version_label: str) -> list[Path]:
    files = copy_into([
        (panel, target_dir / panel.name),
        (ROOT / "pc/linux/install-linux.sh", target_dir / "install-linux.sh"),
        (ROOT / "pc/linux/install-uinput.sh", target_dir / "install-uinput.sh"),
        (ROOT / "pc/linux/70-lemogamepad.rules", target_dir / "70-lemogamepad.rules"),
        (ROOT / "pc/linux/lemogamepad.desktop", target_dir / "lemogamepad.desktop"),
        (ROOT / "pc/web/icon.png", target_dir / "lemogamepad.png"),
        (ROOT / "LICENSE", target_dir / "LICENSE"),
        (ROOT / "THIRD_PARTY_LICENSES.md", target_dir / "THIRD_PARTY_LICENSES.md"),
    ])
    for name in ("install-linux.sh", "install-uinput.sh", "lemoGamePad-app"):
        candidate = target_dir / name
        if candidate.is_file():
            candidate.chmod(0o755)
    files.append(write_manifest(target_dir, "linux", files, version_label))
    write_checksums(target_dir, target_dir)
    return files


def assemble_windows(target_dir: Path, panel: Path, version_label: str) -> list[Path]:
    files = copy_into([
        (panel, target_dir / panel.name),
        (ROOT / "pc/allow_firewall.ps1", target_dir / "allow_firewall.ps1"),
        (ROOT / "pc/clean_pads.ps1", target_dir / "clean_pads.ps1"),
        (ROOT / "LICENSE", target_dir / "LICENSE"),
        (ROOT / "THIRD_PARTY_LICENSES.md", target_dir / "THIRD_PARTY_LICENSES.md"),
    ])
    files.append(write_manifest(target_dir, "windows", files, version_label))
    write_checksums(target_dir, target_dir)
    return files


def make_tar(source: Path, package: Path, prefix: str) -> None:
    with tarfile.open(package, "w:gz") as archive:
        for path in sorted(source.rglob("*")):
            archive.add(path, arcname=f"{prefix}/{path.relative_to(source).as_posix()}")


def make_zip(source: Path, package: Path, prefix: str) -> None:
    with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source.rglob("*")):
            info = zipfile.ZipInfo(f"{prefix}/{path.relative_to(source).as_posix()}")
            info.date_time = datetime.now(timezone.utc).timetuple()[:6]
            info.external_attr = (0o755 if path.suffix in {".sh", ".exe"} else 0o644) << 16
            with path.open("rb") as handle:
                archive.writestr(info, handle.read())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="host", choices=["host", "linux", "windows", "android", "all"])
    parser.add_argument("--android", default="auto", choices=["auto", "debug", "release", "skip"])
    parser.add_argument("--expected", help="semver label expected from the version guard")
    parser.add_argument("--out", default="dist", help="output directory (default: dist)")
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--skip-smoke", action="store_true")
    parser.add_argument("--offline", action="store_true", help="use cached Cargo/Gradle artifacts only")
    parser.add_argument("--check-only", action="store_true", help="version guard and tests only")
    args = parser.parse_args()

    try:
        label = version()
        if args.expected and args.expected.lstrip("v") != label:
            raise RuntimeError(f"expected version {args.expected}, Cargo says {label}")
        run_checks(args.expected or label)
        if not args.skip_tests:
            run_tests(offline=args.offline)
        if args.check_only:
            print("check-only build passed")
            return 0

        target = host_target() if args.target == "host" else args.target
        selected = {target}
        if args.target == "all":
            selected = {host_target(), "android"}
        release_dir = ROOT / args.out / label
        if release_dir.is_dir():
            shutil.rmtree(release_dir)
        release_dir.mkdir(parents=True, exist_ok=True)

        receiver = panel = None
        if "linux" in selected or "windows" in selected:
            receiver, panel = build_rust(offline=args.offline)

        android_request = args.android
        if "android" in selected and android_request == "skip":
            android_request = "auto"
        if "android" in selected or android_mode(android_request) != "skip":
            build_android(android_request, label, release_dir, offline=args.offline)

        if "linux" in selected:
            assert receiver and panel
            target_dir = release_dir / "linux"
            target_dir.mkdir(parents=True, exist_ok=True)
            assemble_linux(target_dir, panel, label)
            package = release_dir / f"lemoGamePad-{label}-linux-{arch()}.tar.gz"
            make_tar(target_dir, package, f"lemoGamePad-{label}-linux-{arch()}")
            print(f"  package ready: {package}")
        if "windows" in selected:
            if sys.platform != "win32":
                raise RuntimeError("Windows packages must be built on Windows (ViGEm C++ backend)")
            assert receiver and panel
            target_dir = release_dir / "windows"
            target_dir.mkdir(parents=True, exist_ok=True)
            assemble_windows(target_dir, panel, label)
            package = release_dir / f"lemoGamePad-{label}-windows-{arch()}.zip"
            make_zip(target_dir, package, f"lemoGamePad-{label}-windows-{arch()}")
            print(f"  package ready: {package}")

        if receiver and not args.skip_smoke and target != "android":
            run([
                PY, str(ROOT / "tools/smoke_test.py"),
                "--binary", str(receiver),
                "--expected-version", label,
            ], cwd=ROOT)

        write_checksums(release_dir, release_dir)
        print(f"release tree ready: {release_dir}")
    except (RuntimeError, subprocess.CalledProcessError, OSError) as error:
        print(f"build FAILED: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
