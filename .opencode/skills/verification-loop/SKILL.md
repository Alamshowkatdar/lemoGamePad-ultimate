---
name: verification-loop
description: Run the lemoGamePad verification gates in order, interpret failures and report evidence. Use after changing Rust, Python, Android, browser pad code, docs, versions or release tooling.
metadata:
  origin: ECC
---

# Verification loop

Run the cheapest checks first, stop at the first real failure, and report the
exact command and result. Do not claim a check passed unless it ran.

## 1. Static guards

```bash
python3 tools/check_versions.py --expected <version>
python3 tools/check_no_guest_qr.py
git diff --check
```

`check_versions.py` must agree with the version in `rust/Cargo.toml`. Use the
current version when no explicit bump is requested.

## 2. Rust

```bash
cargo fmt --all --manifest-path rust/Cargo.toml --check
cargo check --locked --manifest-path rust/Cargo.toml
cargo test --locked --manifest-path rust/Cargo.toml
```

If the change touches the release binaries or network path, also run the smoke
test against a release build:

```bash
cargo build --release --locked --manifest-path rust/Cargo.toml
python3 tools/smoke_test.py --binary rust/target/release/lemoGamePad-server
```

## 3. Python reference and tests

```bash
python3 -m compileall -q pc
cd pc && python3 test_protocol.py
cd pc && python3 test_web.py
cd pc && python3 test_desktop_gui.py
```

Only run the test scripts relevant to the change; run the full set for a
release. `tools/build_release.py --check-only` runs the core Python tests in one
step.

## 4. Browser JavaScript

```bash
node --check pc/web/app.js
node --check pc/web/sw.js
```

The pad has no build step. Do not add one just to verify a change.

## 5. Android

Use the installed SDK and never install a missing SDK package silently:

```bash
env -u ANDROID_SDK_ROOT ANDROID_HOME="$HOME/Android/Sdk" \
  ./tools/preflight.sh
```

The shorter Android-only check is:

```bash
cd android
env -u ANDROID_SDK_ROOT ANDROID_HOME="$HOME/Android/Sdk" \
  ./gradlew --offline --no-daemon lintDebug assembleDebug
```

If the SDK or device is unavailable, report that the Android check was skipped
and why. Do not claim a successful APK build without the artifact.

## 6. Full release gate

```bash
env ANDROID_HOME="$HOME/Android/Sdk" ./tools/preflight.sh

env -u ANDROID_SDK_ROOT ANDROID_HOME="$HOME/Android/Sdk" \
  python3 tools/build_release.py --target linux --android debug \
  --offline --out /tmp/opencode/lmgb-<version> --expected <version>
```

Then inspect the output tree, `manifest.json`, per-platform checksums and the
aggregate `SHA256SUMS.txt`. A build is not verified until the artifact and its
checksum are present.

## Reporting

Return a compact table:

| Gate | Command | Result |
| --- | --- | --- |
| Version guard | `python3 tools/check_versions.py ...` | PASS/FAIL/skipped |
| Guest guard | `python3 tools/check_no_guest_qr.py` | PASS/FAIL |
| Rust format | `cargo fmt ...` | PASS/FAIL |
| Rust tests | `cargo test ...` | PASS/FAIL |
| Python | `python3 ...` | PASS/FAIL |
| JavaScript | `node --check ...` | PASS/FAIL |
| Android | `./gradlew ...` | PASS/FAIL/skipped |
| Diff hygiene | `git diff --check` | PASS/FAIL |

For a failure, include the first actionable error and the file/line it names.
Do not install a tool, package or SDK to make a gate pass without explicit
approval.
