---
description: Check release readiness without tagging or publishing
agent: general
subagent: true
---

Check release readiness for: $ARGUMENTS

Use the `release-checklist` skill. This command only inspects and reports; it
must not create a tag, push, or publish a release.

1. Confirm the candidate version is a fresh semver tag that has never been
   published. Never reuse or move `2.2.11` or `2.2.12`.
2. Run the version guards:

```bash
python3 tools/check_versions.py --expected <version>
python3 tools/check_no_guest_qr.py
python3 tools/check_release_tag.py --tag <version>
git diff --check
```

3. Verify the version labels agree across `rust/Cargo.toml`, `rust/Cargo.lock`,
   `rust/src/gui/main.rs`, `android/app/build.gradle.kts`, `pc/desktop_gui.py`,
   `pc/web/app.js`, `pc/web/sw.js`, `pc/web/index.html`, `README.md`,
   `CHANGELOG.md`, `docs/` and `tools/check_versions.py`.
4. Confirm `CHANGELOG.md` has the release section that will become the GitHub
   release body.
5. Report the local gate status and any missing artifact.

Do not run the release build, tag or publish without explicit approval. Report
what passed, what was skipped, and what still needs a human decision.
