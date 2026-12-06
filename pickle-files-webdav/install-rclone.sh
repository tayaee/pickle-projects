#!/usr/bin/env bash
# Install rclone if it is not already present.
set -euo pipefail

if command -v rclone >/dev/null 2>&1; then
  echo "rclone is already installed: $(rclone version --check 2>/dev/null | head -n 1 || rclone version 2>/dev/null | head -n 1)"
  exit 0
fi

# Try the official install script with sudo when possible.
if command -v curl >/dev/null 2>&1; then
  if command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
    echo "Installing rclone with the official install script (sudo)..."
    curl -fsSL https://rclone.org/install.sh | sudo bash
  else
    # Fallback: user-local install without sudo (binary -> ~/.local/bin)
    echo "Installing rclone to ~/.local/bin (no sudo)..."
    TMPDIR="$(mktemp -d)"
    trap 'rm -rf "$TMPDIR"' EXIT
    ARCH="$(uname -m)"
    case "$ARCH" in
      x86_64|amd64) RCLONE_ARCH="amd64" ;;
      aarch64|arm64) RCLONE_ARCH="arm64" ;;
      armv7l|arm*) RCLONE_ARCH="arm" ;;
      *) echo "Unsupported architecture: $ARCH" >&2; exit 1 ;;
    esac
    OS="$(uname -s | tr '[:upper:]' '[:lower:]')"
    URL="https://downloads.rclone.org/rclone-current-${OS}-${RCLONE_ARCH}.zip"
    echo "Downloading $URL..."
    curl -fsSL "$URL" -o "$TMPDIR/rclone.zip"
    if ! command -v unzip >/dev/null 2>&1; then
      echo "unzip is required for user-local install." >&2
      exit 1
    fi
    unzip -q "$TMPDIR/rclone.zip" -d "$TMPDIR"
    BIN="$(find "$TMPDIR" -type f -name rclone | head -n 1)"
    mkdir -p "$HOME/.local/bin"
    install -m 755 "$BIN" "$HOME/.local/bin/rclone"
    echo "Installed to $HOME/.local/bin/rclone"
    if ! echo "$PATH" | grep -q "$HOME/.local/bin"; then
      echo "Add to PATH: export PATH=\"\$HOME/.local/bin:\$PATH\""
    fi
  fi
else
  echo "curl is required to install rclone." >&2
  exit 1
fi

# Verify
if command -v rclone >/dev/null 2>&1; then
  echo "Installed: $(rclone version | head -n 1)"
elif [[ -x "$HOME/.local/bin/rclone" ]]; then
  echo "Installed: $($HOME/.local/bin/rclone version | head -n 1)"
  echo "Run with: ~/.local/bin/rclone  or add ~/.local/bin to PATH"
else
  echo "Installation finished but 'rclone' is not on PATH." >&2
  exit 1
fi
