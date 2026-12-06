#!/usr/bin/env bash
# Install Tailscale if it is not already present.
set -euo pipefail

if command -v tailscale >/dev/null 2>&1; then
  echo "Tailscale is already installed: $(tailscale version 2>/dev/null | head -n 1)"
  exit 0
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "curl is required to install Tailscale." >&2
  exit 1
fi

echo "Installing Tailscale with the official install script..."
curl -fsSL https://tailscale.com/install.sh | sh

if ! command -v tailscale >/dev/null 2>&1; then
  echo "Installation finished but 'tailscale' is not on PATH." >&2
  exit 1
fi

echo "Installed: $(tailscale version | head -n 1)"
echo "Next step: sudo tailscale up   # authenticate this machine"
