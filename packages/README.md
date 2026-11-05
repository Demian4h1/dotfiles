# Package manifest

Generated from this machine on 2026-11-05. These are snapshots, not a promise
that every package is required.

## Restore

```sh
# Arch repositories
sudo pacman -S --needed - < pacman-repo-explicit.txt

# AUR (choose one)
yay -S --needed - < pacman-aur.txt
paru -S --needed - < pacman-aur.txt

# Flatpak (none currently installed)
xargs -r -n1 flatpak install -y flathub < flatpak-apps.txt

# Homebrew
brew bundle install --file=Brewfile

# npm and pipx globals
xargs -r npm install -g < npm-globals.txt
xargs -r pipx install < pipx-tools.txt
```

`pacman-all-explicit.txt` is the combined explicit list for reference; the split
files are what the bootstrap script uses.

## Homebrew / ripgrep note

`brew bundle dump` records `opencode-v2` and the VSCode integration. The running
OpenCode service is the Homebrew `opencode-v2` build, and that formula depends on
Homebrew's `ripgrep`. The system also has `ripgrep` from pacman, so `rg` can
resolve differently depending on PATH.

Do not remove Homebrew's `ripgrep` unless you replace `opencode-v2` with the
system `opencode` service first. The current setup intentionally keeps both.
Interactive fish uses the system `rg`; the OpenCode service keeps its Homebrew
dependency.

The `vscode` entry in `Brewfile` is the Caelestia VSCode integration and is
optional.

## Standalone tools not in the package lists

- `chezmoi` — installed at `~/.local/bin/chezmoi` by the official installer;
  `sudo pacman -S chezmoi` is the simpler restore path.
- `delta` — installed at `~/.local/bin/delta`; restore with
  `scripts/install-delta.sh`.
- `gh` — currently the standalone binary at `~/.local/bin/gh`, not the pacman
  `github-cli` package. Install `github-cli` or keep the standalone binary, and
  adjust the credential-helper path in `.gitconfig` if it moves.
- `ghostty` — not installed; `foot` remains the desktop default.
