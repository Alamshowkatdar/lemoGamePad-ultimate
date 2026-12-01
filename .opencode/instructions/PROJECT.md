# lemoGamePad project instructions

This file is loaded by OpenCode for this repository. It complements the
repository docs; it does not replace them. Read the relevant docs before
changing behaviour.

## Repository map

- `rust/` — shipped native `lemoGamePad-app` GUI and `lemoGamePad-server`
  receiver. This is the production path.
- `android/` — shipped Android phone client.
- `pc/web/` — browser pad served by the receiver.
- `pc/` — Python reference server/GUI and Python tests. The shipped desktop
  pieces are the Rust binaries; `pc/desktop_gui.py` and `pc/vpad_server.py` are
  reference implementations.
- `tools/` — version guards, release build entrypoint, smoke tests and checks.
- `docs/` — user and maintainer documentation.

## Non-negotiable invariants

1. **Packet layout.** The INPUT packet is exactly 29 bytes starting with
   `LMGB`. Never change its size, field order or field types. Do not reintroduce
   `lmgb.contextEnabled`, `lmgb.context` or `auto|walk|aim|drive|menu` modes.
2. **Plain LAN transport.** The browser pad is one plain HTTP/WebSocket listener
   on TCP `9878`. `ws://` is intentional. Do not add TLS, certificates, a CA
   trust flow, a secondary `9879` listener, or certificate warnings.
3. **No discovery side channel.** Do not add mDNS, UDP `5353`, or `.local`
   links. Every browser link uses the LAN IP.
4. **Guest removal.** Do not reintroduce guest QR codes or automatic guest
   joining. Manual slot selection, `AUTO`, `P1`–`P8` and `LOCK PARTY` stay.
5. **No automatic installs or downloads.** Never install dependencies,
   toolchains, Gradle packages or apps without explicit confirmation and OS
   approval. `--no-install-deps` only suppresses reminders; it is not a licence
   to install anything.
6. **Secrets and QR payloads.** Never print a Wi-Fi password, PSK, pairing
   token or QR payload to the console, logs, status output or clipboard. Wi-Fi
   QR is opt-in, warns that the password is plaintext, and uses a two-scan flow
   (Wi-Fi first, then pad). Saved QR PNGs are `0600`.
7. **Browser key.** The default stable key is `~/lemoGamePad-web.key`. Explicit
   `--web-key` and `--web-key-file` still win. A request without `?k=` gets
   HTTP `401`.
8. **Updaters.** The desktop updater checks GitHub in the background and offers
   a dismissible **View release**; it never auto-downloads. The Android updater
   checks on every app start and offers non-blocking **Download** / **Later**;
   it never auto-installs. Release notes come from the GitHub release body.
9. **Release rules.** Validate on tag push; publish only on
   `release: published`. Never reuse or move a published semver tag. Use
   `tools/check_release_tag.py` before tagging. Published tags through `2.2.12`
   are immutable.

## Workflow

1. **Plan.** Read the relevant code and docs; state the files, risks and
   verification steps. Ask before making a large or behavioural change.
2. **Test first where practical.** Add or update a Rust unit test, Python test,
   or Android test before the implementation. If a test framework or coverage
   tool is not already present, do not add it just for the task.
3. **Implement narrowly.** Match the surrounding structure, naming and style.
   Keep unrelated refactors out of the change.
4. **Review.** Inspect the diff for packet, transport, QR, updater and release
   regressions. Use the specialist review commands when relevant.
5. **Verify.** Run the checks below. Report the exact commands and results.
6. **Document.** Update `CHANGELOG.md`, `README.md`, `docs/` and version labels
   when behaviour or release metadata changes. Keep historical notes intact.

## Verification commands

Run from the repository root. Use `--offline` when the task must not fetch.

```bash
python3 tools/check_versions.py --expected <version>
python3 tools/check_no_guest_qr.py
cargo fmt --all --manifest-path rust/Cargo.toml --check
cargo check --locked --manifest-path rust/Cargo.toml
cargo test --locked --manifest-path rust/Cargo.toml
python3 -m compileall -q pc
node --check pc/web/app.js
node --check pc/web/sw.js
git diff --check
```

Full local gate:

```bash
env ANDROID_HOME="$HOME/Android/Sdk" ./tools/preflight.sh
```

Offline build and smoke test:

```bash
env -u ANDROID_SDK_ROOT ANDROID_HOME="$HOME/Android/Sdk" \
  python3 tools/build_release.py --target linux --android debug \
  --offline --out /tmp/opencode/lmgb-<version> --expected <version>
```

## Style

- Rust: `rustfmt`, ownership-first, `Result` with context, no production
  `unwrap()`. Keep `unsafe` justified with `// SAFETY:`.
- Kotlin: idiomatic Compose/coroutines, no new dependencies without approval,
  no exported component or cleartext change without a security review.
- Python: standard library first, type hints on public functions, no new
  runtime dependency unless the user approves one.
- Browser JS: no framework, no build step, no new CDN dependency. Keep the pad
  usable over plain HTTP.
- Docs: short, factual, and matched to the shipped code. Do not document
  features that exist only in the Python reference.

## Review output

Report findings by severity (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) with
`file:line`, the concrete risk, and a minimal fix. Do not rewrite unrelated
code during a review.
