---
description: Update README, docs, CHANGELOG and version labels to match the code
agent: doc-updater
subagent: true
---

Update the documentation for: $ARGUMENTS

1. Read the diff and list the user-visible changes.
2. Check the current version with `python3 tools/check_versions.py`.
3. Update the smallest set of files: `README.md`, `CHANGELOG.md`, `docs/`,
   website content, and version labels.
4. Keep the existing voice: short, factual, no marketing claims.
5. Do not document behaviour that exists only in the Python reference.
6. Do not rewrite historical release notes or move published tags.
7. Re-run `python3 tools/check_versions.py --expected <version>` and
   `python3 tools/check_no_guest_qr.py`.

Never print or document a real Wi-Fi password, PSK, pairing token or QR
payload. Keep the plain HTTP/WS, no TLS, no mDNS, no `.local` and no
auto-install statements intact. Report files changed and the guard results.
