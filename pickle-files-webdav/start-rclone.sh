#!/usr/bin/env bash
# Start the Pickle Inbox WebDAV (rclone) in the background.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

DATA_DIR="${PICKLE_DATA_DIR:-$HOME/pickle-files-webdav}"
PID_FILE="${PICKLE_PID_FILE:-$HOME/.config/pickle-files-webdav/.pid}"
PORT="${PORT:-8443}"
HOST="${HOST:-127.0.0.1}"
RCLONE_ADDR="${PICKLE_RCLONE_ADDR:-}"
TAILSCALE_IP="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
if [[ -n "$RCLONE_ADDR" ]]; then
  ADDR="$RCLONE_ADDR"
elif [[ "$HOST" != "127.0.0.1" ]]; then
  ADDR="${HOST}:${PORT}"
else
  ADDR=":${PORT}"
fi
LOG_DIR="$DATA_DIR/logs"
LOG_FILE="$LOG_DIR/server.log"
INBOX_DIR="${PICKLE_INBOX_DIR:-$DATA_DIR/inbox}"

# Credentials: htpasswd file for multiple users (preferred) or single user/pass for 1-user mode.
# Precedence: env PICKLE_RCLONE_USER/PASS > htpasswd file > legacy .rclone-user/.rclone-pass > default pickle/1
HTPASSWD_FILE="${PICKLE_HTPASSWD_FILE:-$HOME/.config/pickle-files-webdav/.htpasswd}"
RCLONE_USER_FILE="${PICKLE_RCLONE_USER_FILE:-$HOME/.config/pickle-files-webdav/.rclone-user}"
RCLONE_PASS_FILE="${PICKLE_RCLONE_PASS_FILE:-$HOME/.config/pickle-files-webdav/.rclone-pass}"

# Ensure rclone is available (also check ~/.local/bin)
if ! command -v rclone >/dev/null 2>&1; then
  if [[ -x "$HOME/.local/bin/rclone" ]]; then
    export PATH="$HOME/.local/bin:$PATH"
  else
    echo "rclone not found. Run $DIR/install-rclone.sh first." >&2
    exit 1
  fi
fi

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

# Hash helper for htpasswd entries: htpasswd -B, then Python crypt (quiet), then apr1.
hash_password() {
  local pass="$1" hash
  if command -v htpasswd >/dev/null 2>&1; then
    hash="$(htpasswd -nbB -C 12 _ "$pass" 2>/dev/null | cut -d: -f2- || true)"
    if [[ -n "$hash" ]]; then printf '%s' "$hash"; return 0; fi
  fi
  if python3 -W ignore::DeprecationWarning -c "import crypt" >/dev/null 2>&1; then
    hash="$(python3 -W ignore::DeprecationWarning - "$pass" <<'PY'
import crypt, sys
pw = sys.argv[1]
try:
    print(crypt.crypt(pw, crypt.mksalt(crypt.METHOD_BLOWFISH)))
except Exception:
    sys.exit(1)
PY
)"
    if [[ -n "$hash" && "$hash" == \$2* ]]; then
      printf '%s' "$hash"
      return 0
    fi
  fi
  if command -v openssl >/dev/null 2>&1; then
    hash="$(openssl passwd -apr1 -stdin <<<"$pass" 2>/dev/null || openssl passwd -apr1 "$pass" 2>/dev/null || true)"
    if [[ -n "$hash" ]]; then printf '%s' "$hash"; return 0; fi
  fi
  return 1
}

