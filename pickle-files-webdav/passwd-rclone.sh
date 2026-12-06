#!/usr/bin/env bash
# Manage Pickle Inbox WebDAV users (htpasswd).
# Usage:
#   ./passwd-rclone.sh list
#   ./passwd-rclone.sh add <user> [pass]     # pass omitted -> prompt (hidden)
#   ./passwd-rclone.sh set <user> [pass]     # alias for add
#   ./passwd-rclone.sh del <user>
#   ./passwd-rclone.sh remove <user>
set -euo pipefail

HTPASSWD_FILE="${PICKLE_HTPASSWD_FILE:-$HOME/.config/pickle-files-webdav/.htpasswd}"

pretty_path() {
  case "$1" in
    "$HOME") printf '~' ;;
    "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;;
    *) printf '%s' "$1" ;;
  esac
}

# Generate a hash for htpasswd. rclone supports MD5 ($apr1$), SHA1 ({SHA}), BCrypt ($2y$/$2b$).
# Prefer htpasswd -B, then Python crypt (warning suppressed), then openssl apr1.
hash_password() {
  local pass="$1" hash
  if command -v htpasswd >/dev/null 2>&1; then
    hash="$(htpasswd -nbB -C 12 _ "$pass" 2>/dev/null | cut -d: -f2- || true)"
    if [[ -n "$hash" ]]; then
      printf '%s' "$hash"
      return 0
    fi
  fi
  if python3 -W ignore::DeprecationWarning -c "import crypt" >/dev/null 2>&1; then
    hash="$(python3 -W ignore::DeprecationWarning - "$pass" <<'PY'
import crypt, sys
pw = sys.argv[1]
try:
    print(crypt.crypt(pw, crypt.mksalt(crypt.METHOD_BLOWFISH)))
except Exception:
    sys.exit(1)
PY
)"
    if [[ -n "$hash" && "$hash" == \$2* ]]; then
      printf '%s' "$hash"
      return 0
    fi
  fi
  if command -v openssl >/dev/null 2>&1; then
    # openssl apr1 is always supported by rclone (MD5)
    hash="$(openssl passwd -apr1 -stdin <<<"$pass" 2>/dev/null || openssl passwd -apr1 "$pass" 2>/dev/null || true)"
    if [[ -n "$hash" ]]; then
      printf '%s' "$hash"
      return 0
    fi
  fi
  echo "Failed to hash password (need python3 crypt or openssl)." >&2
  return 1
}

ensure_htpasswd_dir() {
  mkdir -p "$(dirname "$HTPASSWD_FILE")"
  touch "$HTPASSWD_FILE"
  chmod 600 "$HTPASSWD_FILE"
}

list_users() {
  if [[ ! -f "$HTPASSWD_FILE" || ! -s "$HTPASSWD_FILE" ]]; then
    echo "No users (file $(pretty_path "$HTPASSWD_FILE") empty or missing)."
    return 0
  fi
  echo "Users in $(pretty_path "$HTPASSWD_FILE"):"
  cut -d: -f1 "$HTPASSWD_FILE" | sed 's/^/  - /'
}

add_user() {
  local user="$1" pass="${2:-}"
  if [[ -z "$user" || "$user" == *:* ]]; then
    echo "Invalid user (must not contain ':')." >&2
    exit 1
  fi
  if [[ -z "$pass" ]]; then
    read -rs -p "Password for $user: " pass; echo
    if [[ -z "$pass" ]]; then
      echo "Password cannot be empty." >&2
      exit 1
    fi
    read -rs -p "Repeat password: " pass2; echo
    if [[ "$pass" != "$pass2" ]]; then
      echo "Passwords do not match." >&2
      exit 1
    fi
  fi
  ensure_htpasswd_dir
  local hash
  hash="$(hash_password "$pass")"
  # Remove existing entry then append (atomic via tmp)
  local tmp
  tmp="$(mktemp)"
  grep -v "^${user}:" "$HTPASSWD_FILE" 2>/dev/null >"$tmp" || true
  printf '%s:%s\n' "$user" "$hash" >>"$tmp"
  cat "$tmp" >"$HTPASSWD_FILE"
  rm -f "$tmp"
  chmod 600 "$HTPASSWD_FILE"
  echo "User '$user' added/updated in $(pretty_path "$HTPASSWD_FILE"). Restart with ./restart-rclone.sh"
}

del_user() {
  local user="$1"
  if [[ ! -f "$HTPASSWD_FILE" ]]; then
    echo "No htpasswd file: $(pretty_path "$HTPASSWD_FILE")" >&2
    exit 1
  fi
  if ! grep -q "^${user}:" "$HTPASSWD_FILE" 2>/dev/null; then
    echo "User '$user' not found." >&2
    exit 1
  fi
  local tmp
  tmp="$(mktemp)"
  grep -v "^${user}:" "$HTPASSWD_FILE" >"$tmp" || true
  cat "$tmp" >"$HTPASSWD_FILE"
  rm -f "$tmp"
  chmod 600 "$HTPASSWD_FILE"
  echo "User '$user' removed. Restart with ./restart-rclone.sh"
}

cmd="${1:-list}"
case "$cmd" in
  list|ls) list_users ;;
  add|set) add_user "${2:-}" "${3:-}" ;;
  del|delete|remove|rm) del_user "${2:-}" ;;
  *) echo "Usage: $0 {list|add <user> [pass]|del <user>}" >&2; exit 1 ;;
esac
