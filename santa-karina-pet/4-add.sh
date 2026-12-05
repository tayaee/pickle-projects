#!/bin/sh
# 4-add.sh — stage tracked updates; also stage new files if any appear.
# Only source is staged: heavy outputs (videos/, dist/, build/, *.mp4,
# frames_rgba/ if you choose to gitignore it) must be listed in .gitignore
# so they never appear in `git ls-files --others --exclude-standard`.
set -eu
git add -u
# NUL-safe staging: keeps paths with spaces/quotes/newlines intact; -r skips
# `git add` when there is nothing new to stage.
git ls-files --others --exclude-standard -z | xargs -0 -r git add --
echo "[add] staged:"
git diff --cached --name-only
