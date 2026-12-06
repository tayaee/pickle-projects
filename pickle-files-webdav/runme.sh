#!/usr/bin/env bash
# Restart the full stack: rclone, oauth2-proxy (when configured), then Tailscale Funnel.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="$HOME/.config/pickle-files-webdav"
FUNNEL_PORT=8443

echo "==> rclone"
"$DIR/restart-rclone.sh"

# oauth2-proxy sits in front of rclone when Google SSO is configured.
if [[ -f "$CONFIG_DIR/.google-client-id" && -f "$CONFIG_DIR/.google-client-secret" ]] \
  || pgrep -f "oauth2-proxy" >/dev/null 2>&1 \
  || [[ -f "$CONFIG_DIR/.oauth2-proxy.pid" ]]; then
  echo
  echo "==> oauth2-proxy"
  "$DIR/restart-oauth2-proxy.sh"
  FUNNEL_PORT=4180
else
  echo
  echo "==> oauth2-proxy (skipped: Google SSO is not configured)"
fi

# Tailscale goes last so Funnel points at the service that is actually running.
echo
echo "==> tailscale (port $FUNNEL_PORT)"
PORT="$FUNNEL_PORT" "$DIR/restart-tailscale.sh"
