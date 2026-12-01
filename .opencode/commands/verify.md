---
description: Run the lemoGamePad verification gates and report exact results
agent: general
subagent: true
---

Run verification for: $ARGUMENTS

Use the `verification-loop` skill. Run the cheapest gates first and stop at the
first real failure:

```bash
python3 tools/check_versions.py --expected <current version>
python3 tools/check_no_guest_qr.py
cargo fmt --all --manifest-path rust/Cargo.toml --check
cargo check --locked --manifest-path rust/Cargo.toml
cargo test --locked --manifest-path rust/Cargo.toml
python3 -m compileall -q pc
node --check pc/web/app.js
node --check pc/web/sw.js
git diff --check
```

Run the Android gate only when the change touches Android or the user asks for
the full gate:

```bash
env ANDROID_HOME="$HOME/Android/Sdk" ./tools/preflight.sh
```

Do not install a toolchain, SDK package or dependency to make a gate pass.
Report PASS/FAIL/skipped per gate with the exact command and the first
actionable error.
