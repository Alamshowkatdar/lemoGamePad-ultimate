---
description: Run a lemoGamePad security review of the current change
agent: security-reviewer
subagent: true
---

Run a security review of: $ARGUMENTS

Use the `security-review` skill. Focus on the LAN threat model:

1. `?k=` pairing: constant-time comparison where practical, no logging or
   clipboard copy, `401` without it, same check on the WebSocket upgrade.
2. Static file serving: path traversal, exposed keys/logs, request bounds.
3. Browser pad: no `innerHTML` with user data, no remote script/CDN, no service
   worker that needs HTTPS.
4. QR: opt-in Wi-Fi QR, plaintext warning, two-scan flow, `0600` PNGs.
5. Android: exported components, intents/deep links, WebView, cleartext,
   permissions, token logging.
6. Updaters: GitHub-only check, no auto-download/install, asset/checksum
   validation.
7. Release: signing secrets, CI permissions, publish only on
   `release: published`, immutable tags.
8. Rust/Python: no shell interpolation, no unjustified `unsafe`, no new
   dependency or downloaded binary.

Do not edit files. Report severity, `file:line`, attack path, impact and a
minimal fix.
