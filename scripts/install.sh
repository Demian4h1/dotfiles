#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: scripts/install.sh [--packages]

Apply this Chezmoi source to the current user.

  --packages   Install the package manifest before applying the dotfiles.
  -h, --help   Show this help.

Run this as your normal user, not with sudo or as root.
EOF
}

with_packages=0
for arg in "$@"; do
    case "$arg" in
        --packages) with_packages=1 ;;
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

repo="$(cd "$(dirname "$0")/.." && pwd)"

if ! command -v chezmoi >/dev/null 2>&1; then
    if command -v pacman >/dev/null 2>&1; then
        echo "Installing chezmoi..."
        sudo pacman -S --needed chezmoi
    else
        echo "chezmoi is required: https://www.chezmoi.io/install/" >&2
        exit 1
    fi
fi

if [ "$with_packages" -eq 1 ]; then
    "$repo/scripts/bootstrap-packages.sh"
fi

chezmoi --source "$repo" init
chezmoi --source "$repo" apply

echo
echo "Dotfiles applied from $repo."
echo "Log out and sign back into Hyprland to pick up session changes."
