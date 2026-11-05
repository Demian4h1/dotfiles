#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../packages"

if command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --needed - < pacman-repo-explicit.txt
fi

if command -v yay >/dev/null 2>&1; then
    xargs -r yay -S --needed < pacman-aur.txt
elif command -v paru >/dev/null 2>&1; then
    xargs -r paru -S --needed < pacman-aur.txt
fi

if command -v flatpak >/dev/null 2>&1 && [ -s flatpak-apps.txt ]; then
    xargs -r -n1 flatpak install -y flathub < flatpak-apps.txt
fi

if command -v brew >/dev/null 2>&1 && [ -f Brewfile ]; then
    brew bundle install --file=Brewfile
fi
