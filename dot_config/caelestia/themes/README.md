# Flat top bar and desktop themes

The bar follows the reference image: 28px tall, flat and fully opaque, with
numbered workspaces at the left, a centered clock, and compact status text at
the right. The power button opens Caelestia's session menu. The launcher button
opens app search; right-clicking it or the clock opens quick settings.

Tiled windows have square corners, no shadows, subtle 1px borders, and no outer
gaps. The bar and menus use regular-weight Noto Sans; Foot uses CaskaydiaCove Nerd
Font Mono at 12pt. Theme changes preserve this layout and typography.

Foot uses a palette based on [Ashen](https://github.com/ficd0/ashen), with a neutral
charcoal background, silver text, and restrained red, amber, and teal accents.
The palette is stored in `terminal.json` and persists across all eight desktop
themes. Its ANSI colors and Fish startup sequences match, including selection
and cursor colors. The desktop palettes stay independent. Starship uses a minimal
Jetpack layout, with a red Berserk-inspired `𒉭` on the left and gray folder/Git
details on the right. A duration appears for commands taking at least three seconds.
The prompt marker uses the same red and weight as the startup `𒉭` beside `STRUGGLER`.
Open a new terminal to load its colors. The prompt updates at the next shell prompt.

Start it once from your Hyprland terminal:

```sh
desktop-bar start
```

It also starts at the next Hyprland login. Startup hides Caelestia's left bar and
decorative screen border permanently. Because `restoreCaelestiaBar` is `false` in
`bar.json`, the left bar does not return when Waybar stops or fails. Stopping the
top bar leaves the desktop without a bar until it is started again:

```sh
desktop-bar stop       # stop the top bar; Caelestia stays hidden
desktop-bar disable    # keep the top bar off at future logins
desktop-bar enable     # select the top bar again
desktop-bar status
```

## Theme picker

Click the palette icon or press **Super+Shift+T**. Right-clicking the palette icon
cycles to the next theme. **Desktop Themes** is also searchable in the app launcher.

Press **Super+Alt+W** to choose a wallpaper from `~/Pictures/Wallpapers/`, including
its subfolders. Type to search, Enter applies it, and Esc closes the picker.
This shortcut changes only the wallpaper and preserves the current colors.
The same picker is available with `desktop-theme --pick-wallpaper`.

| ID | Theme | Colors |
| --- | --- | --- |
| graphite-teal | Graphite + Teal | Charcoal and muted teal |
| cyberpunk | Cyberpunk | Neon yellow, cyan, and magenta |
| mocha | Catppuccin Mocha | Warm charcoal and lavender |
| tokyo-night | Tokyo Night | Midnight blue and violet |
| nord | Nord | Cool gray and polar blue |
| gruvbox | Gruvbox | Warm charcoal and amber |
| rose-pine | Rosé Pine | Inky violet and soft rose |
| ashen | Ashen | Neutral charcoal, silver, and muted ember red |

Ashen coordinates the bar, menus, window borders, lock screen, GTK/Qt, and editor
colors while preserving the current wallpaper. The compact system icon shows
CPU/RAM/swap details on hover and opens btop when clicked.

```sh
desktop-theme --list
desktop-theme --current
desktop-theme --set tokyo-night
desktop-theme --set cyberpunk
desktop-theme --next
```

Profiles coordinate Waybar, Caelestia panels and notifications, Rofi, Fuzzel,
Foot, GTK, Qtengine, Neovim, Zen's browser chrome, and Hyprland window accents.
The seven wallpaper themes select matching images from `~/Pictures/Wallpapers/DesktopThemes/`.
Ashen is a palette-only profile and keeps the selected wallpaper.
The wallpaper changes without regenerating the authored palette. Existing Foot, GTK/Qt, Zen, and Neovim
windows may need reopening/restarting to load changed styles. Neovim reads the
current Caelestia palette through its existing appearance module.

The current pack contains **21 wallpapers, three per theme**, installed from
the locally cached [HyDE theme collections](https://github.com/HyDE-Project/hyde-themes).
Original files and resolutions are preserved, ranging from 1920×1080 to 9600×5400.
They live in `~/Pictures/Wallpapers/DesktopThemes/HyDE/<theme>/`.
The pack's `collection.json` records source URLs, revisions, dimensions, hashes,
and the default image for every theme. Open `wallpapers.html` beside this README
to browse all 21 images, or use Caelestia's existing wallpaper picker.

| Theme | Wallpapers |
| --- | --- |
| Graphite + Teal | NieR 2B (default), Chainsaw Man sketch, Rocket |
| Cyberpunk | David (default), Lucy, Lucy and Rebecca |
| Catppuccin Mocha | Black hole (default), Apex Octane, Cat leaves |
| Tokyo Night | Neon street (default), Tokyo isometric, Lofi café |
| Nord | Wolf cave (default), Underwater, Forest |
| Gruvbox | Flaming skull (default), Future town, Night moon |
| Rosé Pine | Mountain dragons (default), Burning cherry, Ferris wheel |

The seven earlier generated wallpapers remain in `DesktopThemes/` with their
original `prompts.json`; your personal photo wallpapers also remain available.

Keep the current wallpaper when changing colors, or select your own image:

```sh
desktop-theme --set cyberpunk --keep-wallpaper
desktop-theme --set mocha --wallpaper ~/Pictures/Wallpapers/hot-le-sserafim-3840x2160-21955.jpg
```

Your original photos remain available in Caelestia's wallpaper picker. The image
override applies only to that invocation; it does not overwrite the profile.

The profiles adapt Caelestia's bundled palettes with classic dark backgrounds
and accents, inspired by the [HyDE theme gallery](https://hydeproject.pages.dev/en/theming/gallery/).
Their layout and fonts stay consistent across palettes. The included `preview.png` / `preview.svg`
shows palette samples; it is not a capture of the running desktop.

Use this picker to apply coordinated profiles. A separate Caelestia scheme change
can regenerate some application colors; selecting a profile here restores its
coordinated colors. Reapplying the saved Graphite + Teal preset also selects the
Graphite + Teal profile while preserving your selected wallpaper.

## Configuration

- `~/.config/waybar/config.jsonc` and `style.css` contain the live layout.
- `clean-colors.css` is generated from the selected profile.
- `profiles/*.json` contain palettes and wallpaper paths; `templates/` contains the menu/browser styles.
- `bar.json` controls autostart. `restoreCaelestiaBar` is `false`, so Caelestia's
  built-in left bar stays hidden even when Waybar stops or fails. Set it to `true`
  to restore the fallback. `fallback-bar.json` retains the previous bar geometry
  for recovery after restoring Git snapshots. Runtime state is in `~/.local/state/caelestia/topbar/`.
- `~/.config/caelestia/desktop-tools/theme-bindings.lua` contains the picker shortcut.

The installed Waybar 0.15 sends legacy workspace dispatch commands
([upstream source](https://github.com/Alexays/Waybar/blob/0.15.0/src/modules/hyprland/workspace.cpp#L62)).
This Hyprland uses Lua dispatches, so numbered buttons call `desktop-workspace`
and receive updates from one event subscriber. Small `tail` readers feed changed
workspace states into Waybar's supported custom modules. Highlights track the
focused monitor; occupied workspaces on other monitors remain visible. The normal
Super+number keyboard bindings continue to work.

## Validation and recovery

All seven profiles passed the installed GTK CSS, Foot, Fuzzel, Rofi, and Lua parsers.
Hyprland's native verifier accepted the startup hook and shortcut. Twenty-five tests
cover handoff/fallback, process ownership, transactional writes, menu cancellation,
Lua workspace controls, and wallpaper switching/rollback. The agent cannot connect to the running compositor,
so actual Waybar placement and hardware modules need a live desktop check.
Layer readiness follows the configured bar name (`clean-desktop`), which Waybar
uses as its layer namespace. A timed-out check saves `last-layers.json` with the
runtime logs for diagnosis.

```sh
python3 ~/.local/share/caelestia/desktop-tools/tests/test_theme_bar.py
```

Undo this entire top-bar/theme change:

```sh
python3 ~/.config/caelestia/presets/graphite-teal/restore-topbar.py --dry-run
python3 ~/.config/caelestia/presets/graphite-teal/restore-topbar.py
hyprctl reload
```

That restores the touched desktop files from the recorded pre-change backup.
The Git repository remains available. Run `desktop-snapshot` and commit after
making further desktop changes.
