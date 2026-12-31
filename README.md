# Personal dotfiles

Chezmoi source for my Arch Linux + Hyprland + Caelestia desktop. It is meant
for restoring my own setup on a new laptop or desktop, while still being a
curated overlay rather than a from-scratch Arch installer.

Repository: <https://github.com/Demian4h1/dotfiles>

## What is managed here

- Shell and terminal: `.bash_profile`, `.bashrc`, `.bashrc_custom`, `.zshrc`,
  `~/.config/fish`, `~/.config/environment.d`, `~/.config/foot`,
  `~/.config/kitty`, `~/.config/starship.toml`
- Hyprland Lua config: `~/.config/hypr`
- Caelestia: `~/.config/caelestia` (user config, Ember mode, lock theme,
  wallpaper picker, desktop tools, zsh prompt, `lockwall.jpg`)
- Caelestia desktop tools: `~/.local/share/caelestia/desktop-tools`
- Top bar: `~/.config/waybar` (HANCORE V2.9e based layout, managed directly)
- Launcher and desktop integration: `~/.config/sherlock`, custom desktop
  entries, GTK 2/3/4 overrides, Qtengine, Fuzzel, Gammastep, MIME defaults
- Login screen theme: `~/.config/sddm` (installed to `/usr/share/sddm/themes`)
- Utilities and look: `~/.config/btop`, `~/.config/fastfetch`, Firefox theme
  config, UI fonts (`Inter`, `Space Grotesk`), terminal colors
- Neovim: `~/.config/nvim` (including `lazy-lock.json`). The standalone repo is
  <https://github.com/Demian4h1/nvim>; commit editor changes there first, then
  run `chezmoi re-add ~/.config/nvim` to refresh this copy.
- User scripts: `~/.local/bin` and `~/.local/share/applications`
- Git: `~/.gitconfig` template

## Not stored in git

- Wallpapers (`~/Pictures/Wallpapers`) — copy these separately
- Browser profiles, project files, credentials, caches, and generated state
  under `~/.local/state/caelestia`
- The generated lock shell at `~/.local/share/caelestia/lock-theme-shell`
  (rebuild with `desktop-lock-style apply`)
- Extra fonts beyond the UI fonts, and personal documents/app data
- `~/Projects/desktop-dotfiles`, an older desktop snapshot kept as an archive

## Fresh machine install

Assumptions: a working Arch Linux installation with networking, `sudo` for the
user, and a graphical session will be started through SDDM. The script does not
partition disks or install the base system.

```sh
sudo pacman -S --needed git curl chezmoi
git clone https://github.com/Demian4h1/dotfiles.git ~/dotfiles
~/dotfiles/scripts/install.sh
```

`install.sh` does the following:

1. Installs the package manifest from `packages/` (official repos, then AUR via
   `yay`/`paru`; it bootstraps `yay` first if neither helper exists).
2. Installs the standalone Sherlock launcher binary.
3. Initializes Chezmoi with `~/dotfiles` as its source and applies the dotfiles.
4. Rebuilds the font cache and installs/enables the custom SDDM theme.

The package manifest is a snapshot of my machine and includes apps beyond the
visual setup. To restore only the appearance on an existing Arch desktop, use:

```sh
~/dotfiles/scripts/install.sh --config-only
```

Other flags: `--no-sddm`, `--no-sherlock`.

### First login

After rebooting and signing into Hyprland:

```sh
desktop-lock-style apply
```

This builds and selects the custom Caelestia lock layout. Copy wallpapers into
`~/Pictures/Wallpapers/Best/` (the picker falls back to
`~/Pictures/Wallpapers/`). Wallpapers are intentionally excluded from git.

If the top bar is not visible, start it once:

```sh
desktop-bar start
```

### Hardware note

The package list was generated from this machine and includes Intel GPU/CPU
packages (`intel-ucode`, `intel-media-driver`, `libva-intel-driver`,
`vulkan-intel`). On an AMD or NVIDIA machine, edit
`packages/pacman-repo-explicit.txt` before running the full install, or use
`--config-only` and install the matching drivers yourself.

### Manual config-only install

```sh
git clone https://github.com/Demian4h1/dotfiles.git ~/dotfiles
chezmoi --source ~/dotfiles init
chezmoi --source ~/dotfiles diff
chezmoi --source ~/dotfiles apply
```

## Updating this repo

After changing a live config file, bring the change back into the source:

```sh
chezmoi status
chezmoi re-add
chezmoi diff
chezmoi apply
git -C ~/dotfiles add -A
git -C ~/dotfiles commit -m "Update desktop config"
git -C ~/dotfiles push
```

`chezmoi re-add` updates managed files from their live versions in `$HOME`.
To edit from the source side instead:

```sh
chezmoi edit ~/.config/hypr/variables.lua
chezmoi diff
chezmoi apply
```

## Daily commands

```sh
chezmoi status
chezmoi diff
chezmoi re-add
chezmoi apply
```

## Shell

Interactive bash hands off to fish via `~/.bashrc_custom`, so terminals and SSH
logins agree even though the passwd entry may still use bash. Kitty uses the
self-contained zsh setup in `~/.config/caelestia/zsh` with `ZDOTDIR`. To make
fish the login shell:

```sh
chsh -s /usr/bin/fish
```

Then log out and back in, and verify with `getent passwd "$USER"`.

`~/.config/environment.d/95-terminal.conf` pins `TERMINAL=kitty`.

## Top bar and desktop tools

The top bar is started by `desktop-bar` from `hypr-user.lua`; its config lives
in `~/.config/waybar` and its implementation in
`~/.local/share/caelestia/desktop-tools/desktop_bar.py`.

```sh
desktop-bar start
desktop-bar stop
desktop-bar status
desktop-bar disable
desktop-bar enable
```

The full desktop-tools documentation is in
`~/.config/caelestia/desktop-tools/README.md` (tracked in this repo).

## Night light

Gammastep uses the Wayland backend, 6500K during the day, and 3500K at night,
with Ulaanbaatar coordinates in `~/.config/gammastep/config.ini`. Hyprland starts
it at login. Start it for the current session with:

```sh
systemctl --user start gammastep
```

`gammastep -p` prints the scheduled temperature without changing the display.

## Git diffs

`delta` is installed at `~/.local/bin/delta` and wired into `~/.gitconfig`.
Reinstall it on a new machine with:

```sh
~/dotfiles/scripts/install-delta.sh
```

## Security

No tokens or passwords are stored here. `.gitconfig` uses the `gh` credential
helper when available. Review `chezmoi diff` before applying this overlay to an
existing machine.
