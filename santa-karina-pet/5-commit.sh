#!/bin/sh
# 5-commit.sh — commit staged changes.
# Usage: ./5-commit.sh "<message>"
set -eu
# uv.lock is refreshed by uv itself — stage it so the verified lockfile is
# committed together with the code.
if [ -f uv.lock ] && ! git diff --quiet -- uv.lock 2>/dev/null; then git add uv.lock; fi
git diff --cached --quiet && { echo "[commit] nothing staged — run ./4-add.sh first" >&2; exit 1; }
if [ $# -ge 1 ]; then
    MSG="$1"
else
    echo "[commit] usage: ./5-commit.sh \"<message>\"" >&2; exit 1
fi
git commit -m "$MSG"
