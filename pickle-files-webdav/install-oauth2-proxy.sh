#!/usr/bin/env bash
# Install oauth2-proxy if not present.
set -euo pipefail

VERSION="${OAUTH2_PROXY_VERSION:-7.15.0}"
if command -v oauth2-proxy >/dev/null 2>&1; then
  echo "oauth2-proxy already installed: $(oauth2-proxy --version 2>&1 | head -n1)"
  exit 0
fi
if [[ -x "$HOME/.local/bin/oauth2-proxy" ]]; then
  echo "oauth2-proxy already installed at ~/.local/bin/oauth2-proxy ($("$HOME/.local/bin/oauth2-proxy" --version 2>&1 | head -n1))"
  exit 0
fi

ARCH="$(uname -m)"
case "$ARCH" in
  x86_64|amd64) ARC="amd64" ;;
  aarch64|arm64) ARC="arm64" ;;
  armv7l|arm*) ARC="armv6" ;;
  *) echo "Unsupported arch $ARCH" >&2; exit 1 ;;
esac
OS="$(uname -s | tr '[:upper:]' '[:lower:]')"
URL="https://github.com/oauth2-proxy/oauth2-proxy/releases/download/v${VERSION}/oauth2-proxy-v${VERSION}.${OS}-${ARC}.tar.gz"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
echo "Downloading $URL..."
curl -fsSL "$URL" -o "$TMP/oauth2-proxy.tar.gz"
tar -xzf "$TMP/oauth2-proxy.tar.gz" -C "$TMP"
BIN="$(find "$TMP" -type f -name "oauth2-proxy" | head -n1)"
if [[ -z "$BIN" ]]; then echo "Binary not found in archive" >&2; exit 1; fi
mkdir -p "$HOME/.local/bin"
install -m 755 "$BIN" "$HOME/.local/bin/oauth2-proxy"
echo "Installed to $HOME/.local/bin/oauth2-proxy"
"$HOME/.local/bin/oauth2-proxy" --version 2>&1 | head -n1
if ! echo "$PATH" | grep -q "$HOME/.local/bin"; then
  echo "Add to PATH: export PATH=\"\$HOME/.local/bin:\$PATH\""
fi
