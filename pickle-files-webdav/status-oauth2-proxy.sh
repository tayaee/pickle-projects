#!/usr/bin/env bash
set -euo pipefail
PID_FILE="${PICKLE_OAUTH2_PROXY_PID_FILE:-$HOME/.config/pickle-files-webdav/.oauth2-proxy.pid}"
OAUTH2_PROXY_PORT="${OAUTH2_PROXY_PORT:-4180}"
LOG_FILE="${PICKLE_DATA_DIR:-$HOME/pickle-files-webdav}/logs/oauth2-proxy.log"
HTPASSWD_FILE="${PICKLE_HTPASSWD_FILE:-$HOME/.config/pickle-files-webdav/.htpasswd}"
ALLOWED_EMAILS_FILE="${PICKLE_ALLOWED_EMAILS_FILE:-$HOME/.config/pickle-files-webdav/.allowed-emails}"
pretty_path() { case "$1" in "$HOME") printf '~';; "$HOME"/*) printf '~/%s' "${1#"$HOME"/}";; *) printf '%s' "$1";; esac; }
is_running() { local pid="${1:-}" s; [[ -n "$pid" ]] || return 1; kill -0 "$pid" 2>/dev/null || return 1; if [[ -r "/proc/$pid/stat" ]]; then s="$(<"/proc/$pid/stat")"; s="${s#*) }"; s="${s%% *}"; [[ "$s" == "Z" ]] && return 1; fi; return 0; }
echo "OAuth2-Proxy (dual auth)"
echo "  Listen:  http://127.0.0.1:${OAUTH2_PROXY_PORT}"
if [[ -n "$(tailscale ip -4 2>/dev/null | head -n1 || true)" ]]; then echo "  Tailnet: http://$(tailscale ip -4 2>/dev/null | head -n1):${OAUTH2_PROXY_PORT}"; fi
if [[ -f "$HTPASSWD_FILE" ]]; then echo "  Htpasswd: $(pretty_path "$HTPASSWD_FILE") ($(grep -c "^[^:]*:" "$HTPASSWD_FILE" 2>/dev/null || echo 0) users: $(cut -d: -f1 "$HTPASSWD_FILE" | tr '\n' ' '))"; else echo "  Htpasswd: missing"; fi
if [[ -f "$ALLOWED_EMAILS_FILE" ]]; then echo "  Allowlist: $(pretty_path "$ALLOWED_EMAILS_FILE") ($(grep -c . "$ALLOWED_EMAILS_FILE" 2>/dev/null || echo 0) emails)"; else echo "  Allowlist: missing"; fi
if [[ -f "$ALLOWED_EMAILS_FILE" && -s "$ALLOWED_EMAILS_FILE" ]]; then echo "  Emails:"; sed 's/^/    - /' "$ALLOWED_EMAILS_FILE"; fi
if command -v oauth2-proxy >/dev/null 2>&1; then echo "  Binary:  $(oauth2-proxy --version 2>&1 | head -n1)"; elif [[ -x "$HOME/.local/bin/oauth2-proxy" ]]; then echo "  Binary:  $($HOME/.local/bin/oauth2-proxy --version 2>&1 | head -n1)"; else echo "  Binary:  not installed (./install-oauth2-proxy.sh)"; fi
PID="$(cat "$PID_FILE" 2>/dev/null || true)"
if ! is_running "${PID:-}"; then PID="$(pgrep -f "oauth2-proxy.*--http-address.*${OAUTH2_PROXY_PORT}" | head -n1 || true)"; fi
if is_running "${PID:-}"; then echo "  Process: running (PID $PID)"; else echo "  Process: stopped"; exit 0; fi
if [[ -f "$LOG_FILE" ]]; then echo "  Log:     $(pretty_path "$LOG_FILE")"; fi
if command -v curl >/dev/null 2>&1; then
  if code="$(curl -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:${OAUTH2_PROXY_PORT}/ping" 2>/dev/null)"; then echo "  Health:  $code /ping"; fi
  echo "  Basic:   curl -u pickle:1 http://127.0.0.1:${OAUTH2_PROXY_PORT}/ (200 if htpasswd ok)"
  echo "  Google:  http://127.0.0.1:${OAUTH2_PROXY_PORT}/oauth2/sign_in (redirect to Google)"
fi
