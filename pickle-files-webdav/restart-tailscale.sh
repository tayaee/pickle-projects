#!/usr/bin/env bash
# Reconfigure Tailscale Funnel: remove legacy paths and publish /webdav.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NEW_PATH="${PICKLE_FUNNEL_PATH:-/inbox}"
LEGACY_PATHS="${PICKLE_LEGACY_FUNNEL_PATHS:-/pickle-inbox /pickle-files-webdav /webdav}"

if ! command -v tailscale >/dev/null 2>&1; then
  echo "tailscale not found. Run $DIR/install-tailscale.sh first." >&2
  exit 1
fi

# Run a Tailscale command, retrying with sudo when the current user is not
# allowed to change the Funnel configuration.
run_tailscale() {
  if [[ $EUID -eq 0 ]]; then
    tailscale "$@"
    return
  fi
  if tailscale "$@" 2>/dev/null; then
    return 0
  fi
  if command -v sudo >/dev/null 2>&1; then
    echo "Retrying with sudo: tailscale $*" >&2
    sudo tailscale "$@"
  else
    echo "Cannot run 'tailscale $*' as $(id -un); try as root." >&2
    return 1
  fi
}

STATUS_JSON="$(tailscale funnel status --json 2>/dev/null || true)"
if [[ -z "$STATUS_JSON" ]]; then
  echo "Warning: could not read Funnel status; legacy paths were not removed." >&2
fi

for path in $LEGACY_PATHS; do
  [[ -n "$path" && "$path" != "$NEW_PATH" ]] || continue
  if [[ "$STATUS_JSON" == *"\"$path\""* ]]; then
    echo "Removing Funnel path: $path"
    run_tailscale funnel --https=443 --set-path="$path" off
  else
    echo "Funnel path not present: $path"
  fi
done

PICKLE_FUNNEL_PATH="$NEW_PATH" "$DIR/start-tailscale.sh"
