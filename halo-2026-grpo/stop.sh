#!/usr/bin/env bash
# Stop the local dashboard started by ./start.sh.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$DIR/.dashboard.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "Not running (no pid file)"
  exit 0
fi

PID="$(cat "$PID_FILE")"
if ! kill -0 "$PID" 2>/dev/null; then
  rm -f "$PID_FILE"
  echo "Not running (removed stale pid file: $PID)"
  exit 0
fi

kill "$PID" 2>/dev/null || true
for _ in $(seq 1 25); do
  if ! kill -0 "$PID" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "Stopped (PID: $PID)"
    exit 0
  fi
  sleep 0.2
done

kill -9 "$PID" 2>/dev/null || true
rm -f "$PID_FILE"
echo "Force-stopped (PID: $PID)"
