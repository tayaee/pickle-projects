#!/usr/bin/env bash
# Restart the Pickle Inbox receiver.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"$DIR/stop.sh"
sleep 0.2
"$DIR/start.sh"
