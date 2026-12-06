#!/usr/bin/env bash
set -euo pipefail
PID_FILE="${PICKLE_OAUTH2_PROXY_PID_FILE:-$HOME/.config/pickle-files-webdav/.oauth2-proxy.pid}"
OAUTH2_PROXY_PORT="${OAUTH2_PROXY_PORT:-4180}"
is_running() { local pid="${1:-}" s; [[ -n "$pid" ]] || return 1; kill -0 "$pid" 2>/dev/null || return 1; if [[ -r "/proc/$pid/stat" ]]; then s="$(<"/proc/$pid/stat")"; s="${s#*) }"; s="${s%% *}"; [[ "$s" == "Z" ]] && return 1; fi; return 0; }
PIDS="$( { [[ -f "$PID_FILE" ]] && cat "$PID_FILE"; pgrep -f "oauth2-proxy.*--http-address.*${OAUTH2_PROXY_PORT}" || true; } | sort -u )"
rm -f "$PID_FILE"
RUNNING=()
while IFS= read -r PID; do [[ -n "$PID" ]] || continue; is_running "$PID" && RUNNING+=("$PID"); done <<<"$PIDS"
if [[ ${#RUNNING[@]} -eq 0 ]]; then echo "Not running"; exit 0; fi
for PID in "${RUNNING[@]}"; do kill "$PID" 2>/dev/null || true; done
for _ in $(seq 1 20); do ALIVE=0; for PID in "${RUNNING[@]}"; do is_running "$PID" && ALIVE=1; done; [[ "$ALIVE" -eq 0 ]] && break; sleep 0.1; done
for PID in "${RUNNING[@]}"; do if is_running "$PID"; then kill -9 "$PID" 2>/dev/null || true; echo "Force-stopped (PID: $PID)"; else echo "Stopped (PID: $PID)"; fi; done
