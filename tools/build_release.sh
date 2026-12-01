#!/bin/sh
# Thin wrapper so local shell users and CI share tools/build_release.py.
set -eu
exec python3 "$(dirname "$0")/build_release.py" "$@"
