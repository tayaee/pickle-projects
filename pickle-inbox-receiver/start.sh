#!/usr/bin/env bash
# Start the Pickle Inbox receiver in the background.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

DATA_DIR="${PICKLE_DATA_DIR:-$HOME/pickle-inbox}"
TOKEN_FILE="${PICKLE_TOKEN_FILE:-$HOME/.config/pickle-inbox/.token}"
PID_FILE="${PICKLE_PID_FILE:-$HOME/.config/pickle-inbox/.pid}"
PORT="${PORT:-8443}"
HOST="${HOST:-127.0.0.1}"
TAILSCALE_IP="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
# Listen on localhost plus the Tailscale interface when it is available,
# so tailnet clients can reach the receiver without exposing the LAN.
export PICKLE_BIND_HOSTS="${PICKLE_BIND_HOSTS:-$HOST${TAILSCALE_IP:+,$TAILSCALE_IP}}"
LOG_DIR="$DATA_DIR/logs"
LOG_FILE="$LOG_DIR/server.log"

# Abbreviate paths under $HOME to ~ for friendlier output.
pretty_path() {
  case "$1" in
    "$HOME") printf '~' ;;
    "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;;
    *) printf '%s' "$1" ;;
  esac
}

# A process counts as running only while it exists and is not a zombie.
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

PID=""
if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  is_running "${PID:-}" || PID=""
fi
if ! is_running "${PID:-}"; then
  # A previous run may have lost its PID file (crash, cleanup, reboot).
  # Adopt the receiver process that still belongs to this checkout.
  PID="$(pgrep -f -x "python3 $DIR/receiver.py" | head -n 1 || true)"
fi
if is_running "${PID:-}"; then
  echo "$PID" >"$PID_FILE"
  echo "Already running (PID: $PID) -> http://${HOST}:${PORT}"
  exit 0
fi
rm -f "$PID_FILE"

# Resolve the token: environment first, then the persisted .token file,
# otherwise generate a new random token and store it with owner-only access.
mkdir -p "$LOG_DIR" "$(dirname "$TOKEN_FILE")" "$(dirname "$PID_FILE")"
TOKEN_SOURCE="environment variable PICKLE_TOKEN"
if [[ -z "${PICKLE_TOKEN:-}" ]]; then
  if [[ -f "$TOKEN_FILE" ]]; then
    PICKLE_TOKEN="$(tr -d '\r\n' <"$TOKEN_FILE")"
    TOKEN_SOURCE="token file $(pretty_path "$TOKEN_FILE")"
  else
    PICKLE_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
    ( umask 077; printf '%s\n' "$PICKLE_TOKEN" >"$TOKEN_FILE" )
    chmod 600 "$TOKEN_FILE"
    TOKEN_SOURCE="new token written to $(pretty_path "$TOKEN_FILE")"
  fi
fi
export PICKLE_TOKEN

export PICKLE_INBOX_DIR="${PICKLE_INBOX_DIR:-$DATA_DIR/inbox}"
mkdir -p "$PICKLE_INBOX_DIR"

nohup python3 "$DIR/receiver.py" >>"$LOG_FILE" 2>&1 &
PID=$!
echo "$PID" >"$PID_FILE"

sleep 0.5
if ! is_running "$PID"; then
  rm -f "$PID_FILE"
  echo "Failed to start. Last log lines from $LOG_FILE:" >&2
  tail -n 20 "$LOG_FILE" >&2 || true
  exit 1
fi

MASKED="****${PICKLE_TOKEN: -4}"
echo "Started Pickle Inbox receiver (PID: $PID)"
echo "  Listen:  http://${HOST}:${PORT} (local)"
if [[ -n "$TAILSCALE_IP" ]]; then
  echo "  Tailnet: http://${TAILSCALE_IP}:${PORT}"
fi
echo "  Inbox:   $(pretty_path "$PICKLE_INBOX_DIR")"
echo "  Token:   $MASKED ($TOKEN_SOURCE)"
echo "  Log:     $(pretty_path "$LOG_FILE")"
