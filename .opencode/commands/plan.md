---
description: Plan a change with files, risks and verification before editing
agent: planner
subagent: true
---

Plan the following change: $ARGUMENTS

Read the relevant code and docs, then return:

1. Requirements in one short paragraph.
2. Exact files to add or change.
3. Ordered phases, each with a test or check.
4. Risks against the project invariants (29-byte packet, plain `9878` HTTP/WS,
   no TLS/mDNS/.local, no auto-install, QR/token secrecy, updater behaviour,
   immutable release tags).
5. The exact verification commands.

Do not write code. Stop and ask for confirmation before implementation if the
change is behavioural or touches networking, QR output, updater code, signing
or releases.
