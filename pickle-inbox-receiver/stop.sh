#!/usr/bin/env bash
# Stop the Pickle Inbox receiver.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$DIR/.pid"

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

if [[ ! -f "$PID_FILE" ]]; then
  echo "Not running (no PID file)"
  exit 0
fi

PID="$(cat "$PID_FILE" 2>/dev/null || true)"
rm -f "$PID_FILE"

if ! is_running "${PID:-}"; then
  echo "Not running (stale PID file removed)"
  exit 0
fi

kill "$PID" 2>/dev/null || true
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  if ! is_running "$PID"; then
    break
  fi
  sleep 0.1
done

if is_running "$PID"; then
  kill -9 "$PID" 2>/dev/null || true
  echo "Force-stopped (PID: $PID)"
else
  echo "Stopped (PID: $PID)"
fi
