#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-4102}"
HOST="${HOST:-127.0.0.1}"
PID_FILE="$DIR/.demo.pid"

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "Running (PID: $PID) -> http://${HOST}:${PORT}"
    exit 0
  fi
  echo "Not running (stale PID file: $PID)"
  exit 1
fi

echo "Not running"
exit 1
