#!/usr/bin/env bash
# Stop the Pickle Inbox receiver.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="${PICKLE_PID_FILE:-$HOME/.config/pickle-inbox/.pid}"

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

# Collect the recorded PID plus any receiver process from this checkout,
# so an orphan that lost its PID file can still be stopped.
PIDS="$( { [[ -f "$PID_FILE" ]] && cat "$PID_FILE"; pgrep -f -x "python3 $DIR/receiver.py" || true; } | sort -u )"
rm -f "$PID_FILE"

RUNNING=()
while IFS= read -r PID; do
  [[ -n "$PID" ]] || continue
  is_running "$PID" && RUNNING+=("$PID")
done <<<"$PIDS"

if [[ ${#RUNNING[@]} -eq 0 ]]; then
  echo "Not running"
  exit 0
fi

for PID in "${RUNNING[@]}"; do
  kill "$PID" 2>/dev/null || true
done
for _ in $(seq 1 20); do
  ALIVE=0
  for PID in "${RUNNING[@]}"; do
    is_running "$PID" && ALIVE=1
  done
  [[ "$ALIVE" -eq 0 ]] && break
  sleep 0.1
done

for PID in "${RUNNING[@]}"; do
  if is_running "$PID"; then
    kill -9 "$PID" 2>/dev/null || true
    echo "Force-stopped (PID: $PID)"
  else
    echo "Stopped (PID: $PID)"
  fi
done
