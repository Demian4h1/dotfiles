#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo/packages"

if [ "$(id -u)" -eq 0 ]; then
    echo "Run this script as your normal user, not as root." >&2
    exit 1
fi

if ! command -v pacman >/dev/null 2>&1; then
    echo "This package manifest is for Arch Linux." >&2
    exit 1
fi

# Official repositories first.
sudo pacman -S --needed --noconfirm - < pacman-repo-explicit.txt

# Bootstrap an AUR helper on a clean Arch install.
if ! command -v yay >/dev/null 2>&1 && ! command -v paru >/dev/null 2>&1; then
    echo "No AUR helper found; building yay..."
    sudo pacman -S --needed --noconfirm base-devel git
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    git clone --depth 1 https://aur.archlinux.org/yay.git "$tmp/yay"
    (cd "$tmp/yay" && makepkg -si --noconfirm)
    rm -rf "$tmp"
    trap - EXIT
fi

if command -v yay >/dev/null 2>&1; then
    xargs -r yay -S --needed --noconfirm < pacman-aur.txt
elif command -v paru >/dev/null 2>&1; then
    xargs -r paru -S --needed --noconfirm < pacman-aur.txt
fi

if command -v flatpak >/dev/null 2>&1 && [ -s flatpak-apps.txt ]; then
    xargs -r -n1 flatpak install -y flathub < flatpak-apps.txt
fi

if command -v brew >/dev/null 2>&1 && [ -f Brewfile ]; then
    brew bundle install --file=Brewfile
fi

echo "Package manifest complete."
