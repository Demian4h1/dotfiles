#!/usr/bin/env bash
set -euo pipefail

version="${DELTA_VERSION:-0.20.1}"
arch="$(uname -m)"

case "$arch" in
    x86_64) target="x86_64-unknown-linux-musl" ;;
    aarch64) target="aarch64-unknown-linux-gnu" ;;
    *) echo "unsupported architecture: $arch" >&2; exit 1 ;;
esac

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

url="https://github.com/dandavison/delta/releases/download/${version}/delta-${version}-${target}.tar.gz"
curl -fsSL "$url" -o "$tmp/delta.tar.gz"
tar -xzf "$tmp/delta.tar.gz" -C "$tmp"
install -Dm755 "$tmp/delta-${version}-${target}/delta" "$HOME/.local/bin/delta"
"$HOME/.local/bin/delta" --version
