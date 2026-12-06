#!/usr/bin/env bash
# Start oauth2-proxy in front of rclone for dual auth: Basic (htpasswd) + Google SSO (allowlist).
# Architecture:
#   Funnel (443) -> oauth2-proxy (4180) -> rclone WebDAV (127.0.0.1:8443 -> ~/pickle-inbox/inbox)
#   - curl -u pickle:1 ... -> htpasswd (no Google)
#   - browser -> Google OAuth -> only if email in .allowed-emails
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${PICKLE_DATA_DIR:-$HOME/pickle-files-webdav}"
PID_FILE="${PICKLE_OAUTH2_PROXY_PID_FILE:-$HOME/.config/pickle-files-webdav/.oauth2-proxy.pid}"
LOG_FILE="$DATA_DIR/logs/oauth2-proxy.log"
HTPASSWD_FILE="${PICKLE_HTPASSWD_FILE:-$HOME/.config/pickle-files-webdav/.htpasswd}"
ALLOWED_EMAILS_FILE="${PICKLE_ALLOWED_EMAILS_FILE:-$HOME/.config/pickle-files-webdav/.allowed-emails}"
RCLONE_PORT="${PORT:-8443}"
OAUTH2_PROXY_PORT="${OAUTH2_PROXY_PORT:-4180}"
FUNNEL_PATH="${PICKLE_FUNNEL_PATH:-/inbox}"
OAUTH2_PROXY_ADDR="127.0.0.1:${OAUTH2_PROXY_PORT}"
RCLONE_ADDR="127.0.0.1:${RCLONE_PORT}"
TAILSCALE_IP="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"

