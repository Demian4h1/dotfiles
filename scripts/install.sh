#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: scripts/install.sh [OPTIONS]

Restore this desktop on Arch Linux. By default this installs the package
manifest, the Sherlock launcher, applies the Chezmoi dotfiles, and installs
the custom SDDM login theme.

Options:
  --config-only   Skip package installation and only apply the dotfiles.
  --no-sddm       Do not install or enable the custom SDDM theme.
  --no-sherlock   Do not install the Sherlock launcher binary.
  -h, --help      Show this help.

Run as your normal user, not with sudo or as root.
EOF
}

with_packages=1
with_sddm=1
with_sherlock=1
for arg in "$@"; do
    case "$arg" in
        --config-only) with_packages=0 ;;
        --no-sddm) with_sddm=0 ;;
        --no-sherlock) with_sherlock=0 ;;
        -h|--help) usage; exit 0 ;;
        *)
            echo "Unknown option: $arg" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [ "$(id -u)" -eq 0 ]; then
    echo "Do not run this script as root; run it as your normal user." >&2
    exit 1
fi

if ! command -v pacman >/dev/null 2>&1; then
    echo "This installer is for Arch Linux (pacman was not found)." >&2
    exit 1
fi

repo="$(cd "$(dirname "$0")/.." && pwd)"

# Basic bootstrap tools needed before anything else.
missing=()
for tool in git curl chezmoi; do
    command -v "$tool" >/dev/null 2>&1 || missing+=("$tool")
done
if [ "${#missing[@]}" -gt 0 ]; then
    echo "Installing prerequisites: ${missing[*]}"
    sudo pacman -S --needed --noconfirm git curl chezmoi
fi

if [ "$with_packages" -eq 1 ]; then
    "$repo/scripts/bootstrap-packages.sh"
fi

if [ "$with_sherlock" -eq 1 ]; then
    "$repo/scripts/install-sherlock.sh"
fi

echo "Applying dotfiles..."
chezmoi --source "$repo" init
chezmoi --source "$repo" apply

# Register fonts restored by Chezmoi.
if command -v fc-cache >/dev/null 2>&1; then
    fc-cache -f "$HOME/.local/share/fonts" >/dev/null 2>&1 || true
fi

if [ "$with_sddm" -eq 1 ]; then
    if command -v sddm-greeter-qt6 >/dev/null 2>&1; then
        if [ -f "$HOME/.config/sddm/install-theme.py" ]; then
            echo "Installing the Caelestia Minimal SDDM theme..."
            sudo python3 "$HOME/.config/sddm/install-theme.py"
        fi
        if ! systemctl is-enabled --quiet sddm.service 2>/dev/null; then
            echo "Enabling SDDM..."
            sudo systemctl enable sddm.service
        fi
    else
        echo "SDDM greeter not found; skipping login theme (install sddm)."
    fi
fi

cat <<'EOF'

Dotfiles applied.

Next steps:
  1. Reboot and sign in to the Hyprland session.
  2. On first login run:  desktop-lock-style apply
  3. Copy wallpapers to ~/Pictures/Wallpapers (they are not stored in git).
  4. Open a new terminal to load the Ember palette and prompt.
EOF
