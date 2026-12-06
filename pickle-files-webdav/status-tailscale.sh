#!/usr/bin/env bash
# Show Tailscale and Funnel status for the Pickle Files WebDAV endpoint.
set -euo pipefail

PORT="${PORT:-8443}"
FUNNEL_PATH="${PICKLE_FUNNEL_PATH:-/inbox}"
PROBE_URL="http://127.0.0.1:${PORT}/"

if ! command -v tailscale >/dev/null 2>&1; then
  echo "tailscale not found. Run ./install-tailscale.sh first." >&2
  exit 1
fi

echo "Tailscale"
echo "  Version: $(tailscale version 2>/dev/null | head -n 1)"
IPV4="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
echo "  IPv4:    ${IPV4:-not connected}"
if [[ -n "$IPV4" ]]; then
  tailscale status --peers=false 2>/dev/null | head -n 1 | sed 's/^/  Node:    /' || true
fi

echo
echo "Funnel"
tailscale funnel status 2>&1 | sed 's/^/  /' || true

echo
echo "WebDAV"
if command -v curl >/dev/null 2>&1; then
  CODE="$(curl -sS --max-time 3 -o /dev/null -w '%{http_code}' "$PROBE_URL" 2>/dev/null || true)"
  if [[ -z "$CODE" || "$CODE" == "000" ]]; then
    echo "  Local:   unreachable ($PROBE_URL)"
  else
    echo "  Local:   $CODE (401 is expected without credentials)"
  fi

  DNS_NAME="$(tailscale status --json 2>/dev/null | python3 -c 'import json,sys; print((json.load(sys.stdin).get("Self") or {}).get("DNSName", "").rstrip("."))' 2>/dev/null || true)"
  if [[ -n "$DNS_NAME" ]]; then
    PUBLIC_URL="https://${DNS_NAME}${FUNNEL_PATH}/"
    CODE="$(curl -sS --max-time 5 -o /dev/null -w '%{http_code}' "$PUBLIC_URL" 2>/dev/null || true)"
    if [[ -z "$CODE" || "$CODE" == "000" ]]; then
      echo "  Public:  unreachable ($PUBLIC_URL)"
      echo "           (Funnel requires an HTTPS certificate for ${DNS_NAME})"
    else
      echo "  Public:  $CODE ($PUBLIC_URL)"
    fi
  fi
else
  echo "  Local:   skipped (curl not installed)"
fi
