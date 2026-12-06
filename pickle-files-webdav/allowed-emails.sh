#!/usr/bin/env bash
# Manage allowed Gmail list for Google SSO (oauth2-proxy).
# Usage:
#   ./allowed-emails.sh list
#   ./allowed-emails.sh add <email>
#   ./allowed-emails.sh del <email>
#   ./allowed-emails.sh check <email>
set -euo pipefail
FILE="${PICKLE_ALLOWED_EMAILS_FILE:-$HOME/.config/pickle-files-webdav/.allowed-emails}"
pretty_path() {
  case "$1" in "$HOME") printf '~';; "$HOME"/*) printf '~/%s' "${1#"$HOME"/}";; *) printf '%s' "$1";; esac
}
ensure() { mkdir -p "$(dirname "$FILE")"; touch "$FILE"; chmod 600 "$FILE"; }
list() {
  if [[ ! -f "$FILE" || ! -s "$FILE" ]]; then echo "No allowed emails (file $(pretty_path "$FILE") empty)."; return 0; fi
  echo "Allowed emails in $(pretty_path "$FILE"):"
  sort -u "$FILE" | sed 's/^/  - /'
}
add() {
  local email="${1:-}"; [[ -n "$email" ]] || { echo "Usage: $0 add <email>" >&2; exit 1; }
  email="$(printf '%s' "$email" | tr -d ' \r\n' | tr '[:upper:]' '[:lower:]')"
  [[ "$email" == *"@gmail.com" || "$email" == *"@googlemail.com" ]] || echo "Warning: not a gmail address" >&2
  ensure
  if grep -qi "^${email}$" "$FILE" 2>/dev/null; then echo "Already allowed: $email"; exit 0; fi
  printf '%s\n' "$email" >>"$FILE"; chmod 600 "$FILE"
  echo "Added $email. Restart oauth2-proxy with ./restart-oauth2-proxy.sh"
}
del() {
  local email="${1:-}"; [[ -n "$email" ]] || { echo "Usage: $0 del <email>" >&2; exit 1; }
  email="$(printf '%s' "$email" | tr -d ' \r\n' | tr '[:upper:]' '[:lower:]')"
  [[ -f "$FILE" ]] || { echo "No file" >&2; exit 1; }
  local tmp; tmp="$(mktemp)"; grep -vi "^${email}$" "$FILE" >"$tmp" || true; cat "$tmp" >"$FILE"; rm -f "$tmp"; chmod 600 "$FILE"
  echo "Removed $email. Restart oauth2-proxy."
}
check() {
  local email="${1:-}"; [[ -n "$email" ]] || { echo "Usage: $0 check <email>" >&2; exit 1; }
  email="$(printf '%s' "$email" | tr -d ' \r\n' | tr '[:upper:]' '[:lower:]')"
  if grep -qi "^${email}$" "$FILE" 2>/dev/null; then echo "ALLOWED: $email"; else echo "DENIED: $email (not in $(pretty_path "$FILE"))"; fi
}
case "${1:-list}" in list|ls) list;; add) add "${2:-}";; del|remove|rm) del "${2:-}";; check) check "${2:-}";; *) echo "Usage: $0 {list|add <email>|del <email>|check <email>}" >&2; exit 1;; esac
