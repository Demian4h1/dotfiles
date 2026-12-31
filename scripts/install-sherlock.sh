#!/usr/bin/env bash
set -euo pipefail

version="${SHERLOCK_VERSION:-v0.1.14-3}"
arch="$(uname -m)"

case "$arch" in
    x86_64) asset_arch="x86_64" ;;
    *) echo "Unsupported architecture for the Sherlock binary: $arch" >&2; exit 1 ;;
esac

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

url="https://github.com/Skxxtz/sherlock/releases/download/${version}/sherlock-${version}-bin-linux-${asset_arch}.tar.gz"
curl -fsSL "$url" -o "$tmp/sherlock.tar.gz"
tar -xzf "$tmp/sherlock.tar.gz" -C "$tmp"
install -Dm755 "$tmp/sherlock" "$HOME/.local/bin/sherlock"
if [ -f "$tmp/LICENSE" ]; then
    install -Dm644 "$tmp/LICENSE" "$HOME/.local/share/sherlock/LICENSE"
fi
"$HOME/.local/bin/sherlock" --version | head -n 1
