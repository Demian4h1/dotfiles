#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
src="$repo/assets/waybar"
dst="${XDG_CONFIG_HOME:-$HOME/.config}/waybar"

if [ ! -d "$src" ]; then
    echo "Snapshot not found: $src" >&2
    exit 1
fi

if [ -e "$dst" ] || [ -L "$dst" ]; then
    backup="${dst}.bak.$(date +%Y%m%d-%H%M%S)"
    mv "$dst" "$backup"
    echo "Backed up existing $dst -> $backup"
fi

mkdir -p "$dst"
cp -a "$src"/. "$dst"/
echo "Restored $src -> $dst"
