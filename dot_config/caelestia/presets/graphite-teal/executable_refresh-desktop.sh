#!/bin/sh
set -eu
hyprctl reload
gsettings set org.gnome.desktop.interface font-name 'Noto Sans 10'
gsettings set org.gnome.desktop.interface monospace-font-name 'JetBrainsMono Nerd Font 11'
gsettings set org.gnome.desktop.interface icon-theme 'Papirus-Dark'
printf '%s\n' 'Desktop settings refreshed. Restart Zen and Neovim to load their appearance changes.'
