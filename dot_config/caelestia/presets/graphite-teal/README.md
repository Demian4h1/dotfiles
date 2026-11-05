# Graphite + Teal

A minimal appearance preset for the current Caelestia installation:

- Neutral charcoal surfaces and muted teal focus accents.
- Flat 28px Waybar at the top: numbered workspaces, centered clock, compact CPU/RAM,
  sound/network/battery controls, US/MN indicator, theme picker, tray, and power.
  Caelestia's left bar is permanently hidden; Waybar is the only bar.
- Window titles and window icons stay out of the bar.
- App icons removed from workspace indicators.
- Compact Super launcher: 440px result list, five rows, smaller icons, and smaller wallpaper previews.
- Dashboard opens on demand; its weather and performance sections are hidden.
- Opaque app windows and Foot terminal; 10px corners, thin borders, smaller margins,
  subtle shadows, reduced blur, and shorter animations.
- Matching GTK, Qt, Neovim, and terminal colors, plus a Zen browser stylesheet.
- Noto Sans UI fonts and Papirus-Dark app icons; JetBrains Mono remains the monospace face.
- Compact, collapsed notification previews with existing expiry behavior.
- `Super+B` opens Zen Browser. `Super+W` is unassigned. Zen is the default web browser.
- `Super+C` opens Neovim in Foot. Text/source files use Neovim by default;
  terminal `EDITOR` and `VISUAL` are both `nvim`. VSCodium remains installed.
- Reapplying this base preset preserves your selected wallpaper. Your original Le Sserafim photo is available;
  the optional abstract wallpaper remains at `~/Pictures/Wallpapers/graphite-teal.png`.

Refresh Hyprland and desktop font/icon preferences from a terminal:

```sh
~/.config/caelestia/presets/graphite-teal/refresh-desktop.sh
```

Caelestia watches its shell, token, scheme, and wallpaper configuration files.
Restart Zen and Neovim to load their appearance changes. Open a new Foot window to load its configuration.
`Super+K` still opens the panels, `Super+N` opens notifications, and
`Ctrl+Alt+Delete` opens session/power actions.

Restore the files from before this change:

```sh
python3 ~/.config/caelestia/presets/graphite-teal/restore.py
hyprctl reload
```

Open a new Foot window after restoring. The original backup location is recorded
in `backup-path.txt`. Restoration also restores the previous wallpaper links.
The new wallpaper and this preset folder remain available after restoring.

Reapply the saved preset:

```sh
python3 ~/.config/caelestia/presets/graphite-teal/apply.py
hyprctl reload
```

Reapplying writes the saved appearance overrides. Other built-in scheme or
wallpaper selections may regenerate Caelestia's palette; reapply this preset
to return to Graphite + Teal.

Validation: the installed Caelestia configuration plugin accepted every setting
with no schema diagnostics. Hyprland's native verifier reported `config ok`,
and Foot's config check passed. Existing idle timeouts, keyboard layouts,
and keybinds were preserved.

The agent environment cannot connect to the running compositor's IPC, so live
reload and a screenshot of the actual desktop could not be verified here.
No shell source fork or package changes were needed.

Undo only the latest editor/browser/font polish, retaining the previous minimal look:

```sh
python3 ~/.config/caelestia/presets/graphite-teal/restore-polish.py
hyprctl reload
```

The native Caelestia settings validator and Hyprland verifier accepted the updated
configuration. Neovim's palette loaded in a headless check using the existing
OneDark plugin. Desktop-entry validation and MIME-default queries passed.
The full existing Neovim startup invokes Mason, whose process setup is blocked
in the agent sandbox; the appearance module was verified independently.
Zen's variables were checked against its installed browser styles, but its live
appearance requires a browser restart. Webpage content styles are unaffected.
Desktop font/icon preferences require the refresh script because the agent
cannot access the compositor or dconf's runtime files.

Undo only the compact app launcher:

```sh
python3 ~/.config/caelestia/presets/graphite-teal/restore-launcher.py
```

The launcher uses Caelestia's supported configuration and sizing tokens. App
search, keyboard navigation, calculator, scheme selection, and wallpaper
selection remain available. No shell source fork is needed for these changes.

<!-- BEGIN desktop-tools -->
## On-demand tools

- `Super+O`: fuzzy project search; Enter opens the folder in a new Neovim/Foot
  window with that folder as its working directory. Recently opened projects
  appear first. Esc closes the menu.
