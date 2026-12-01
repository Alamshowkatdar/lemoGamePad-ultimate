---
description: Fix Rust build, test, format or borrow-checker failures with minimal changes
agent: rust-build-resolver
subagent: true
---

Fix the Rust build for: $ARGUMENTS

```bash
cargo check --locked --manifest-path rust/Cargo.toml 2>&1
cargo test --locked --manifest-path rust/Cargo.toml 2>&1
cargo fmt --all --manifest-path rust/Cargo.toml --check
```

Read the first real error, inspect the affected file, apply the smallest fix,
then re-run. Do not change the 29-byte INPUT packet, transport, dependencies or
unrelated code. Do not install anything.

Report the errors fixed, files changed and the final command results.
