# Package manifest

Snapshot of explicit packages from this machine, refreshed 2027-01-01.
These are a personal snapshot, not all are required for the visual setup.

## Files

- `pacman-repo-explicit.txt` — official Arch repositories
- `pacman-aur.txt` — AUR/foreign packages, including the Caelestia packages
- `pacman-all-explicit.txt` — combined reference list
- `flatpak-apps.txt`, `Brewfile`, `npm-globals.txt`, `pipx-tools.txt` — other
  package managers (optional, mostly empty or machine-specific)

## Restore

The easiest path is the bootstrap script, which installs the official packages,
bootstraps `yay` if needed, and then installs the AUR list:

```sh
~/dotfiles/scripts/bootstrap-packages.sh
```

Manual equivalent:

```sh
sudo pacman -S --needed - < pacman-repo-explicit.txt

# AUR (choose one; bootstrap yay first if it is missing)
yay -S --needed - < pacman-aur.txt
paru -S --needed - < pacman-aur.txt

# Optional extras
xargs -r -n1 flatpak install -y flathub < flatpak-apps.txt
brew bundle install --file=Brewfile
xargs -r npm install -g < npm-globals.txt
xargs -r pipx install < pipx-tools.txt
```

## Hardware note

The list includes packages from the machine it was captured on (Intel CPU/GPU
packages, laptop utilities, etc.). Review the list before a full restore on
different hardware, especially `intel-ucode`, `intel-media-driver`,
`libva-intel-driver`, and `vulkan-intel`.

## Standalone tools not in the package lists

- `chezmoi` — installed via pacman in the bootstrap instructions
- `delta` — installed by `scripts/install-delta.sh`
- `sherlock` — installed from its official release by
  `scripts/install-sherlock.sh` (v0.1.14-3 at the time of writing)
- `gh` — standalone binary in `~/.local/bin`; install `github-cli` or keep the
  binary and adjust the credential helper path in `.gitconfig` if it moves
- `ghostty` — not installed; `foot` remains available as a fallback terminal

## Notes

- `pacman-all-explicit.txt` is only a combined reference; the split files are
  what the bootstrap script uses.
- The previous split included some foreign/Chaotic packages in the repo list.
  The refreshed lists put only official-repo packages in the repo file; `yay`
  resolves the rest from the AUR.
- The package manifest includes apps unrelated to the look (virtualization,
  networking tools, office apps, etc.). Use `scripts/install.sh --config-only`
  if you only want the desktop configuration.
