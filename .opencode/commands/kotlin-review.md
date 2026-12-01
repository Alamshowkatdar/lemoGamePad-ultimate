---
description: Review Android Kotlin/Compose changes for lifecycle, coroutine and security risks
agent: kotlin-reviewer
subagent: true
---

Review the Android changes: $ARGUMENTS

Start with `git diff -- 'android/**/*.kt' 'android/**/*.kts'` and read the
surrounding screens. Check lifecycle/coroutine safety, Compose recomposition,
exported components and intents, cleartext/`9878` behaviour, permissions,
token logging and version labels.

Report by severity with `file:line` and a minimal fix. End with `approve`,
`approve with fixes`, or `request changes`.