resolve_auth() {
  AUTH_MODE=""
  AUTH_ARGS=()
  AUTH_DESC=""
  RCLONE_USER=""; RCLONE_PASS=""; RCLONE_USER_SOURCE=""; RCLONE_PASS_SOURCE=""
  # 1. Env single-user overrides all
  if [[ -n "${PICKLE_RCLONE_USER:-}" && -n "${PICKLE_RCLONE_PASS:-}" ]]; then
    RCLONE_USER="$PICKLE_RCLONE_USER"
    RCLONE_PASS="$PICKLE_RCLONE_PASS"
    RCLONE_USER_SOURCE="env PICKLE_RCLONE_USER"
    RCLONE_PASS_SOURCE="env PICKLE_RCLONE_PASS"
    AUTH_MODE="single"
    AUTH_ARGS=(--user "$RCLONE_USER" --pass "$RCLONE_PASS")
    AUTH_DESC="single user $RCLONE_USER / **** (env)"
    return 0
  fi
  if [[ -n "${PICKLE_RCLONE_USER:-}" || -n "${PICKLE_RCLONE_PASS:-}" ]]; then
    echo "Both PICKLE_RCLONE_USER and PICKLE_RCLONE_PASS must be set together." >&2
    exit 1
  fi
  # 2. htpasswd file (multi-user)
  if [[ -f "$HTPASSWD_FILE" && -s "$HTPASSWD_FILE" ]]; then
    # validate file is not empty and has at least one valid line
    if grep -q "^[^:]*:[^:]*" "$HTPASSWD_FILE" 2>/dev/null; then
      AUTH_MODE="htpasswd"
      AUTH_ARGS=(--htpasswd "$HTPASSWD_FILE")
      local count
      count="$(grep -c "^[^:]*:" "$HTPASSWD_FILE" 2>/dev/null || echo 0)"
      AUTH_DESC="htpasswd $count user(s) in $(pretty_path "$HTPASSWD_FILE")"
      # first user for health ping (need plain password -> we use env if available, else unauth 401 check)
      RCLONE_USER="$(head -n1 "$HTPASSWD_FILE" | cut -d: -f1)"
      RCLONE_USER_SOURCE="file $(pretty_path "$HTPASSWD_FILE") (first user)"
      # pass not recoverable from hash; health will check 401
      RCLONE_PASS=""
      RCLONE_PASS_SOURCE="htpasswd (hash only, not recoverable)"
      return 0
    fi
  fi
  # 3. Legacy single-user files -> migrate to htpasswd
  if [[ -f "$RCLONE_USER_FILE" || -f "$RCLONE_PASS_FILE" ]]; then
    local legacy_user legacy_pass
    if [[ -f "$RCLONE_USER_FILE" ]]; then
      legacy_user="$(tr -d '\r\n' <"$RCLONE_USER_FILE")"
    else
      legacy_user="pickle"
    fi
    [[ -n "$legacy_user" ]] || legacy_user="pickle"
    if [[ -f "$RCLONE_PASS_FILE" ]]; then
      legacy_pass="$(tr -d '\r\n' <"$RCLONE_PASS_FILE")"
    else
      legacy_pass="1"
    fi
    [[ -n "$legacy_pass" ]] || legacy_pass="1"
    # Create htpasswd from legacy and switch to htpasswd mode
    mkdir -p "$(dirname "$HTPASSWD_FILE")"
    local hash
    if hash="$(hash_password "$legacy_pass")"; then
      ( umask 077; printf '%s:%s\n' "$legacy_user" "$hash" >"$HTPASSWD_FILE" )
      chmod 600 "$HTPASSWD_FILE"
      AUTH_MODE="htpasswd"
      AUTH_ARGS=(--htpasswd "$HTPASSWD_FILE")
      AUTH_DESC="htpasswd 1 user(s) in $(pretty_path "$HTPASSWD_FILE") (migrated from legacy files)"
      RCLONE_USER="$legacy_user"
      RCLONE_USER_SOURCE="migrated from $(pretty_path "$RCLONE_USER_FILE")"
      RCLONE_PASS="$legacy_pass"
      RCLONE_PASS_SOURCE="migrated from $(pretty_path "$RCLONE_PASS_FILE")"
      return 0
    else
      # fallback to single mode with legacy creds
      RCLONE_USER="$legacy_user"; RCLONE_PASS="$legacy_pass"
      AUTH_MODE="single"
      AUTH_ARGS=(--user "$RCLONE_USER" --pass "$RCLONE_PASS")
      AUTH_DESC="single user $RCLONE_USER / **** (legacy files)"
      return 0
    fi
  fi
  # 4. No file -> create default htpasswd with pickle:1
  mkdir -p "$(dirname "$HTPASSWD_FILE")"
  local def_user="pickle" def_pass="1" hash
  if hash="$(hash_password "$def_pass")"; then
    ( umask 077; printf '%s:%s\n' "$def_user" "$hash" >"$HTPASSWD_FILE" )
    chmod 600 "$HTPASSWD_FILE"
    AUTH_MODE="htpasswd"
    AUTH_ARGS=(--htpasswd "$HTPASSWD_FILE")
    AUTH_DESC="htpasswd 1 user(s) in $(pretty_path "$HTPASSWD_FILE") (default pickle:1 created)"
    RCLONE_USER="$def_user"; RCLONE_PASS="$def_pass"
    RCLONE_USER_SOURCE="default"
    RCLONE_PASS_SOURCE="default"
  else
    # fallback single
    RCLONE_USER="$def_user"; RCLONE_PASS="$def_pass"
    AUTH_MODE="single"
    AUTH_ARGS=(--user "$RCLONE_USER" --pass "$RCLONE_PASS")
    AUTH_DESC="single user $RCLONE_USER / **** (default fallback)"
  fi
}

