#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$DIR/stop-oauth2-proxy.sh"
sleep 0.2
"$DIR/start-oauth2-proxy.sh"