- `Super+/`: search the current keyboard shortcuts by key or action. Enter copies
  the shortcut text; Esc closes the menu.
- Both also appear in the app launcher as **Projects** and **Keyboard Shortcuts**.

The menus use the same charcoal/teal colors and require no background process.
Project search includes home-level repositories and the configured development
and coursework folders. Dependency folders and nested monorepo packages are skipped.
Edit `~/.config/caelestia/desktop-tools/projects.json` to change `roots` or add
individual folders to `extraProjects`. The next opening uses the new settings.
`maxDepth` controls recursive discovery under each root; direct child folders
are included so coursework without a Git repository remains available.

The shortcut list reads the existing Hyprland keybinding variables and Caelestia
overrides each time it opens. Tool hotkeys and descriptions are in
`~/.config/caelestia/desktop-tools/bindings.lua`; reload Hyprland after editing them.
The list covers the current Caelestia bindings, hardware keys, layout switch,
and these tools. New arbitrary Lua bindings need a description added to the helper.

Inspect without opening any windows:

```sh
desktop-projects --list
desktop-projects --dry-run --select ~/accendlab-native
desktop-shortcuts --list --query browser
```

Hyprland's native verifier accepted both new bindings. Ten checks passed for
project discovery, recent history, literal path handling, cancellation, and
shortcut overrides. Rofi parsed the custom theme and both desktop entries
passed validation. Opening the actual menus requires the running Wayland session.

Undo only these two tools, keeping the desktop appearance:

```sh
python3 ~/.config/caelestia/presets/graphite-teal/restore-tools.py --dry-run
python3 ~/.config/caelestia/presets/graphite-teal/restore-tools.py
hyprctl reload
```

The undo script removes the marked tool bindings and restores/removes the helper
files using the backup recorded in `tools-backup-path.txt`. Project files and
recent-project history are preserved.
<!-- END desktop-tools -->

## Caelestia fallback bar (disabled)

The built-in left bar is permanently hidden through `bar.excludedScreens` in
`~/.config/caelestia/shell.json`. `bar.json` sets `restoreCaelestiaBar` to `false`,
so stopping Waybar or a failed start no longer brings the left bar back. The
layout below is retained for reference and can be re-enabled by setting
`restoreCaelestiaBar` to `true`, then running `desktop-bar stop` and
`desktop-bar start`.

The layout uses small dots for the five workspaces: a middle dot for an
empty workspace, a bullet for an occupied one, and a filled circle over the teal
indicator for the active workspace. The clock sits between two flexible spaces;
the compact tray, status controls, and power button stay together at the bottom.

Caelestia watches `~/.config/caelestia/shell.json` and should apply this change
automatically. The saved preset includes the new layout. The installed native
configuration plugin accepted it without diagnostics; the live desktop could
not be inspected from the agent session.

Restore the previous bar layout:

```sh
python3 ~/.config/caelestia/presets/graphite-teal/restore-bar.py
```

This restores only the `bar` settings in the active and saved preset files.
The backup location is recorded in `bar-backup-path.txt`.

<!-- BEGIN desktop-workflows -->
## Terminal, focus mode, and OCR

- **Super + backtick** shows or hides the same Foot terminal, positioned near the top of
  the screen. Its shell and programs keep running when hidden. Close the terminal
  to start fresh on the next press.
- `Super+Shift+D` toggles Caelestia's native DND. This pauses all notification
  popups, including critical ones; notifications remain in history (`Super+N`).
  Caelestia displays its existing DND toast and quick-settings indicator.
- `Super+Shift+O` selects a screen region and copies its recognized text. Esc
  cancels. Blank results leave the clipboard unchanged. Recognition runs locally
  and keeps the screenshot in memory.

Run `hyprctl reload` from your desktop terminal to load these bindings. The
agent environment cannot access the running compositor or shell IPC. Hyprland's
native verifier accepted the rules; thirteen workflow checks passed and the
installed OCR engine correctly recognized a generated sample image.

Tool bindings are in `~/.config/caelestia/desktop-tools/workflow-bindings.lua`;
terminal placement is in `workflows.lua`. The shortcut search includes them.
OCR uses English data. `desktop-ocr --list-languages` lists installed data;
after installing another language, add its code to `ocrLanguages` in
`~/.config/caelestia/desktop-tools/workflows.json`. Mongolian data is currently
unavailable on this machine. `desktop-ocr --check` checks tools and language data.