health_ping() {
  local url="http://${HOST}:${PORT}/" response code body
  if ! command -v curl >/dev/null 2>&1; then
    echo "  Health:  skipped (curl not installed)"
    return 0
  fi
  if [[ "$AUTH_MODE" == "htpasswd" ]]; then
    # htpasswd hashes are one-way, so unauth 401 means server is up; try single valid user if RCLONE_PASS known (migrated/default)
    for _ in $(seq 1 10); do
      if [[ -n "${RCLONE_PASS:-}" ]]; then
        if response="$(curl -sS --max-time 2 -u "${RCLONE_USER}:${RCLONE_PASS}" -w $'\n%{http_code}' "$url" 2>/dev/null)"; then
          code="${response##*$'\n'}"
          body="${response%$'\n'*}"
          body="$(printf '%s' "$body" | tr -d '\r\n' | head -c 120)"
          echo "  Health:  $code $body (as $RCLONE_USER)"
          return 0
        fi
      fi
      # fallback: unauth check -> 401 means healthy
      if code="$(curl -sS --max-time 2 -o /dev/null -w '%{http_code}' "$url" 2>/dev/null)"; then
        if [[ "$code" == "401" ]]; then
          echo "  Health:  401 Unauthorized (WebDAV up, auth required)"
          return 0
        fi
        echo "  Health:  $code (unauth)"
        return 0
      fi
      sleep 0.2
    done
    echo "  Health:  unreachable ($url)"
    return 0
  else
    for _ in $(seq 1 10); do
      if response="$(curl -sS --max-time 2 -u "${RCLONE_USER}:${RCLONE_PASS}" -w $'\n%{http_code}' "$url" 2>/dev/null)"; then
        code="${response##*$'\n'}"
        body="${response%$'\n'*}"
        body="$(printf '%s' "$body" | tr -d '\r\n' | head -c 120)"
        echo "  Health:  $code $body"
        return 0
      fi
      sleep 0.2
    done
    echo "  Health:  unreachable ($url with $RCLONE_USER:****)"
    return 0
  fi
}

resolve_auth

PID=""
mkdir -p "$LOG_DIR" "$(dirname "$PID_FILE")" "$INBOX_DIR"
if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  is_running "${PID:-}" || PID=""
fi
if ! is_running "${PID:-}"; then
  PID="$(pgrep -f "rclone.*serve.*webdav.*${INBOX_DIR}" | head -n 1 || true)"
  if [[ -z "$PID" ]]; then
    PID="$(pgrep -f "rclone serve webdav" | head -n 1 || true)"
  fi
fi
if is_running "${PID:-}"; then
  echo "$PID" >"$PID_FILE"
  echo "Already running (PID: $PID) -> http://${HOST}:${PORT} (WebDAV $INBOX_DIR)"
  echo "  Auth:    $AUTH_DESC"
  health_ping
  exit 0
fi
rm -f "$PID_FILE"

# Start rclone serve webdav
nohup rclone serve webdav "$INBOX_DIR" --addr "$ADDR" "${AUTH_ARGS[@]}" >>"$LOG_FILE" 2>&1 &
PID=$!
echo "$PID" >"$PID_FILE"

sleep 0.5
if ! is_running "$PID"; then
  rm -f "$PID_FILE"
  echo "Failed to start. Last log lines from $LOG_FILE:" >&2
  tail -n 20 "$LOG_FILE" >&2 || true
  exit 1
fi

echo "Started Pickle Inbox WebDAV (rclone) (PID: $PID)"
echo "  Listen:  http://${HOST}:${PORT} (local, WebDAV)"
if [[ -n "$TAILSCALE_IP" ]]; then
  echo "  Tailnet: http://${TAILSCALE_IP}:${PORT}"
fi
echo "  Inbox:   $(pretty_path "$INBOX_DIR")"
echo "  Auth:    $AUTH_DESC"
if [[ "$AUTH_MODE" == "htpasswd" ]]; then
  echo "  Users:   $(cut -d: -f1 "$HTPASSWD_FILE" | tr '\n' ' ')"
  echo "  Manage:  ./passwd-rclone.sh list|add|del"
fi
echo "  Log:     $(pretty_path "$LOG_FILE")"
health_ping
