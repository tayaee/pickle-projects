#!/usr/bin/env bash
# Show the status of the Pickle Inbox receiver and probe its health endpoint.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${PICKLE_DATA_DIR:-$HOME/pickle-inbox}"
TOKEN_FILE="${PICKLE_TOKEN_FILE:-$HOME/.config/pickle-inbox/.token}"
PID_FILE="${PICKLE_PID_FILE:-$HOME/.config/pickle-inbox/.pid}"
PORT="${PORT:-8443}"
HOST="${HOST:-127.0.0.1}"
TAILSCALE_IP="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
LOG_FILE="$DATA_DIR/logs/server.log"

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

echo "Pickle Inbox receiver"
echo "  Local:   http://${HOST}:${PORT}"
if [[ -n "$TAILSCALE_IP" ]]; then
  echo "  Tailnet: http://${TAILSCALE_IP}:${PORT}"
fi
echo "  Inbox:   $(pretty_path "${PICKLE_INBOX_DIR:-$DATA_DIR/inbox}")"
if [[ -f "$TOKEN_FILE" ]]; then
  echo "  Token:   ****$(tr -d '\r\n' <"$TOKEN_FILE" | tail -c 4) (file $(pretty_path "$TOKEN_FILE"))"
elif [[ -n "${PICKLE_TOKEN:-}" ]]; then
  echo "  Token:   ****${PICKLE_TOKEN: -4} (environment variable PICKLE_TOKEN)"
else
  echo "  Token:   not configured"
fi

PID="$(cat "$PID_FILE" 2>/dev/null || true)"
if ! is_running "${PID:-}"; then
  # Fall back to the process itself when the PID file is missing or stale.
  PID="$(pgrep -f -x "python3 $DIR/receiver.py" | head -n 1 || true)"
fi
if is_running "${PID:-}"; then
  echo "  Process: running (PID $PID)"
else
  echo "  Process: stopped"
  exit 0
fi
if [[ -f "$LOG_FILE" ]]; then
  echo "  Log:     $(pretty_path "$LOG_FILE")"
fi

python3 - "$HOST" "$PORT" <<'PY'
import json
import sys
import urllib.error
import urllib.request

host, port = sys.argv[1], sys.argv[2]
try:
    with urllib.request.urlopen(f"http://{host}:{port}/health", timeout=3) as resp:
        print(f"  Health:  {resp.status} {json.dumps(json.load(resp))}")
except urllib.error.HTTPError as exc:
    print(f"  Health:  {exc.code} {exc.reason}")
except Exception as exc:  # noqa: BLE001 - report any connection failure plainly
    print(f"  Health:  unreachable ({type(exc).__name__})")
PY
