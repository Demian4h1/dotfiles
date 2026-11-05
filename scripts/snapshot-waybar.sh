#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
src="${XDG_CONFIG_HOME:-$HOME/.config}/waybar"
dst="$repo/assets/waybar"

if [ ! -d "$src" ]; then
    echo "Waybar config not found: $src" >&2
    exit 1
fi

rm -rf "$dst"
mkdir -p "$dst"
cp -aL "$src"/. "$dst"/
echo "Snapshotted $src -> $dst"
