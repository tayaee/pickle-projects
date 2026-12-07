#!/usr/bin/env bash
# Start the local dataset and reward dashboard.
#
#   ./start.sh              # http://127.0.0.1:4112
#   PORT=4200 ./start.sh    # another port
#
# Nothing is trained and nothing leaves the machine: the page reads ./data and runs the
# reward probes from src/eval_local.py.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

PORT="${PORT:-4112}"
HOST="${HOST:-127.0.0.1}"
PID_FILE="$DIR/.dashboard.pid"
LOG_FILE="$DIR/.dashboard.log"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is required (3.9 or newer)." >&2
  exit 1
fi

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "Already running (PID: $PID) -> http://${HOST}:${PORT}"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

if [[ ! -d "$DIR/data" ]]; then
  echo "No ./data yet. Building the default datasets first..."
  python3 src/build_dataset.py --family all
fi

nohup python3 src/dashboard.py --host "$HOST" --port "$PORT" >"$LOG_FILE" 2>&1 &
PID=$!
echo "$PID" >"$PID_FILE"

for _ in $(seq 1 30); do
  if curl -fsS "http://${HOST}:${PORT}/healthz" >/dev/null 2>&1; then
    echo "Started dashboard (PID: $PID) -> http://${HOST}:${PORT}"
    exit 0
  fi
  if ! kill -0 "$PID" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "Dashboard exited during startup. Last lines of $LOG_FILE:" >&2
    tail -n 20 "$LOG_FILE" >&2 || true
    exit 1
  fi
  sleep 0.2
done

echo "Started (PID: $PID) but /healthz did not answer yet; check $LOG_FILE" >&2
exit 1
