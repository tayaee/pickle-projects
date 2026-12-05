#!/bin/sh
# 8-push.sh — push branch + tags; tag push triggers the release workflow (if CI is set up).
set -eu
BRANCH="$(git branch --show-current)"
git push origin "$BRANCH"
git push origin --tags
echo "[push] pushed $BRANCH + tags"

if ! command -v gh >/dev/null 2>&1; then
    echo "[push] gh not installed — skipping release watch"
    exit 0
fi

VER="v$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml | head -n 1)"
echo "[push] waiting for release $VER (max 120s)..."
i=0
while [ "$i" -lt 24 ]; do
    if gh release view "$VER" >/dev/null 2>&1; then
        echo "[push] release $VER published:"
        gh release view "$VER" --json assets --jq '.assets[].name'
        exit 0
    fi
    sleep 5; i=$((i + 1))
done
echo "[push] timed out waiting for $VER (push itself succeeded)" >&2
exit 0
