---
name: release-checklist
description: Prepare and verify a lemoGamePad release without reusing tags or publishing from a tag push. Use when bumping the version, building release artifacts, tagging, or checking GitHub release assets.
metadata:
  origin: project
---

# Release checklist

Use this only when the user has approved a release. Never tag, push a tag, or
publish a release as a side effect of an unrelated change.

## 1. Confirm the version

- Pick a fresh semver tag. Do not reuse or move a published tag.
- Update every label:
  - `rust/Cargo.toml` and `rust/Cargo.lock`
  - `rust/src/gui/main.rs` (`APP_VERSION`)
  - `android/app/build.gradle.kts` (`versionCode`, `versionName`)
  - `pc/desktop_gui.py`, `pc/web/app.js`, `pc/web/sw.js`, `pc/web/index.html`
  - `README.md`, `CHANGELOG.md`, `docs/`, `tools/check_versions.py`
- Add the `CHANGELOG.md` section first. Use it as the GitHub release body.

## 2. Run the guards

```bash
python3 tools/check_versions.py --expected <version>
python3 tools/check_no_guest_qr.py
python3 tools/check_release_tag.py --tag <version>
git diff --check
```

`check_release_tag.py` must reject reused, backwards or aliased tags. If it
fails, choose a new version; do not force the tag.

## 3. Run the local gate

```bash
env ANDROID_HOME="$HOME/Android/Sdk" ./tools/preflight.sh
```

This covers Rust tests, Python suites, Android lint/debug, format and the
guards. Report any skipped device-dependent check.

## 4. Build and inspect

```bash
env -u ANDROID_SDK_ROOT ANDROID_HOME="$HOME/Android/Sdk" \
  python3 tools/build_release.py --target linux --android debug \
  --offline --out /tmp/opencode/lmgb-<version> --expected <version>
```

Check:

- `dist/<version>/<target>/manifest.json` has the expected version and commit.
- Binaries, scripts, licenses and the tar/zip package are present.
- Per-platform `SHA256SUMS.txt` verifies.
- The debug APK is only for local testing; release signing is CI-only.

Do not commit `dist/`, `target/`, Gradle outputs or generated QR PNGs.

## 5. Tag and push

Only after the user approves:

```bash
git tag -a <version> -m "lemoGamePad ultimate <version>"
python3 tools/check_release_tag.py --tag <version>
git push origin main
git push origin <version>
```

A tag push validates the source but does not publish artifacts.

## 6. Publish

Create the GitHub release from the approved `CHANGELOG.md` section:

```bash
gh release create <version> --verify-tag \
  --title "lemoGamePad ultimate <version>" \
  --notes-file /tmp/opencode/release-notes-<version>.md --latest
```

Publishing triggers the release workflow, which builds and attaches Android,
Linux and Windows assets plus manifests, per-platform checksums and the
aggregate `SHA256SUMS.txt`.

## 7. Verify the published release

```bash
gh release view <version> --json tagName,name,assets
```

Confirm:

- Android signed APK, Linux tar, Windows zip, both binaries per platform,
  install scripts, manifests and checksums are attached.
- The aggregate `SHA256SUMS.txt` is present and its listed files verify.
- The latest release points at the intended tag.
- No published tag was moved or reused.

If a platform job fails, fix the workflow on `main` and use a fresh version for
the corrected release. Do not retag the published release.
