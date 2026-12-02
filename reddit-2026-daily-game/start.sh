#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

PORT="${PORT:-4103}"
HOST="${HOST:-127.0.0.1}"
PID_FILE="$DIR/.demo.pid"
LOG_FILE="$DIR/.demo.log"

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "Already running (PID: $PID) -> http://${HOST}:${PORT}"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

cd "$DIR/demo"
nohup python3 -m http.server "$PORT" --bind "$HOST" >"$LOG_FILE" 2>&1 &
PID=$!
echo "$PID" >"$PID_FILE"

sleep 0.5
if kill -0 "$PID" 2>/dev/null; then
  echo "Started RelayGrid demo (PID: $PID) -> http://${HOST}:${PORT}"
else
  rm -f "$PID_FILE"
  echo "Failed to start server. Check $LOG_FILE" >&2
  exit 1
fi
