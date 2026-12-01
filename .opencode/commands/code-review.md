---
description: Review the current diff for correctness, regressions and missing tests
agent: code-reviewer
subagent: true
---

Review the current changes: $ARGUMENTS

Start with:

```bash
git status
git diff
git diff --cached
git diff --check
```

If the working tree is clean, review the latest commit with `git show`.

Check for:

- Correctness and unintended behaviour changes.
- The 29-byte INPUT packet and golden vectors staying intact.
- Plain HTTP/WS on `9878`; no TLS, `9879`, mDNS, UDP `5353` or `.local`.
- Pairing token and Wi-Fi password never logged, echoed or copied.
- Manual slot selection, `AUTO`, `P1`–`P8` and `LOCK PARTY` preserved.
- Android/Rust version labels agreeing; no new permission without a reason.
- Updaters still requiring a user action and never auto-installing.
- Missing tests, docs or `CHANGELOG.md` updates.

Report by severity with `file:line`, the risk and a minimal fix. End with
`approve`, `approve with fixes`, or `request changes`.
