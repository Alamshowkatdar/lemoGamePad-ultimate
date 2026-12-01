---
name: tdd-workflow
description: Tests-first workflow for lemoGamePad using the existing Rust, Python and Android test styles. Use when adding a feature, fixing a bug, or changing protocol, slot, QR, updater or browser behaviour.
metadata:
  origin: ECC
---

# Tests-first workflow

This repository already has tests. Do not add a test framework or a coverage
tool that is not present. Extend the existing style.

## Cycle

1. **Reproduce or specify.** Write the smallest failing test that describes the
   behaviour. Run it and confirm the failure is the expected one.
2. **Implement.** Make the minimal change that passes. Do not refactor
   unrelated code.
3. **Re-run.** Run the focused test, then the surrounding suite.
4. **Refactor only if needed.** Keep tests green.
5. **Verify.** Run the relevant gates from the `verification-loop` skill.

## Where tests live

### Rust

Unit tests are `#[cfg(test)]` modules next to the code. Protocol golden vectors
and layout parsing tests already pin the wire format. Run:

```bash
cargo test --locked --manifest-path rust/Cargo.toml
cargo test --locked --manifest-path rust/Cargo.toml <name>
```

If a change touches the 29-byte INPUT packet, update the golden vector only
when the change is deliberately approved; otherwise treat a failure as a
regression. Do not change packet size or field order.

### Python reference

`pc/test_*.py` are standalone scripts, not pytest suites. They use plain
`assert`, temporary files, real loopback sockets and helper functions. Run the
relevant script directly:

```bash
cd pc && python3 test_protocol.py
cd pc && python3 test_web.py
cd pc && python3 test_multi.py
```

Add a case to the closest existing script instead of creating a new framework.
Keep tests offline and do not require a phone, a desktop session or root unless
the existing test already does.

### Android

There is no JVM unit-test suite. UI/behaviour checks that can run without a
device live in `pc/test_android_edit_ui.py`; device checks use `adb`. For a
Kotlin change, prefer a pure function that can be covered by a small JVM test
only if the module already supports it. Otherwise verify with:

```bash
cd android
env -u ANDROID_SDK_ROOT ANDROID_HOME="$HOME/Android/Sdk" \
  ./gradlew --offline --no-daemon lintDebug assembleDebug
```

State clearly when a device-dependent check was not run.

### Browser pad

There is no JavaScript test runner. `pc/test_web.py` starts the real server and
drives the WebSocket. Extend it for protocol or routing changes. For pure UI
logic, keep the change small and verify with `node --check` plus a manual
browser check; do not add npm, Playwright or a bundler.

## Rules

- A bug fix needs a regression test unless the behaviour is genuinely
  device-only; say why in the summary.
- Do not weaken an existing assertion to make a change pass.
- Do not add a dependency for mocking, coverage or property testing.
- Keep tests deterministic: no real network beyond loopback, no sleeps longer
  than the existing tests use, no downloaded fixtures.
- Report the failing test first, then the fix, then the passing command.
