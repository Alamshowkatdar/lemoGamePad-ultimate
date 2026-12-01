---
description: Review Rust changes for safety, ownership, protocol and concurrency
agent: rust-reviewer
subagent: true
---

Review the Rust changes: $ARGUMENTS

Run with the repository manifest:

```bash
cargo fmt --all --manifest-path rust/Cargo.toml --check
cargo check --locked --manifest-path rust/Cargo.toml
cargo test --locked --manifest-path rust/Cargo.toml
git diff -- '*.rs'
```

Check protocol shape (29-byte INPUT packet), plain `9878` HTTP/WS, pairing token
handling, ownership/clones, `Result`/error context, concurrency bounds,
`unsafe` justification and platform `cfg` code.

Report by severity with `file:line` and a minimal fix. End with `approve`,
`approve with fixes`, or `request changes`.
