#!/usr/bin/env bash
# Show the status of the Pickle Inbox WebDAV (rclone) and probe it.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${PICKLE_DATA_DIR:-$HOME/pickle-files-webdav}"
PID_FILE="${PICKLE_PID_FILE:-$HOME/.config/pickle-files-webdav/.pid}"
PORT="${PORT:-8443}"
HOST="${HOST:-127.0.0.1}"
TAILSCALE_IP="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
LOG_FILE="$DATA_DIR/logs/server.log"
INBOX_DIR="${PICKLE_INBOX_DIR:-$DATA_DIR/inbox}"
HTPASSWD_FILE="${PICKLE_HTPASSWD_FILE:-$HOME/.config/pickle-files-webdav/.htpasswd}"
RCLONE_USER_FILE="${PICKLE_RCLONE_USER_FILE:-$HOME/.config/pickle-files-webdav/.rclone-user}"
RCLONE_PASS_FILE="${PICKLE_RCLONE_PASS_FILE:-$HOME/.config/pickle-files-webdav/.rclone-pass}"

pretty_path() {
  case "$1" in
    "$HOME") printf '~' ;;
    "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;;
    *) printf '%s' "$1" ;;
  esac
}

is_running() {
  local pid="${1:-}" stat_line state
  [[ -n "$pid" ]] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  if [[ -r "/proc/$pid/stat" ]]; then
    stat_line="$(<"/proc/$pid/stat")"
    state="${stat_line#*) }"
    state="${state%% *}"
    [[ "$state" == "Z" ]] && return 1
  fi
  return 0
}

# Resolve auth for display. htpasswd hashes are one-way, so a health check can
# only authenticate when explicit credentials are supplied.
AUTH_MODE=""; AUTH_DESC=""
HEALTH_USER="${PICKLE_HEALTH_USER:-}"
HEALTH_PASS="${PICKLE_HEALTH_PASS:-}"
if [[ -n "${PICKLE_RCLONE_USER:-}" && -n "${PICKLE_RCLONE_PASS:-}" ]]; then
  AUTH_MODE="single"
  AUTH_DESC="single $PICKLE_RCLONE_USER / **** (env)"
  if [[ -z "$HEALTH_USER" ]]; then
    HEALTH_USER="$PICKLE_RCLONE_USER"
    HEALTH_PASS="$PICKLE_RCLONE_PASS"
  fi
elif [[ -f "$HTPASSWD_FILE" && -s "$HTPASSWD_FILE" ]]; then
  AUTH_MODE="htpasswd"
  cnt="$(grep -c "^[^:]*:" "$HTPASSWD_FILE" 2>/dev/null || echo 0)"
  AUTH_DESC="htpasswd $cnt user(s) in $(pretty_path "$HTPASSWD_FILE")"
elif [[ -f "$RCLONE_USER_FILE" || -f "$RCLONE_PASS_FILE" ]]; then
  AUTH_MODE="single"
  legacy_user="$(tr -d '\r\n' <"$RCLONE_USER_FILE" 2>/dev/null || echo pickle)"
  legacy_pass="$(tr -d '\r\n' <"$RCLONE_PASS_FILE" 2>/dev/null || echo 1)"
  [[ -n "$legacy_user" ]] || legacy_user="pickle"
  [[ -n "$legacy_pass" ]] || legacy_pass="1"
  AUTH_DESC="single $legacy_user / **** (legacy files)"
  if [[ -z "$HEALTH_USER" ]]; then
    HEALTH_USER="$legacy_user"
    HEALTH_PASS="$legacy_pass"
  fi
else
  AUTH_MODE="htpasswd"
  AUTH_DESC="htpasswd (not yet created, will be pickle:1 on next start)"
fi

echo "Pickle Inbox WebDAV (rclone)"
echo "  Local:   http://${HOST}:${PORT}"
if [[ -n "$TAILSCALE_IP" ]]; then
  echo "  Tailnet: http://${TAILSCALE_IP}:${PORT}"
fi
echo "  Inbox:   $(pretty_path "$INBOX_DIR")"
echo "  Auth:    $AUTH_DESC"
if [[ "$AUTH_MODE" == "htpasswd" && -f "$HTPASSWD_FILE" ]]; then
  echo "  Users:   $(cut -d: -f1 "$HTPASSWD_FILE" | tr '\n' ' ')"
