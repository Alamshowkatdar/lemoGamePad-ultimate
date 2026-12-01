---
description: Implement a change tests-first using the existing Rust, Python or Android test style
agent: tdd-guide
subagent: true
---

Implement tests-first: $ARGUMENTS

1. Restate the expected behaviour in one sentence.
2. Add the smallest failing test in the existing style:
   - Rust: `#[cfg(test)]` next to the code or the protocol golden vectors.
   - Python: the closest `pc/test_*.py` standalone script.
   - Android: `pc/test_android_edit_ui.py` or a Gradle/lint check.
   - Browser: `pc/test_web.py` for protocol/routing.
3. Show the failure.
4. Implement the minimal code.
5. Show the test passing.
6. Run the relevant gates from `verification-loop`.

Do not add a test framework, mocking library or coverage tool. Do not weaken a
golden vector or change the 29-byte packet.