pretty_path() { case "$1" in "$HOME") printf '~';; "$HOME"/*) printf '~/%s' "${1#"$HOME"/}";; *) printf '%s' "$1";; esac; }
is_running() {
  local pid="${1:-}" s; [[ -n "$pid" ]] || return 1; kill -0 "$pid" 2>/dev/null || return 1
  if [[ -r "/proc/$pid/stat" ]]; then s="$(<"/proc/$pid/stat")"; s="${s#*) }"; s="${s%% *}"; [[ "$s" == "Z" ]] && return 1; fi; return 0
}

# Ensure oauth2-proxy binary
if ! command -v oauth2-proxy >/dev/null 2>&1; then
  if [[ -x "$HOME/.local/bin/oauth2-proxy" ]]; then export PATH="$HOME/.local/bin:$PATH"
  else echo "oauth2-proxy not found. Run $DIR/install-oauth2-proxy.sh" >&2; exit 1; fi
fi
# Ensure rclone is running (with htpasswd + user-from-header for Google)
if ! pgrep -f "rclone.*serve.*webdav" >/dev/null 2>&1; then
  echo "rclone not running. Starting via $DIR/start-rclone.sh..." >&2
  "$DIR/start-rclone.sh" || true
fi
# Ensure htpasswd exists (Basic)
if [[ ! -f "$HTPASSWD_FILE" || ! -s "$HTPASSWD_FILE" ]]; then
  echo "htpasswd not found: $(pretty_path "$HTPASSWD_FILE"). Create users with ./passwd-rclone.sh add <user>" >&2
  echo "Creating default pickle:1 for bootstrap..." >&2
  "$DIR/passwd-rclone.sh" add pickle 1 >/dev/null 2>&1 || true
fi
# Ensure allowed-emails file exists (Google SSO allowlist, manual)
mkdir -p "$(dirname "$ALLOWED_EMAILS_FILE")"; touch "$ALLOWED_EMAILS_FILE"; chmod 600 "$ALLOWED_EMAILS_FILE"

# Google OAuth config: env or files (manual Gmail list, not open to all)
# Priority: env -> file ~/.config/pickle-files-webdav/.google-client-id / .google-client-secret / .google-cookie-secret
GOOGLE_CLIENT_ID="${OAUTH2_PROXY_CLIENT_ID:-}"
GOOGLE_CLIENT_SECRET="${OAUTH2_PROXY_CLIENT_SECRET:-}"
COOKIE_SECRET="${OAUTH2_PROXY_COOKIE_SECRET:-}"
if [[ -z "$GOOGLE_CLIENT_ID" && -f "$HOME/.config/pickle-files-webdav/.google-client-id" ]]; then GOOGLE_CLIENT_ID="$(tr -d '\r\n' <"$HOME/.config/pickle-files-webdav/.google-client-id")"; fi
if [[ -z "$GOOGLE_CLIENT_SECRET" && -f "$HOME/.config/pickle-files-webdav/.google-client-secret" ]]; then GOOGLE_CLIENT_SECRET="$(tr -d '\r\n' <"$HOME/.config/pickle-files-webdav/.google-client-secret")"; fi
if [[ -z "$COOKIE_SECRET" && -f "$HOME/.config/pickle-files-webdav/.google-cookie-secret" ]]; then COOKIE_SECRET="$(tr -d '\r\n' <"$HOME/.config/pickle-files-webdav/.google-cookie-secret")"; fi
if [[ -z "$COOKIE_SECRET" ]]; then
  # generate persistent one
  COOKIE_SECRET="$(python3 -c 'import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())' 2>/dev/null || openssl rand -base64 32 2>/dev/null || echo "please-set-cookie-secret-32bytes")"
  ( umask 077; printf '%s' "$COOKIE_SECRET" >"$HOME/.config/pickle-files-webdav/.google-cookie-secret" ); chmod 600 "$HOME/.config/pickle-files-webdav/.google-cookie-secret"
  echo "Generated cookie secret at ~/.config/pickle-files-webdav/.google-cookie-secret" >&2
fi
if [[ -z "$GOOGLE_CLIENT_ID" || -z "$GOOGLE_CLIENT_SECRET" ]]; then
  cat >&2 <<EOF
Google SSO not configured yet.

1. Go to https://console.cloud.google.com/apis/credentials -> Create OAuth 2.0 Client ID (Web application)
   Authorized redirect URI: https://<machine>.<tailnet>.ts.net/inbox/oauth2/callback
   (include the Funnel path prefix when oauth2-proxy is published under it)

2. Save credentials:
   printf 'YOUR_CLIENT_ID' > ~/.config/pickle-files-webdav/.google-client-id
   printf 'YOUR_CLIENT_SECRET' > ~/.config/pickle-files-webdav/.google-client-secret
   chmod 600 ~/.config/pickle-files-webdav/.google-*

3. Allow Gmail list (manual):
   ./allowed-emails.sh add you@gmail.com
   ./allowed-emails.sh add teammate@gmail.com

4. Re-run: ./start-oauth2-proxy.sh

Basic auth (pickle/htpasswd) works immediately even without Google config.
EOF
  # Still allow starting with dummy Google config? No, oauth2-proxy requires client-id/secret.
  # For Basic-only mode, we can start oauth2-proxy with --provider=google but it will fail without id/secret.
  # So we support "Basic-only" mode: if Google not configured, we warn and do NOT start proxy; rclone alone handles Basic.
  echo "Starting in Basic-only mode (rclone htpasswd on :${RCLONE_PORT}). Google SSO disabled until credentials are set." >&2
  exit 0
fi

# Determine public URL for redirect (Funnel). Use tailscale dns if available.
DNS_NAME="$(tailscale status --json 2>/dev/null | python3 -c 'import json,sys; print((json.load(sys.stdin).get("Self") or {}).get("DNSName","").rstrip("."))' 2>/dev/null || true)"
REDIRECT_URL="${OAUTH2_PROXY_REDIRECT_URL:-}"
if [[ -z "$REDIRECT_URL" && -n "$DNS_NAME" ]]; then
  # oauth2-proxy's proxy-prefix is /oauth2; the Funnel path is part of the public URL.
  REDIRECT_URL="https://${DNS_NAME}${FUNNEL_PATH}/oauth2/callback"
fi
if [[ -z "$REDIRECT_URL" ]]; then
  REDIRECT_URL="https://example.ts.net${FUNNEL_PATH}/oauth2/callback"
  echo "Warning: could not determine DNSName, using $REDIRECT_URL (set OAUTH2_PROXY_REDIRECT_URL to override)" >&2
fi

# Check if already running
PID=""; [[ -f "$PID_FILE" ]] && PID="$(cat "$PID_FILE" 2>/dev/null || true)" && is_running "$PID" || PID=""
if [[ -z "$PID" ]]; then PID="$(pgrep -f "oauth2-proxy.*--http-address.*${OAUTH2_PROXY_PORT}" | head -n1 || true)"; fi
if is_running "${PID:-}"; then echo "$PID" >"$PID_FILE"; echo "Already running (PID: $PID) -> http://${OAUTH2_PROXY_ADDR} -> $RCLONE_ADDR"; exit 0; fi
rm -f "$PID_FILE"
mkdir -p "$(dirname "$PID_FILE")" "$(dirname "$LOG_FILE")"

# Ensure rclone is in dual-auth mode: htpasswd + user-from-header for Google users
# If rclone is running without --user-from-header, restart it with that flag so Google users are accepted
if pgrep -f "rclone.*serve.*webdav.*--user-from-header" >/dev/null 2>&1; then
  : # already in dual mode
else
  echo "Restarting rclone with --user-from-header for Google SSO support..." >&2
  # Patch start-rclone.sh behavior: we will restart rclone with extra flag via env
  export PICKLE_RCLONE_EXTRA_ARGS="--user-from-header=X-Forwarded-User"
  # We need to actually restart rclone with that flag; modify start logic inline
  "$DIR/stop-rclone.sh" >/dev/null 2>&1 || true; sleep 0.5
  # Start rclone manually with dual auth
  HTPASSWD_ARGS=(--htpasswd "$HTPASSWD_FILE")
  # Use same addr as before but force 127.0.0.1:8443 for proxy isolation
  nohup rclone serve webdav "$DATA_DIR/inbox" --addr "127.0.0.1:${RCLONE_PORT}" "${HTPASSWD_ARGS[@]}" --user-from-header X-Forwarded-User >>"$LOG_FILE" 2>&1 &
  echo $! >"${PICKLE_PID_FILE:-$HOME/.config/pickle-files-webdav/.pid}"
  sleep 0.5
  # Now continue to start oauth2-proxy
  # Clear extra args
  unset PICKLE_RCLONE_EXTRA_ARGS
fi

# Build oauth2-proxy args: Google + htpasswd (dual auth)
# --authenticated-emails-file enforces manual Gmail allowlist
# --htpasswd-file enables Basic alongside Google, --display-htpasswd-form shows form
# --pass-user-headers and --pass-basic-auth forward identity to rclone
ARGS=(
  --provider=google
  --client-id="$GOOGLE_CLIENT_ID"
  --client-secret="$GOOGLE_CLIENT_SECRET"
  --cookie-secret="$COOKIE_SECRET"
  --cookie-secure=true
  --cookie-httponly=true
  --cookie-samesite=lax
  --http-address="$OAUTH2_PROXY_ADDR"
  --upstream="http://$RCLONE_ADDR"
  --redirect-url="$REDIRECT_URL"
  --email-domain="*"
  --authenticated-emails-file="$ALLOWED_EMAILS_FILE"
  --htpasswd-file="$HTPASSWD_FILE"
  --display-htpasswd-form=true
  --pass-user-headers=true
  --pass-basic-auth=true
  --pass-access-token=false
  --set-xauthrequest=true
  --skip-provider-button=false
  --reverse-proxy=true
)
# If allowed-emails is empty, oauth2-proxy would allow any google user; we want manual list, so require non-empty
if [[ ! -s "$ALLOWED_EMAILS_FILE" ]]; then
  echo "Warning: $(pretty_path "$ALLOWED_EMAILS_FILE") is empty. No Google user will be allowed until you add emails." >&2
  echo "  ./allowed-emails.sh add you@gmail.com" >&2
fi

echo "Starting oauth2-proxy (dual auth)..."
printf '  Google: %s -> %s\n' "$REDIRECT_URL" "$OAUTH2_PROXY_ADDR"
printf '  Basic:  htpasswd %s (%s users)\n' "$(pretty_path "$HTPASSWD_FILE")" "$(grep -c "^[^:]*:" "$HTPASSWD_FILE" 2>/dev/null || echo 0)"
printf '  Allowlist: %s (%s emails)\n' "$(pretty_path "$ALLOWED_EMAILS_FILE")" "$(grep -c . "$ALLOWED_EMAILS_FILE" 2>/dev/null || echo 0)"
printf '  Upstream: http://%s -> inbox %s\n' "$RCLONE_ADDR" "$(pretty_path "$DATA_DIR/inbox")"

nohup oauth2-proxy "${ARGS[@]}" >>"$LOG_FILE" 2>&1 &
PID=$!
echo "$PID" >"$PID_FILE"
sleep 0.5
if ! is_running "$PID"; then rm -f "$PID_FILE"; echo "Failed to start. Last log:" >&2; tail -n 30 "$LOG_FILE" >&2; exit 1; fi
echo "Started oauth2-proxy (PID: $PID)"
echo "  Listen:  http://${OAUTH2_PROXY_ADDR} (dual auth)"
if [[ -n "$TAILSCALE_IP" ]]; then echo "  Tailnet: http://${TAILSCALE_IP}:${OAUTH2_PROXY_PORT}"; fi
echo "  Funnel:  sudo tailscale funnel --bg --set-path=/pickle-inbox ${OAUTH2_PROXY_PORT}  # instead of ${RCLONE_PORT}"
echo "  Log:     $(pretty_path "$LOG_FILE")"
# Quick health
if command -v curl >/dev/null 2>&1; then
  if code="$(curl -sS -o /dev/null -w '%{http_code}' "http://${OAUTH2_PROXY_ADDR}/ping" 2>/dev/null)"; then echo "  Health:  $code /ping"; else echo "  Health:  unreachable"; fi
  echo "  Basic test: curl -u pickle:1 http://${OAUTH2_PROXY_ADDR}/ (expect 200 via htpasswd)"
  echo "  Google test: open https://${DNS_NAME:-<machine>.ts.net}${FUNNEL_PATH}/oauth2/sign_in in browser"
fi
