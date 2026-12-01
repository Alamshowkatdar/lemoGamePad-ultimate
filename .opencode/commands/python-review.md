---
description: Review the Python reference server/GUI and Python tests
agent: python-reviewer
subagent: true
---

Review the Python changes: $ARGUMENTS

Start with `git diff -- 'pc/*.py'`. Check protocol parsing (29-byte packet),
plain `9878` HTTP/WS, pairing token handling, subprocess argument safety, file
and QR permissions, exception handling, type hints and test coverage in the
closest `pc/test_*.py` script.

Do not add a dependency or test framework. Report by severity with
`file:line` and a minimal fix. End with `approve`, `approve with fixes`, or
`request changes`.
