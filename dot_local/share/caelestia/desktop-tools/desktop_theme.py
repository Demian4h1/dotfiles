#!/usr/bin/env python3
"""Choose coordinated themes for the existing Caelestia desktop and flat Waybar."""
from __future__ import annotations

import argparse
import configparser
import fcntl
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from caelestia.utils.theme import gen_lua, gen_sequences, hex_to_ansi
from caelestia.utils.paths import templates_dir
from caelestia.utils.paths import compute_hash
from caelestia.utils.wallpaper import get_thumb

HOME = Path.home()
ROOT = HOME / '.config/caelestia/themes'
STATE = HOME / '.local/state/caelestia'


def profiles(root=ROOT):
    result = []
    for path in (root / 'profiles').glob('*.json'):
        data = json.loads(path.read_text())
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', data['id']):
            raise ValueError('Invalid theme identifier: ' + str(path))
        colors = data['scheme']['colours']
        if 'wallpaper' in data and (not isinstance(data['wallpaper'], str) or not data['wallpaper'].strip() or '\x00' in data['wallpaper']):
            raise ValueError('Invalid wallpaper path: ' + str(path))
        if not all(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', key) for key in colors):
            raise ValueError('Invalid palette role: ' + str(path))
        if not all(isinstance(value, str) and re.fullmatch(r'[0-9a-fA-F]{6}', value) for value in colors.values()):
            raise ValueError('Invalid palette: ' + str(path))
        if not all(name in colors for name in ['surface', 'surfaceContainer', 'surfaceContainerHigh',
                'surfaceContainerHighest', 'onSurface', 'onSurfaceVariant', 'outline', 'outlineVariant',
                'primary', 'primaryContainer', 'error', 'yellow', *[f'term{i}' for i in range(16)]]):
            raise ValueError('Incomplete palette: ' + str(path))
        result.append(data)
    if not result or len({p['id'] for p in result}) != len(result):
        raise ValueError('No themes found, or theme identifiers are duplicated')
    return sorted(result, key=lambda p: (p.get('order', 99), p['label']))


def template(text, colors):
    for name, value in colors.items():
        text = text.replace('{{ $' + name + ' }}', '#' + value)
    if '{{' in text:
        raise ValueError('Unresolved color fields in theme template')
    return text


def atomic_write(path, text, mode=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(text)
        os.chmod(name, mode if mode is not None else (path.stat().st_mode & 0o777 if path.exists() else 0o644))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def current_id(items, home=HOME):
    try:
        active = json.loads((home / '.local/state/caelestia/scheme.json').read_text())['colours']
        active = {key: value.lower() for key, value in active.items()}
        for item in items:
            if active == {key: value.lower() for key, value in item['scheme']['colours'].items()}:
                return item['id']
    except (OSError, ValueError, KeyError):
        pass
    return 'custom'


def terminal_colours(colors, root=ROOT):
    path = root / 'terminal.json'
    if not path.exists():
        return dict(colors), colors['secondary']
    settings = json.loads(path.read_text())
    if not isinstance(settings, dict):
        raise ValueError('Terminal palette must be an object')
    keys = ['background', 'foreground', 'selection_background', 'selection_foreground', 'cursor']
    ansi = settings.get('ansi')
    if not isinstance(ansi, list) or len(ansi) != 16:
        raise ValueError('Terminal palette requires sixteen ANSI colors')
    values = [settings.get(key) for key in keys] + ansi
    if not all(isinstance(value, str) and re.fullmatch(r'[0-9a-fA-F]{6}', value) for value in values):
        raise ValueError('Invalid terminal palette')
    terminal = dict(colors)
    terminal.update(surface=settings['background'], onSurface=settings['foreground'],
                    primaryContainer=settings['selection_background'],
                    onPrimaryContainer=settings['selection_foreground'],
                    primary=ansi[4], secondary=ansi[6], tertiary=ansi[5])
    terminal.update({f'term{i}': value for i, value in enumerate(ansi)})
    return terminal, settings['cursor']


def render(profile, home=HOME, root=ROOT):
    colors = profile['scheme']['colours']
    terminal, cursor = terminal_colours(colors, root)
    config = home / '.config'
    state = home / '.local/state/caelestia'
    files = {
        state / 'scheme.json': json.dumps(profile['scheme'], indent=2) + '\n',
        state / 'sequences.txt': gen_sequences(terminal) + hex_to_ansi(terminal['primaryContainer'], 17) + hex_to_ansi(cursor, 12),
        config / 'hypr/scheme/current.lua': gen_lua(colors) + '\n',
        config / 'caelestia/themes/current.json': json.dumps({'id': profile['id']}, indent=2) + '\n',
        config / 'caelestia/desktop-tools/menu.rasi': template((root / 'templates/menu.rasi').read_text(), colors),
    }
    css = f'@define-color bar_bg #{colors["surface"]};\n'
    for name, role in [('fg', 'onSurface'), ('muted', 'onSurfaceVariant'), ('dim', 'outline'),
                       ('accent', 'primary'), ('error', 'error'), ('warning', 'yellow'),
                       ('panel', 'surfaceContainer'), ('outline', 'outlineVariant')]:
        css += f'@define-color bar_{name} #{colors[role]};\n'
    files[config / 'waybar/clean-colors.css'] = css

    # Retain the terminal's fonts, shell, keybindings, and all non-color settings.
    foot = configparser.ConfigParser(interpolation=None)
    foot.optionxform = str
    foot.read_string('[main]\n' + (config / 'foot/foot.ini').read_text())
    if not foot.has_section('colors-dark'):
        foot.add_section('colors-dark')
    foot['colors-dark'].update({'background': terminal['surface'], 'foreground': terminal['onSurface'],
        'selection-background': terminal['primaryContainer'], 'selection-foreground': terminal['onPrimaryContainer']})
    for i in range(8):
        foot['colors-dark'][f'regular{i}'] = terminal[f'term{i}']
        foot['colors-dark'][f'bright{i}'] = terminal[f'term{i+8}']
    buffer = io.StringIO()
    foot.write(buffer, space_around_delimiters=False)
    files[config / 'foot/foot.ini'] = buffer.getvalue().replace('[main]\n', '', 1)

    # Clipboard/emoji menus use Fuzzel; normalize its existing duplicate color sections.
    fuzzel_path = config / 'fuzzel/fuzzel.ini'
    fuzzel = configparser.ConfigParser(interpolation=None, strict=False)
    fuzzel.optionxform = str
    fuzzel.read_string('[main]\n' + (fuzzel_path.read_text() if fuzzel_path.exists() else ''))
    if not fuzzel.has_section('colors'):
        fuzzel.add_section('colors')
    for key, role in [('background', 'surface'), ('text', 'onSurface'), ('prompt', 'primary'),
                      ('placeholder', 'outline'), ('input', 'onSurface'), ('match', 'primary'),
                      ('selection', 'primaryContainer'), ('selection-text', 'onSurface'),
                      ('selection-match', 'primary'), ('counter', 'outline'), ('border', 'outlineVariant')]:
        fuzzel['colors'][key] = colors[role] + 'ff'
    buffer = io.StringIO()
    fuzzel.write(buffer, space_around_delimiters=False)
    files[fuzzel_path] = buffer.getvalue().replace('[main]\n', '', 1).rstrip() + '\n'

    gtk = template((templates_dir / 'gtk.css').read_text(), colors)
    gtk = gtk.replace('@define-color theme_selected_fg_color @primary;',
                      '@define-color theme_selected_fg_color #' + colors['primary'] + ';')
    thunar = template((templates_dir / 'thunar.css').read_text(), colors)
    for version in ['gtk-3.0', 'gtk-4.0']:
        files[config / version / 'gtk.css'] = gtk
        files[config / version / 'thunar.css'] = thunar
    files[config / 'gtk-3.0/colors.css'] = gtk.split('@import')[0]
    files[config / 'qtengine/caelestia.colors'] = template((templates_dir / 'qtdark.colors').read_text(), colors)

    # The browser continues importing its existing stylesheet filename.
    for path in (config / 'zen').glob('*/chrome/graphite-teal.css'):
        files[path] = template((root / 'templates/zen.css').read_text(), colors)

    variables = config / 'caelestia/hypr-vars.lua'
    source = variables.read_text()
    for key, value in [('activeWindowBorderColour', colors['primary'] + '55'),
                       ('inactiveWindowBorderColour', colors['outlineVariant'] + '33')]:
        source, count = re.subn(r'(\b' + key + r'\s*=\s*)"[^"]*"',
                               lambda match: match[1] + '"rgba(' + value + ')"', source)
        if count != 1:
            raise ValueError('Cannot update window color: ' + key)
    files[variables] = source
    return files


def write_files(files):
    saved = {path: (path.read_text(), path.stat().st_mode & 0o777) if path.exists() else None for path in files}
    written = []
    try:
        for path, text in files.items():
            atomic_write(path, text)
            written.append(path)
    except OSError:
        for path in reversed(written):
            before = saved[path]
            if before is None:
                path.unlink(missing_ok=True)
            else:
                atomic_write(path, before[0], before[1])
        raise


def wallpaper_for(profile, *, home=HOME, root=ROOT, override=None):
    value = str(override) if override is not None else profile.get('wallpaper')
    if value is None:
        return None
    if value == '~':
        path = home
    elif value.startswith('~/'):
        path = home / value[2:]
    else:
        path = Path(value)
        if not path.is_absolute():
            path = root / path
    path = path.resolve()
    if not path.is_file() or path.suffix.lower() not in ['.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff']:
        raise ValueError('Wallpaper image is missing or unsupported: ' + str(path))
    return path


def snapshot_file(path):
    if path.is_symlink():
        return ('link', path.readlink())
    if path.exists():
        if not path.is_file():
            raise ValueError('Expected a file: ' + str(path))
        return ('file', path.read_bytes(), path.stat().st_mode & 0o777)
    return ('missing',)


def atomic_link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    os.close(descriptor)
    temporary = Path(name)
    try:
        temporary.unlink()
        temporary.symlink_to(target)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def restore_file(path, saved):
    if saved[0] == 'missing':
        path.unlink(missing_ok=True)
    elif saved[0] == 'link':
        atomic_link(path, saved[1])
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
        try:
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(saved[1])
            os.chmod(name, saved[2])
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)


def install_wallpaper(path, thumbnail, state):
    # These are Caelestia's watched wallpaper files. Avoid the wallpaper CLI's
    # palette regeneration so the selected profile keeps its authored colors.
    atomic_link(state / 'current', path)
    atomic_link(state / 'thumbnail.jpg', thumbnail)
    atomic_write(state / 'path.txt', str(path))


def apply_files(files, wallpaper=None, *, home=HOME):
    if wallpaper is None:
        write_files(files)
        return
    # The installed helper creates Caelestia's normal thumbnail cache, without
    # changing the original image or the active wallpaper/palette.
    cache = home / '.cache/caelestia/wallpapers' / compute_hash(wallpaper)
    thumbnail = get_thumb(wallpaper, cache)
    state = home / '.local/state/caelestia/wallpaper'
    paths = [*files, *[state / name for name in ['current', 'thumbnail.jpg', 'path.txt']]]
    saved = {path: snapshot_file(path) for path in paths}
    try:
        write_files(files)
        install_wallpaper(wallpaper, thumbnail, state)
    except (OSError, ValueError, RuntimeError):
        for path in reversed(paths):
            restore_file(path, saved[path])
        raise


def pick_wallpaper(*, home=HOME):
    from desktop_tools import choose

    root = home / 'Pictures/Wallpapers'
    extensions = {'.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff'}
    images = sorted((path for path in root.rglob('*')
                     if path.is_file() and path.suffix.lower() in extensions
                     and not any(part.startswith('.') for part in path.relative_to(root).parts)),
                    key=lambda path: path.relative_to(root).as_posix().casefold())
    if not images:
        raise ValueError('Add wallpaper images to ' + str(root))
    index = choose([path.relative_to(root).as_posix() for path in images],
                   'Wallpapers', 'Enter applies wallpaper · Esc closes')
    if index is None:
        return
    state = home / '.local/state/caelestia'
    state.mkdir(parents=True, exist_ok=True)
    with (state / 'desktop-theme.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        wallpaper = wallpaper_for({}, home=home, override=str(images[index]))
        apply_files({}, wallpaper, home=home)
    print('Wallpaper: ' + str(wallpaper))


def apply(profile, *, reload=True, change_wallpaper=True, wallpaper_override=None):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'desktop-theme.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        wallpaper = wallpaper_for(profile, override=wallpaper_override) if change_wallpaper else None
        files = render(profile)
        apply_files(files, wallpaper)
    print('Theme applied: ' + profile['label'])
    if wallpaper is not None:
        print('Wallpaper: ' + str(wallpaper))
    if reload:
        from desktop_bar import reload_style
        reload_style()
        result = subprocess.run(['hyprctl', 'reload'], capture_output=True, text=True, timeout=5)
        if result.returncode:
            print('Colors saved. Run hyprctl reload from your desktop to refresh window borders.', file=sys.stderr)
    print('Colors saved. Reopen affected applications to load their styles.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--set', metavar='THEME')
    mode.add_argument('--next', action='store_true')
    mode.add_argument('--list', action='store_true')
    mode.add_argument('--current', action='store_true')
    mode.add_argument('--pick-wallpaper', action='store_true', help='choose a wallpaper without changing colors')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--stage', type=Path, help='render under this folder without applying')
    parser.add_argument('--no-reload', action='store_true')
    walls = parser.add_mutually_exclusive_group()
    walls.add_argument('--keep-wallpaper', action='store_true', help='change colors while keeping the current wallpaper')
    walls.add_argument('--wallpaper', metavar='IMAGE', help='use this image instead of the profile wallpaper')
    args = parser.parse_args()
    try:
        if args.pick_wallpaper:
            if args.stage or args.keep_wallpaper or args.wallpaper:
                parser.error('--pick-wallpaper cannot be combined with --stage, --keep-wallpaper, or --wallpaper')
            pick_wallpaper()
            return 0
        items = profiles()
        active = current_id(items)
        if args.list:
            print(json.dumps([{'id': p['id'], 'label': p['label'], 'description': p['description'],
                              'background': p['scheme']['colours']['surface'], 'accent': p['scheme']['colours']['primary'],
                              'wallpaper': p.get('wallpaper')}
                             for p in items], ensure_ascii=False, indent=2) if args.json else
                  '\n'.join(p['id'] + '  ' + p['label'] for p in items))
            return 0
        if args.current:
            print(active)
            return 0
        if args.set:
            selected = next((p for p in items if p['id'] == args.set), None)
            if selected is None:
                raise ValueError('Unknown theme. Use desktop-theme --list to see names.')
        elif args.next:
            index = next((i for i, p in enumerate(items) if p['id'] == active), -1)
            selected = items[(index + 1) % len(items)]
        else:
            if args.stage:
                parser.error('--stage requires --set or --next')
            from desktop_tools import choose
            rows = [('✓ ' if p['id'] == active else '  ') + p['label'] + '  ·  ' + p['description'] for p in items]
            hint = 'Enter applies colors' if args.keep_wallpaper else 'Enter applies theme + wallpaper'
            index = choose(rows, 'Themes', hint + ' · Esc closes')
            if index is None:
                return 0
            selected = items[index]
        if args.stage:
            for path, text in render(selected).items():
                atomic_write(args.stage / path.relative_to(HOME), text)
            print('Theme rendered for validation: ' + selected['label'])
        else:
            apply(selected, reload=not args.no_reload, change_wallpaper=not args.keep_wallpaper, wallpaper_override=args.wallpaper)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
