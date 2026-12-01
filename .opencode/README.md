# ECC-lite for lemoGamePad

This directory contains a small, project-local slice of
[Everything Claude Code (ECC)](https://github.com/affaan-m/ECC) adapted for
OpenCode V2. It is intentionally smaller than a full ECC installation.

## Provenance

- Source: `affaan-m/ECC`
- Commit: `4adeee6732a12d1540f49a4d50a38ce8c97f9a53`
- Version: `2.2.3`
- License: MIT (see `LICENSE-ECC`)

Copied from ECC without behavioural changes:

- `skills/rust-patterns`, `skills/rust-testing`
- `skills/python-patterns`, `skills/python-testing`
- `skills/android-clean-architecture`, `skills/kotlin-testing`
- `skills/conventional-commit-review`
- `references/rules/{common,rust,kotlin,python}`

Adapted for this repository:

- `instructions/PROJECT.md`
- `agents/*.md` (frontmatter and project commands rewritten for OpenCode V2)
- `commands/*.md` (project commands, paths and checks)
- `skills/security-review`, `skills/verification-loop`,
  `skills/tdd-workflow`, `skills/release-checklist`

## What is intentionally not included

- ECC's full 343-line `INSTRUCTIONS.md` (JS/TS-heavy and too broad here).
- The ECC OpenCode plugin and hooks runtime. Hooks execute code and can format
  or modify files; this project does not enable them by default.
- The `ecc-universal` npm package and any auto-install path.
- AgentShield. It is a separate pinned tool and needs an explicit decision
  before use.
- Agents, commands and rules for Go, C++, PHP, Ruby, databases, frontend
  frameworks and other stacks this repository does not ship.

## How to use

- Agents are discovered from `.opencode/agents/`.
- Commands are discovered from `.opencode/commands/` and run as `/plan`,
  `/code-review`, `/security`, `/rust-review`, `/rust-build`, `/kotlin-review`,
  `/kotlin-build`, `/python-review`, `/tdd`, `/verify`, `/build-fix`,
  `/update-docs` and `/release-check`.
- Skills are discovered from `.opencode/skills/`. The agent loads one when the
  task matches its description.
- `.opencode/instructions/PROJECT.md` is loaded for this project through
  `opencode.json`.

These files do not change the application build or runtime. They only guide
agents working in this repository.

## Updating

1. Review the new ECC release and pick the same narrow set of files.
2. Copy only the language-generic skills and rules listed above.
3. Re-apply the project-specific changes in `instructions/`, `agents/`,
   `commands/` and the adapted skills.
4. Update the provenance commit and version in this file.
5. Run `python3 tools/check_versions.py` and `python3 tools/check_no_guest_qr.py`
   to confirm the repository guards still pass.

Do not run ECC's installer or `npx` scripts against this repository without an
explicit review and approval.
