---
description: Fix a failing build, lint or test with the smallest change
agent: general
subagent: true
---

Fix the failure for: $ARGUMENTS

1. Reproduce it with the narrowest command for the stack:
   - Rust: `cargo check --locked --manifest-path rust/Cargo.toml`
   - Android: `cd android && env -u ANDROID_SDK_ROOT ANDROID_HOME="$HOME/Android/Sdk" ./gradlew --offline --no-daemon lintDebug assembleDebug`
   - Python: the failing `pc/test_*.py` script.
   - Browser: `node --check pc/web/app.js`.
2. Read the first real error. Ignore downstream noise.
3. Apply the smallest fix in the affected file.
4. Re-run until clean, then run the surrounding tests.

Do not change the 29-byte INPUT packet or a golden vector to silence a test.
Do not add TLS, `9879`, mDNS, UDP `5353` or `.local`. Do not add, upgrade or
install a dependency, SDK or toolchain. Do not refactor or reformat unrelated
code. Report the errors fixed, files changed and final command results.