The desktop configuration is also saved in the local Git repository
`~/Projects/desktop-dotfiles`. Run `desktop-snapshot` after changing settings,
review with `git diff`, then commit. Its README explains file selection and
restoration. The restore command previews by default and saves overwritten files
before applying a snapshot. The private GitHub remote is
`Demian4h1/desktop-dotfiles`; push committed snapshots with `git push`.

Undo only this set of workflow helpers:

```sh
python3 ~/.config/caelestia/presets/graphite-teal/restore-workflows.py --dry-run
python3 ~/.config/caelestia/presets/graphite-teal/restore-workflows.py
hyprctl reload
```

This keeps your appearance, project picker, shortcut sheet, and local Git backup.
The backup path is in `workflows-backup-path.txt`. Close any running drop-down
terminal before undoing, or move it to a normal workspace so it remains accessible.
<!-- END desktop-workflows -->

<!-- BEGIN minimal-lock -->
## Minimal lock screen

A local lock layout is prepared with a teal clock, a muted date, and a compact
password field over your current wallpaper. Weather, media, resource cards,
the large profile picture, and notification panels are removed from this layout.
Caelestia's installed password control, PAM code, biometric controls, error
messages, and keyboard-layout / Caps Lock warnings are reused.

Activate it from a terminal in your unlocked desktop session:

```sh
desktop-lock-style apply
```

This restarts Caelestia, enables the wallpaper background, and selects the local
shell overlay. `Super+L` then opens the new screen. Changing QML needs a shell
restart; `hyprctl reload` alone does not load this layout.

The agent could render the layout offscreen, validate settings, and check
activation/rollback in isolation. It could not reach the running compositor's
IPC, so activation stopped before any live shell or settings were changed.
The preview uses an inert password placeholder. Unlocking and the complete
session-lock surface still need a check in the actual desktop session.

Source files are in `~/.config/caelestia/lock-theme/`. The generated shell is
`~/.local/share/caelestia/lock-theme-shell`; its package components are linked to
the installed Caelestia files. Selection is scoped to
`~/.config/caelestia/shell-root/quickshell/caelestia`: a small `~/.local/bin/qs`
wrapper adds this search directory only for the named Caelestia config while
the layout is active. This accommodates the existing ML4W default Quickshell
configuration. `Lock.qml` and authentication files are unchanged;
the copied lock surface receives only an adaptive-size patch. The helper refuses
to patch an unrecognized upstream surface. After a shell package update, run
`desktop-lock-style apply` again to refresh the copied shell files.

Restore the installed lock screen:

```sh
desktop-lock-style restore
```

Activation and restoration require an unlocked session. Previous lock settings
are stored in `~/.local/state/caelestia/lock-theme/previous-settings.json` after
a successful activation. The full desktop restore also restores shell selection
before removing local helpers. The pre-customization file backup is recorded in
`lock-backup-path.txt`. `desktop-lock-style status` shows whether it is selected.
Run `desktop-snapshot` after activation to record the active wallpaper setting.
<!-- END minimal-lock -->

## Flat top bar and themes

The reference-style Waybar and seven coordinated palettes are configured. Start
the bar from a desktop terminal with `desktop-bar start`. It also starts on the
next Hyprland login. The Caelestia left bar is permanently hidden after Waybar
creates its window and stays hidden if Waybar exits. The live supervisor currently
reports that Waybar is running.

Use the palette icon or `Super+Shift+T` to choose Graphite + Teal, Cyberpunk,
Catppuccin Mocha, Tokyo Night, Nord, Gruvbox, or Rosé Pine. Each selection applies
a matching wallpaper from `~/Pictures/Wallpapers/DesktopThemes/`. Use
`desktop-theme --set cyberpunk --keep-wallpaper` to change only colors. Your
original photos remain available. The pack's `prompts.json` records the built-in
imagegen prompts and image dimensions.
The picker coordinates shell, bar, menu, terminal, app, and window accent colors.
Reopen affected applications to load new styles.

Detailed controls, sources, validation, and undo instructions are in
`~/.config/caelestia/themes/README.md`. `desktop-bar disable` keeps the top bar
off at future logins; the Caelestia left bar remains hidden. The task backup is
recorded in `topbar-backup-path.txt`; `restore-topbar.py` restores the files from
before this entire bar/theme change. The local Git backup remains available.
