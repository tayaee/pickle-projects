#!/usr/bin/env bash
# Restart the Pickle Inbox WebDAV (rclone).
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8443}"

"$DIR/stop-rclone.sh"
sleep 0.2
"$DIR/start-rclone.sh"

echo
echo "Tips:"
echo "  Add/update a WebDAV user:  ./passwd-rclone.sh add <user>"
echo "  Health check:             ./status-rclone.sh"
echo "  Auth probe:               curl -u <user>:<password> http://127.0.0.1:${PORT}/ -o /dev/null -w '%{http_code}\\n'"
