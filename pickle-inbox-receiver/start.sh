#!/usr/bin/env bash
# Start the Pickle Inbox receiver in the background.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

PORT="${PORT:-8443}"
HOST="${HOST:-127.0.0.1}"
PID_FILE="$DIR/.pid"
LOG_FILE="$DIR/server.log"
TOKEN_FILE="$DIR/.token"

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

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if is_running "${PID:-}"; then
    echo "Already running (PID: $PID) -> http://${HOST}:${PORT}"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

# Resolve the token: environment first, then the persisted .token file,
# otherwise generate a new random token and store it with owner-only access.
TOKEN_SOURCE="environment variable PICKLE_TOKEN"
if [[ -z "${PICKLE_TOKEN:-}" ]]; then
  if [[ -f "$TOKEN_FILE" ]]; then
    PICKLE_TOKEN="$(tr -d '\r\n' <"$TOKEN_FILE")"
    TOKEN_SOURCE="token file $TOKEN_FILE"
  else
    PICKLE_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
    ( umask 077; printf '%s\n' "$PICKLE_TOKEN" >"$TOKEN_FILE" )
    chmod 600 "$TOKEN_FILE"
    TOKEN_SOURCE="new token written to $TOKEN_FILE"
  fi
fi
export PICKLE_TOKEN

export PICKLE_INBOX_DIR="${PICKLE_INBOX_DIR:-$DIR/inbox}"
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
echo "  Listen:  http://${HOST}:${PORT}"
echo "  Inbox:   $PICKLE_INBOX_DIR"
echo "  Token:   $MASKED ($TOKEN_SOURCE)"
echo "  Log:     $LOG_FILE"
