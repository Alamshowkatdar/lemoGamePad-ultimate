---
name: security-review
description: Security review for the lemoGamePad LAN receiver, browser pad, Android client and release tooling. Use when changing pairing, WebSocket/HTTP handling, QR output, updater code, file serving, Android components or release packaging.
metadata:
  origin: ECC
---

# Security review for lemoGamePad

Review the change against this project's actual threat model: a phone, a PC and
a browser on the same LAN, with a pairing token in the pad URL and no TLS.

## When to activate

- Pairing, `?k=` tokens, WebSocket authentication or session routing changes.
- QR generation, Wi-Fi setup output, screenshots or clipboard handling.
- Static file serving, uploads, path handling or browser JavaScript.
- Android components, intents, exported activities/services, WebView or
  network security configuration.
- Updater checks, GitHub release parsing, download verification or installer
  scripts.
- Release packaging, signing, tags or CI permissions.

## Checklist

### Pairing and transport

- A pad request without `?k=` still gets HTTP `401`.
- The token is compared in constant time where practical, and is never logged,
  echoed in status output, put in a URL fragment, or copied to the clipboard
  automatically.
- WebSocket upgrades require the same token as the HTTP page. Do not trust an
  `Origin` header as authentication.
- The listener stays plain HTTP/WS on `9878`. Reject any change that adds TLS,
  certificates, a CA trust flow, a secondary `9879` listener or `.local` links.
- Do not add mDNS or UDP `5353`.
- Bound request bodies, header sizes, WebSocket frame sizes and queue lengths.
  A LAN attacker must not be able to exhaust memory or block the input loop.

### QR and Wi-Fi output

- Wi-Fi QR is opt-in and shows the plaintext-password warning before display.
- The two-scan flow is preserved: Wi-Fi first, then the pad.
- Never print the Wi-Fi password, PSK, pairing token or QR payload to the
  console, logs, status output or clipboard.
- Saved QR PNGs are created with mode `0600`; temporary files are cleaned up.
- Do not add a second QR that bypasses manual slot selection or `LOCK PARTY`.

### File serving and browser pad

- Reject path traversal (`..`, encoded separators, absolute paths) in static
  file serving.
- Serve only the intended web root; do not expose keys, logs, recordings or
  repository files.
- Keep user-controlled strings out of `innerHTML`; use `textContent` or an
  explicit escaping helper.
- Do not add a CDN, remote script, analytics call or service worker that needs
  HTTPS. The pad must work offline over plain HTTP.
- Treat decoded pad input as untrusted: clamp axes/triggers and ignore unknown
  message types.

### Android

- Review exported activities, services and receivers. Any exported component
  needs a clear reason and a permission or signature check.
- Deep links and intents must not accept an arbitrary URL that can leak the
  pairing token.
- Do not log tokens, passwords, QR payloads or full pad URLs.
- `usesCleartextTraffic` is intentional for the LAN receiver; do not replace it
  with a TLS requirement.
- Do not add storage, camera, location or network permissions without a
  concrete feature need and user approval.

### Updaters and release tooling

- The desktop updater only checks GitHub in the background and shows a
  dismissible **View release**. It never downloads or installs automatically.
- The Android updater checks on every start and offers **Download** / **Later**.
  It never installs automatically.
- Release notes come from the GitHub release body, not from a separate
  unauthenticated endpoint.
- Verify asset names and checksums before offering a download. Do not follow
  redirects to arbitrary hosts.
- Release publishing happens only on `release: published`; a tag push validates
  but does not publish. Never reuse or move a published tag.

### Rust and Python

- No production `unwrap()`/`expect()` on network, file or user-controlled data.
- `unsafe` blocks need a `// SAFETY:` comment and a narrow invariant.
- `std::process::Command` and Python `subprocess` must use argument lists, not
  shell interpolation of user input.
- Do not add a dependency, download a binary or run an installer as part of a
  review. Report it instead.

## Commands

```bash
git diff --stat
git diff
git diff --cached
grep -RInE 'println!|eprintln!|console\.(log|debug)|Log\.[dviwe]\(' rust/src pc/web android/app/src/main | head
grep -RInE 'password|psk|token|\\?k=' rust/src pc/web android/app/src/main | head
grep -RInE 'mDNS|5353|\.local|9879|TLS|certificate' rust/src pc/web android/app/src/main docs README.md | head
python3 tools/check_no_guest_qr.py
```

## Reporting

Report by severity with `file:line`, the attack path, and a minimal fix:

- **CRITICAL** — token/secret disclosure, authentication bypass, remote code
  execution, packet-layout break, release signing or publishing bypass.
- **HIGH** — path traversal, XSS with token access, unsafe `unsafe`/shell use,
  missing bounds on network input, updater auto-install.
- **MEDIUM** — information leak in logs, missing rate/size limit, exported
  Android component without justification, weak validation.
- **LOW** — hardening and clarity issues.

Do not edit files during a security review. Hand fixes back to the main agent.
