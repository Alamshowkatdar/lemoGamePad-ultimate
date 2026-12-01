#!/usr/bin/env python3
"""Fail when a release tag reuses or goes backwards over a semver label.

    python3 tools/check_release_tag.py --tag 2.2.12

Tags such as `2.2.12` and `v2.2.12` are aliases of the same label. Two aliases
that point at the same commit are allowed; the same label on a different commit
is not. A tag older than an existing tag is also rejected so a broken release
cannot quietly move a published version backwards.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys

TAG_RE = re.compile(r"^v?(\d+(?:\.\d+){1,2})$")


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], check=False, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout.strip()


def label(tag: str) -> str:
    match = TAG_RE.match(tag)
    if match is None:
        raise ValueError(f"tag {tag!r} is not a semver label")
    parts = [int(part) for part in match.group(1).split(".")]
    while len(parts) < 3:
        parts.append(0)
    if parts[2] == 0:
        return f"{parts[0]}.{parts[1]}"
    return ".".join(str(part) for part in parts)


def order(version: str) -> tuple[int, int, int]:
    parts = [int(part) for part in version.split(".")]
    while len(parts) < 3:
        parts.append(0)
    return parts[0], parts[1], parts[2]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True, help="tag to validate")
    args = parser.parse_args()

    errors: list[str] = []
    try:
        current_version = label(args.tag)
        current_commit = git("rev-list", "-n", "1", args.tag)
        tags = [tag for tag in git("tag", "--list").splitlines() if tag]
    except (RuntimeError, ValueError) as error:
        print(f"Release tag check FAILED: {error}", file=sys.stderr)
        return 1

    for tag in tags:
        try:
            version = label(tag)
            commit = git("rev-list", "-n", "1", tag)
        except (RuntimeError, ValueError):
            continue
        if version == current_version and commit != current_commit:
            errors.append(
                f"{tag} already uses version {version} on a different commit"
            )
        elif order(version) > order(current_version):
            errors.append(f"{tag} is newer than {args.tag} ({version})")

    if errors:
        print(f"Release tag check FAILED for {args.tag}:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"Release tag check passed: {args.tag} = {current_version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
