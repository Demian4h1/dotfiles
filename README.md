# Personal dotfiles

Chezmoi source for the hand-authored Arch/Hyprland/Caelestia overlay on this
machine. This is a curated configuration repo, not a full desktop installer.

## Managed here

- Shell handoff: `.bash_profile`, `.bashrc_custom`, `~/.config/fish`, `~/.config/environment.d`
- Hyprland Lua config: `~/.config/hypr`
- Caelestia user config, themes, preset, lock theme, and desktop tools:
  `~/.config/caelestia`
- Desktop tool implementations: `~/.local/share/caelestia/desktop-tools`
- Neovim: `~/.config/nvim` (including `lazy-lock.json`). The standalone private
  repo is https://github.com/Demian4h1/nvim; commit editor changes there first,
  then run `chezmoi add ~/.config/nvim` to refresh this backup copy.
- Terminal and prompt: `~/.config/foot`, `~/.config/starship.toml`
- User scripts: `~/.local/bin` (only the hand-written wrappers)
- Desktop integration: GTK/Qt/fontconfig/fuzzel/gammastep/MIME defaults,
  custom `.desktop` entries
- Git: `~/.gitconfig`

## Vendor-managed, intentionally not here

- Caelestia shell install: `/etc/xdg/quickshell/caelestia`,
  `~/.config/quickshell`, `~/.config/caelestia/shell-root`
- ML4W: `~/.mydotfiles`, `~/.config/bashrc`, `~/.config/waybar`,
  `~/.config/kitty`
- GTK 3/4, `qt6ct`, and `xsettingsd`: symlinks into ML4W or the generated
  Wallbash GTK theme; snapshots live in `~/Projects/desktop-dotfiles`
- `~/.local/share/caelestia/lock-theme-shell` — rebuilt by
  `desktop-lock-style apply`
- Browser profiles, wallpapers, caches, generated Caelestia state
  (`themes/current.json`, `themes/terminal.json`, `themes/bar.json`,
  `~/.local/state/caelestia`)

`~/Projects/desktop-dotfiles` is an older, broader snapshot of this desktop.
This repo is the live overlay; keep the snapshot as an archive or retire it once
this repo is verified.

## Bootstrap

```sh
sudo pacman -S --needed chezmoi git curl
git clone git@github.com:Demian4h1/dotfiles.git ~/dotfiles
chezmoi --source ~/dotfiles init
chezmoi --source ~/dotfiles apply
```

After the first apply, `~/.config/chezmoi/chezmoi.toml` points at `~/dotfiles`,
so plain `chezmoi` commands work.

Install packages from `packages/` (see `packages/README.md`), then:

```sh
~/dotfiles/scripts/install-delta.sh
```

## Daily use

```sh
chezmoi edit ~/.config/hypr/variables.lua
chezmoi diff
chezmoi apply
chezmoi cd          # open the source repo
```

Commit and push from `chezmoi cd`.

## Shell

Interactive bash sessions exec fish, so terminals and SSH logins agree even
though the passwd entry still uses bash. The login shell cannot be changed here
because `chsh` requires the account password. To finish the migration:

```sh
chsh -s /usr/bin/fish
```

Then log out and back in, and verify with `getent passwd "$USER"`.

`~/.config/environment.d/95-terminal.conf` pins `TERMINAL=foot`; the older
`90-dms.conf` still says kitty, and the later file wins.

## Night light

Gammastep uses the Wayland backend, 6500K during the day, and 3500K at night.
`~/.config/gammastep/config.ini` sets Ulaanbaatar's coordinates (47.90, 106.88)
with the manual location provider, so scheduling does not depend on GeoClue.
Hyprland starts it at login. Start it for the current session with:

```sh
systemctl --user start gammastep
```

`gammastep -p` prints the scheduled temperature without changing the display.

## Waybar

The live `~/.config/waybar` is a symlink into the ML4W tree. `assets/waybar`
is a full snapshot of that directory:

```sh
~/dotfiles/scripts/snapshot-waybar.sh   # refresh snapshot
~/dotfiles/scripts/restore-waybar.sh    # replace the symlink with a real dir
```

The restore script backs up the current directory before replacing it, so a
custom Waybar layout survives an ML4W update.

## Git diffs

`delta` is installed at `~/.local/bin/delta` and wired into `~/.gitconfig`.
Reinstall it on a new machine with `scripts/install-delta.sh`.

## Security

No tokens or passwords are stored here. `.gitconfig` uses the `gh` credential
helper. Keep this repository private.
