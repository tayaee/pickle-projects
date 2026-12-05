#!/bin/sh
# release-patch.sh — cut a patch release end to end (Linux side).
# Windows exe itself is built separately with 3-build.bat.
# Usage: ./release-patch.sh "<commit-message>"
set -eu
cd "$(dirname "$0")"
(set -x; ./4-add.sh)
if [ $# -ge 1 ]; then (set -x; ./5-commit.sh "$1"); else (set -x; ./5-commit.sh); fi
(set -x; ./6-bump-version.sh --patch)
(set -x; ./7-tag.sh)
(set -x; ./8-push.sh)
