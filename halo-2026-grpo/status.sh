#!/usr/bin/env bash
# Report whether the dashboard is running, plus a one-line dataset summary.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-4112}"
HOST="${HOST:-127.0.0.1}"
PID_FILE="$DIR/.dashboard.pid"

status=0

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "Dashboard: running (PID: $PID) -> http://${HOST}:${PORT}"
  else
    echo "Dashboard: not running (stale pid file: $PID)"
    status=1
  fi
else
  echo "Dashboard: not running"
  status=1
fi

if command -v curl >/dev/null 2>&1; then
  if curl -fsS "http://${HOST}:${PORT}/healthz" >/dev/null 2>&1; then
    echo "Health: ok"
  else
    echo "Health: no answer on http://${HOST}:${PORT}/healthz"
    status=1
  fi
fi

echo "Data:"
if [[ -d "$DIR/data" ]]; then
  python3 src/eval_local.py --mode summary || status=1
else
  echo "  no ./data yet (run python3 src/build_dataset.py)"
  status=1
fi

exit "$status"