fi
if [[ -f "$HTPASSWD_FILE" ]]; then
  echo "  Htpasswd: $(pretty_path "$HTPASSWD_FILE") ($(stat -c %a "$HTPASSWD_FILE" 2>/dev/null || stat -f %Lp "$HTPASSWD_FILE" 2>/dev/null || echo ? ) perms)"
fi
if [[ -f "$RCLONE_USER_FILE" ]]; then echo "  Legacy user: $(pretty_path "$RCLONE_USER_FILE")"; fi
if [[ -f "$RCLONE_PASS_FILE" ]]; then echo "  Legacy pass: $(pretty_path "$RCLONE_PASS_FILE")"; fi

if command -v rclone >/dev/null 2>&1; then
  echo "  Rclone:  $(rclone version --check 2>/dev/null | head -n 1 || rclone version 2>/dev/null | head -n 1)"
elif [[ -x "$HOME/.local/bin/rclone" ]]; then
  echo "  Rclone:  $($HOME/.local/bin/rclone version | head -n 1) ($HOME/.local/bin/rclone)"
else
  echo "  Rclone:  not installed (run ./install-rclone.sh)"
fi

PID="$(cat "$PID_FILE" 2>/dev/null || true)"
if ! is_running "${PID:-}"; then
  PID="$(pgrep -f "rclone.*serve.*webdav.*${INBOX_DIR}" | head -n 1 || true)"
  if [[ -z "$PID" ]]; then
    PID="$(pgrep -f "rclone serve webdav" | head -n 1 || true)"
  fi
fi
if is_running "${PID:-}"; then
  echo "  Process: running (PID $PID)"
else
  echo "  Process: stopped"
  exit 0
fi
if [[ -f "$LOG_FILE" ]]; then
  echo "  Log:     $(pretty_path "$LOG_FILE")"
fi

if command -v curl >/dev/null 2>&1; then
  if [[ "$AUTH_MODE" == "htpasswd" ]]; then
    if [[ -n "$RCLONE_PASS" ]]; then
      if RESPONSE="$(curl -sS --max-time 3 -u "${RCLONE_USER}:${RCLONE_PASS}" -w $'\n%{http_code}' "http://${HOST}:${PORT}/" 2>/dev/null)"; then
        CODE="${RESPONSE##*$'\n'}"; BODY="${RESPONSE%$'\n'*}"
        BODY="$(printf '%s' "$BODY" | tr -d '\r\n' | head -c 120)"
        echo "  Health:  $CODE $BODY (as $RCLONE_USER)"
      else
        echo "  Health:  unreachable (http://${HOST}:${PORT}/)"
      fi
    else
      if CODE2="$(curl -sS --max-time 3 -o /dev/null -w '%{http_code}' "http://${HOST}:${PORT}/" 2>/dev/null)"; then
        if [[ "$CODE2" == "401" ]]; then
          echo "  Health:  401 Unauthorized (WebDAV up, auth required - htpasswd mode)"
        else
          echo "  Health:  $CODE2 (unauth)"
        fi
      else
        echo "  Health:  unreachable (http://${HOST}:${PORT}/)"
      fi
    fi
    if CODE2="$(curl -sS --max-time 2 -o /dev/null -w '%{http_code}' "http://${HOST}:${PORT}/" 2>/dev/null)"; then
      echo "  No-auth: $CODE2 (expected 401)"
    fi
  else
    if RESPONSE="$(curl -sS --max-time 3 -u "${RCLONE_USER}:${RCLONE_PASS}" -w $'\n%{http_code}' "http://${HOST}:${PORT}/" 2>/dev/null)"; then
      CODE="${RESPONSE##*$'\n'}"; BODY="${RESPONSE%$'\n'*}"
      BODY="$(printf '%s' "$BODY" | tr -d '\r\n' | head -c 120)"
      echo "  Health:  $CODE $BODY"
    else
      echo "  Health:  unreachable (http://${HOST}:${PORT}/)"
    fi
    if CODE2="$(curl -sS --max-time 2 -o /dev/null -w '%{http_code}' "http://${HOST}:${PORT}/" 2>/dev/null)"; then
      echo "  No-auth: $CODE2 (expected 401)"
    fi
  fi
else
  echo "  Health:  skipped (curl not installed)"
fi
