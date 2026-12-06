#!/usr/bin/env bash
# Publish the Pickle Files WebDAV endpoint through Tailscale Funnel.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8443}"
FUNNEL_PATH="${PICKLE_FUNNEL_PATH:-/inbox}"
PROBE_URL="http://127.0.0.1:${PORT}/"

if ! command -v tailscale >/dev/null 2>&1; then
  echo "tailscale not found. Run $DIR/install-tailscale.sh first." >&2
  exit 1
fi
if ! tailscale ip -4 >/dev/null 2>&1; then
  echo "Tailscale is not connected. Run: sudo tailscale up" >&2
  exit 1
fi

# Funnel proxies to 127.0.0.1, so the backend must be listening there first.
# WebDAV returns 401 without credentials (or 200 with a session), both mean "up".
if command -v curl >/dev/null 2>&1; then
  CODE="$(curl -sS --max-time 3 -o /dev/null -w '%{http_code}' "$PROBE_URL" 2>/dev/null || true)"
  if [[ -z "$CODE" || "$CODE" == "000" ]]; then
    echo "Nothing is responding at $PROBE_URL." >&2
    echo "Start it first: $DIR/start-rclone.sh (or $DIR/start-oauth2-proxy.sh)" >&2
    exit 1
  fi
else
  echo "curl not found; skipping backend health check." >&2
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

run_tailscale funnel --bg --yes --set-path="$FUNNEL_PATH" "$PORT"

echo
echo "Funnel configured: ${FUNNEL_PATH} -> http://127.0.0.1:${PORT}"
echo "Use PORT=4180 when Funnel should reach oauth2-proxy instead of rclone."
run_tailscale funnel status
