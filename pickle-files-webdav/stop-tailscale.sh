#!/usr/bin/env bash
# Stop publishing the Pickle Inbox receiver through Tailscale Funnel.
set -euo pipefail

FUNNEL_PATH="${PICKLE_FUNNEL_PATH:-/inbox}"

if ! command -v tailscale >/dev/null 2>&1; then
  echo "tailscale not found. Run ./install-tailscale.sh first." >&2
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

# Remove only this path's mapping; other Funnel paths keep working.
run_tailscale funnel --https=443 --set-path="$FUNNEL_PATH" off

echo
echo "Funnel mapping removed for ${FUNNEL_PATH}."
echo "The receiver itself keeps running; use ./stop.sh to stop it."
run_tailscale funnel status
