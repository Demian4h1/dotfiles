#!/usr/bin/env python3
"""Apply wallpapers and render the fixed Ember palette across the desktop.

Ember is the dark warm-charcoal palette anchored on the HANCORE waybar-themes
v2.9e bar (#0b0c0c surface, #ebe9e4 text, #df6124 accent).  It keeps the
desktop's menus, notifications/OSD, lock screen, apps, Kitty terminal and
window borders in the same family.
"""
from __future__ import annotations

import argparse
import configparser
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HOME = Path.home()
TEMPLATES = HOME / '.config/caelestia/desktop-tools/templates'
STATE = HOME / '.local/state/caelestia'
WALLPAPER_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff'}


# Local replacements for the helpers the desktop tools used to import from
# caelestia-cli's Python package (removed in 2.0.0).
def hex_to_ansi(colour, *indices):
    return f"\x1b]{';'.join(map(str, indices))};rgb:{colour[0:2]}/{colour[2:4]}/{colour[4:6]}\x1b\\"


def gen_sequences(colours):
    return ''.join([
        hex_to_ansi(colours['onSurface'], 10),
        hex_to_ansi(colours['surface'], 11),
        hex_to_ansi(colours['secondary'], 12),
        hex_to_ansi(colours['secondary'], 17),
        *(hex_to_ansi(colours['term' + str(index)], 4, index) for index in range(16)),
        hex_to_ansi(colours['primary'], 4, 16),
        hex_to_ansi(colours['secondary'], 4, 17),
        hex_to_ansi(colours['tertiary'], 4, 18),
    ])


def gen_lua(colours):
    lua = 'return {\n'
    for name, colour in colours.items():
        lua += f'  {name} = "{colour}",\n'
    return lua + '}'


def compute_hash(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        while chunk := stream.read(8192):
            digest.update(chunk)
    return digest.hexdigest()


def get_wallpaper():
    try:
        return (STATE / 'wallpaper/path.txt').read_text()
    except OSError:
        return None


def get_thumb(wallpaper, cache):
    thumbnail = cache / 'thumbnail.jpg'
    if not thumbnail.exists():
        from PIL import Image
        with Image.open(wallpaper) as source:
            image = source.convert('RGB')
            image.thumbnail((128, 128), Image.Resampling.NEAREST)
            thumbnail.parent.mkdir(parents=True, exist_ok=True)
            image.save(thumbnail, 'JPEG')
    return thumbnail

# Ember: fixed warm-charcoal surfaces, cream text and the HANCORE v2.9e orange.
# The anchor tokens are shared verbatim with ~/.config/waybar/clean-colors.css;
# there are no selectable themes, and wallpapers never recolour the UI or Kitty.
EMBER_COLOURS = {
    'background': '0b0c0c',
    'onBackground': 'ebe9e4',
    'surface': '0b0c0c',
    'surfaceDim': '080909',
    'surfaceBright': '3a3936',
    'surfaceContainerLowest': '060707',
    'surfaceContainerLow': '141413',
    'surfaceContainer': '1d1c1a',
    'surfaceContainerHigh': '232321',
    'surfaceContainerHighest': '2f2d2a',
    'onSurface': 'ebe9e4',
    'surfaceVariant': '2a2825',
    'onSurfaceVariant': 'a39e96',
    'outline': '8a857d',
    'outlineVariant': '363636',
    'inverseSurface': 'ebe9e4',
    'inverseOnSurface': '141413',
    'shadow': '000000',
    'scrim': '000000',
    'surfaceTint': 'df6124',
    'primary': 'df6124',
    'primaryDim': 'c2521c',
    'onPrimary': '0b0c0c',
    'primaryContainer': '3a2117',
    'onPrimaryContainer': 'f3ddd2',
    'inversePrimary': 'f39a6a',
    'primaryFixed': 'ffe0cf',
    'primaryFixedDim': 'f2a078',
    'onPrimaryFixed': '220d04',
    'onPrimaryFixedVariant': '6f2d12',
    'secondary': 'c49a66',
    'secondaryDim': 'a98253',
    'onSecondary': '1b1107',
    'secondaryContainer': '33261a',
    'onSecondaryContainer': 'f0e0cc',
    'secondaryFixed': 'f2dcc2',
    'secondaryFixedDim': 'd9b78e',
    'onSecondaryFixed': '1f1408',
    'onSecondaryFixedVariant': '5a4024',
    'tertiary': 'c98d79',
    'tertiaryDim': 'ab7664',
    'onTertiary': '1f0e09',
    'tertiaryContainer': '3a221b',
    'onTertiaryContainer': 'f7ded5',
    'tertiaryFixed': 'f7ded5',
    'tertiaryFixedDim': 'd99a85',
    'onTertiaryFixed': '1f0e09',
    'onTertiaryFixedVariant': '5e352a',
    'error': 'e46876',
    'errorDim': 'c55a67',
    'onError': '240b10',
    'errorContainer': '431e24',
    'onErrorContainer': 'f8d9dd',
    'primaryPaletteKeyColour': 'b55324',
    'secondaryPaletteKeyColour': '9a784f',
    'tertiaryPaletteKeyColour': 'a66e5c',
    'neutralPaletteKeyColour': '7a7672',
    'neutralVariantPaletteKeyColour': '807a74',
    'errorPaletteKeyColour': 'a34a57',
    'primary_paletteKeyColor': 'b55324',
    'secondary_paletteKeyColor': '9a784f',
    'tertiary_paletteKeyColor': 'a66e5c',
    'neutral_paletteKeyColor': '7a7672',
    'neutral_variant_paletteKeyColor': '807a74',
    'term0': '141413',
    'term1': 'e46876',
    'term2': '9aad6b',
    'term3': 'e3b56f',
    'term4': '8fa8c8',
    'term5': 'c39aa8',
    'term6': '8fb3a8',
    'term7': 'd6d1c8',
    'term8': '6f6b64',
    'term9': 'f28795',
    'term10': 'b3c784',
    'term11': 'f2cc94',
    'term12': 'a9bfd8',
    'term13': 'd4b0bc',
    'term14': 'a7c7bd',
    'term15': 'ebe9e4',
    'rosewater': 'f2ddd2',
    'flamingo': 'd9b8a8',
    'pink': 'd99a8a',
    'mauve': 'c39aa8',
    'red': 'e46876',
    'maroon': 'b3525e',
    'peach': 'e88a5c',
    'yellow': 'e3b56f',
    'green': '9aad6b',
    'teal': '8fb3a8',
    'sky': '8fa8c8',
    'sapphire': 'df6124',
    'blue': '8fa8c8',
    'lavender': 'd4b0bc',
    'klink': 'df6124',
    'klinkSelection': 'ffd9c4',
    'kvisited': 'c39aa8',
    'kvisitedSelection': 'd4b0bc',
    'knegative': 'e46876',
    'knegativeSelection': 'f28795',
    'kneutral': 'e3b56f',
    'kneutralSelection': 'f2cc94',
    'kpositive': '9aad6b',
    'kpositiveSelection': 'b3c784',
    'text': 'ebe9e4',
    'subtext1': 'c8c3ba',
    'subtext0': 'a39e96',
    'overlay2': '8a857d',
    'overlay1': '5b5853',
    'overlay0': '363636',
    'surface2': '232321',
    'surface1': '1d1c1a',
    'surface0': '141413',
    'base': '0b0c0c',
    'mantle': '080909',
    'crust': '060707',
    'success': '9aad6b',
    'onSuccess': '11180a',
    'successContainer': '252e1c',
    'onSuccessContainer': 'dde6cb',
}


# Caelestia 2.7 validates scheme state and custom scheme files against these
# Material 3 / terminal names. Extra Ember helper tokens stay available to the
# local templates but are ignored by Caelestia's own scheme loader.
CAELESTIA_SCHEME_COLOURS = (
    'primaryPaletteKeyColour', 'secondaryPaletteKeyColour',
    'tertiaryPaletteKeyColour', 'neutralPaletteKeyColour',
    'neutralVariantPaletteKeyColour', 'errorPaletteKeyColour',
    'background', 'onBackground', 'surface', 'surfaceDim', 'surfaceBright',
    'surfaceContainerLowest', 'surfaceContainerLow', 'surfaceContainer',
    'surfaceContainerHigh', 'surfaceContainerHighest', 'onSurface',
    'onSurfaceVariant', 'outline', 'outlineVariant', 'inverseSurface',
    'inverseOnSurface', 'primary', 'onPrimary', 'primaryContainer',
    'onPrimaryContainer', 'primaryFixed', 'primaryFixedDim', 'onPrimaryFixed',
    'onPrimaryFixedVariant', 'inversePrimary', 'secondary', 'onSecondary',
    'secondaryContainer', 'onSecondaryContainer', 'secondaryFixed',
    'secondaryFixedDim', 'onSecondaryFixed', 'onSecondaryFixedVariant',
    'tertiary', 'onTertiary', 'tertiaryContainer', 'onTertiaryContainer',
    'tertiaryFixed', 'tertiaryFixedDim', 'onTertiaryFixed',
    'onTertiaryFixedVariant', 'error', 'onError', 'errorContainer',
    'onErrorContainer', 'success', 'onSuccess', 'successContainer',
    'onSuccessContainer', *('term' + str(index) for index in range(16)),
    'rosewater', 'flamingo', 'pink', 'mauve', 'red', 'maroon', 'peach',
    'yellow', 'green', 'teal', 'sky', 'sapphire', 'blue', 'lavender',
    'klink', 'klinkSelection', 'kvisited', 'kvisitedSelection', 'knegative',
    'knegativeSelection', 'kneutral', 'kneutralSelection', 'kpositive',
    'kpositiveSelection',
)


def ember_scheme():
    return {'name': 'ember', 'flavour': 'dark', 'mode': 'dark',
            'variant': 'neutral', 'colours': dict(EMBER_COLOURS)}


def ember_scheme_file(colours=None):
    """Return Caelestia's custom-scheme text so the shell keeps Ember on restart."""
    palette = EMBER_COLOURS if colours is None else colours
    return ''.join(f'{name} {palette[name]}\n' for name in CAELESTIA_SCHEME_COLOURS)


def template(text, colors):
    for name, value in colors.items():
        text = text.replace('{{ $' + name + ' }}', '#' + value)
        red, green, blue = (str(int(value[index:index + 2], 16)) for index in (0, 2, 4))
        ansi = ';'.join((red, green, blue))
        for suffix, prefix in (('fg', '38;2;'), ('bg', '48;2;'), ('bold', '1;38;2;')):
            text = text.replace('{{ $' + name + '|' + suffix + ' }}', prefix + ansi)
    if '{{' in text:
        raise ValueError('Unresolved color fields in palette template')
    return text


def kitty_theme(colors):
    """Render the fixed Ember Kitty colours.

    This is the only Kitty terminal palette and matches the desktop and Neovim.
    background_opacity 0.78 stays in kitty.conf so the frosted-glass effect
    remains active.
    """
    lines = [
        '# Generated from the Ember palette by desktop_palette.py.',
        '# background_opacity is intentionally omitted; kitty.conf keeps 0.78.',
        f"cursor                  #{colors['primary']}",
        'cursor_text_color       background',
        '',
        f"url_color               #{colors['primary']}",
        f"visual_bell_color       #{colors['error']}",
        f"bell_border_color       #{colors['term2']}",
        '',
        f"active_border_color     #{colors['primary']}",
        f"inactive_border_color   #{colors['outlineVariant']}",
        '',
        f"foreground              #{colors['onSurface']}",
        f"background              #{colors['surface']}",
        f"selection_foreground    #{colors['onPrimaryContainer']}",
        f"selection_background    #{colors['primaryContainer']}",
        '',
        f"active_tab_foreground   #{colors['onPrimaryContainer']}",
        f"active_tab_background   #{colors['primaryContainer']}",
        f"inactive_tab_foreground #{colors['onSurfaceVariant']}",
        f"inactive_tab_background #{colors['surfaceContainerLow']}",
        '',
    ]
    for index in range(8):
        lines.append(f"color{index}                  #{colors[f'term{index}']}")
        lines.append(f"color{index + 8}                 #{colors[f'term{index + 8}']}")
    return '\n'.join(lines) + '\n'


def launcher_theme(profile):
    colors = profile['scheme']['colours']
    roles = {
        'bg': ('surfaceContainerLowest', 'surface'),
        'lowest': ('surfaceContainerLowest', 'surface'),
        'panel': ('surface', 'surfaceContainerLow'),
        'panelAlt': ('surface', 'surfaceContainerLow'),
        'raised': ('surfaceContainer', 'surfaceContainerHigh'),
        'highest': ('surfaceContainerHigh', 'surfaceContainer'),
        'fg': ('onSurface', 'onBackground'),
        'muted': ('term8', 'onSurfaceVariant'),
        'subtext': ('onSurfaceVariant', 'onSurface'),
        'outline': ('surfaceContainerHigh', 'outlineVariant'),
        'outlineStrong': ('overlay1', 'outline'),
        'accent': ('primary', 'secondary'),
        'onAccent': ('onPrimary', 'surface'),
        'selection': ('primaryContainer', 'surfaceContainerHigh'),
        'onSelection': ('onPrimaryContainer', 'onSurface'),
        'secondary': ('secondary', 'primary'),
        'tertiary': ('tertiary', 'primary'),
        'purple': ('secondary', 'primary'),
        'teal': ('teal', 'term6'),
        'gold': ('yellow', 'term11'),
        'secondaryText': ('term8', 'outline'),
        'error': ('error', 'primary'),
        'onError': ('onError', 'onPrimary'),
    }
    palette = {}
    for role, (primary, fallback) in roles.items():
        value = colors.get(primary) or colors.get(fallback) or colors['surface']
        if not re.fullmatch(r'[0-9a-fA-F]{6}', value):
            raise ValueError('Invalid launcher palette role: ' + role)
        palette[role] = '#' + value.lower()
    label = profile.get('label') or profile.get('id', 'Ember')
    short = label.split('·')[0].strip() if '·' in label else label
    data = {
        'id': profile.get('id', 'ember'),
        'label': label,
        'short': short[:28],
        'description': profile.get('description', ''),
        'mode': profile['scheme'].get('mode', 'dark'),
        'swatches': [palette[role] for role in
                     ('accent', 'purple', 'teal', 'gold', 'fg', 'muted')],
        'colors': palette,
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + '\n'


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


def terminal_colours(colors):
    return dict(colors), colors.get('primary', colors['secondary'])


def render(profile, home=HOME, wallpaper=None):
    colors = profile['scheme']['colours']
    terminal, cursor = terminal_colours(colors)
    config = home / '.config'
    state = home / '.local/state/caelestia'
    templates = TEMPLATES
    tools = config / 'caelestia/desktop-tools'
    files = {
        state / 'scheme.json': json.dumps(profile['scheme'], indent=2) + '\n',
        # Caelestia 2.7 requires a matching custom scheme to keep the named
        # Ember state valid across shell restarts.
        config / 'caelestia/schemes/ember/dark/dark.txt': ember_scheme_file(colors),
        state / 'sequences.txt': gen_sequences(terminal) + hex_to_ansi(terminal['primaryContainer'], 17) + hex_to_ansi(cursor, 12),
        config / 'hypr/scheme/current.lua': gen_lua(colors) + '\n',
        tools / 'menu.rasi': template((templates / 'menu.rasi').read_text(), colors),
        tools / 'wallpaper.rasi': template((templates / 'wallpaper.rasi').read_text(), colors),
        tools / 'clipboard.rasi': template((templates / 'clipboard.rasi').read_text(), colors),
        tools / 'actions.rasi': template((templates / 'actions.rasi').read_text(), colors),
        config / 'btop/themes/caelestia.theme': template((templates / 'btop.theme').read_text(), colors),
        config / 'starship.toml': template((templates / 'starship.toml').read_text(), colors),
        config / 'bat/themes/caelestia.tmTheme': template((templates / 'bat.tmTheme').read_text(), terminal),
        config / 'bat/config': (templates / 'bat.config').read_text(),
        config / 'fish/conf.d/caelestia-colors.fish': template((templates / 'fish.fish').read_text(), colors),
    }
    # The Waybar now uses HANCORE waybar-themes V2.9e with its own original
    # colors in ~/.config/waybar/clean-colors.css, and the application launcher
    # is Sherlock with its shipped default theme. Palette re-application must
    # not overwrite either of them, so render() deliberately emits neither the
    # Waybar color tokens nor the retired INDEX launcher.json.

    # Kitty shares the fixed Ember palette; wallpapers change the background,
    # not the terminal colours. Keep kitty.conf (font, shell, keys, layout)
    # untouched; only render colors.
    files[config / 'kitty/theme.conf'] = kitty_theme(colors)

    # Clipboard/emoji menus use Fuzzel; normalize its existing duplicate color sections.
    fuzzel_path = config / 'fuzzel/fuzzel.ini'
    fuzzel = configparser.ConfigParser(interpolation=None, strict=False)
    fuzzel.optionxform = str
    fuzzel.read_string('[main]\n' + (fuzzel_path.read_text() if fuzzel_path.exists() else ''))
    if not fuzzel.has_section('colors'):
        fuzzel.add_section('colors')
    for key, role in [('background', 'surface'), ('text', 'onSurface'), ('prompt', 'primary'),
                      ('placeholder', 'outline'), ('input', 'onSurface'), ('match', 'primary'),
                      ('selection', 'primaryContainer'), ('selection-text', 'onPrimaryContainer'),
                      ('selection-match', 'primary'), ('counter', 'outline'), ('border', 'outlineVariant')]:
        fuzzel['colors'][key] = colors[role] + 'ff'
    if not fuzzel.has_section('border'):
        fuzzel.add_section('border')
    fuzzel['border']['radius'] = '8'
    fuzzel['border']['width'] = '1'
    buffer = io.StringIO()
    fuzzel.write(buffer, space_around_delimiters=False)
    files[fuzzel_path] = buffer.getvalue().replace('[main]\n', '', 1).rstrip() + '\n'

    gtk = template((templates / 'gtk.css').read_text(), colors)
    gtk = gtk.replace('@define-color theme_selected_fg_color @primary;',
                      '@define-color theme_selected_fg_color #' + colors['primary'] + ';')
    thunar = template((templates / 'thunar.css').read_text(), colors)
    for version in ['gtk-3.0', 'gtk-4.0']:
        files[config / version / 'gtk.css'] = gtk
        files[config / version / 'thunar.css'] = thunar
    files[config / 'gtk-3.0/colors.css'] = gtk.split('@import')[0]
    files[config / 'qtengine/caelestia.colors'] = template((templates / 'qtdark.colors').read_text(), colors)

    # The browser continues importing its existing stylesheet filename.
    for path in (config / 'zen').glob('*/chrome/graphite-teal.css'):
        files[path] = template((templates / 'zen.css').read_text(), colors)

    variables = config / 'caelestia/hypr-vars.lua'
    source = variables.read_text()
    for key, value in [('activeWindowBorderColour', colors['primary'] + 'e6'),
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


def wallpaper_for(profile, *, home=HOME, override=None):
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
            path = home / path
    path = path.resolve()
    if not path.is_file() or path.suffix.lower() not in WALLPAPER_EXTENSIONS:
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
    # These are Caelestia's watched wallpaper files.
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


def wallpaper_profile(wall, *, home=HOME):
    wall = Path(wall).resolve()
    if not wall.is_file():
        raise ValueError('Wallpaper image is missing: ' + str(wall))
    if wall.suffix.lower() not in WALLPAPER_EXTENSIONS:
        raise ValueError('Wallpaper image is missing or unsupported: ' + str(wall))
    return {
        'id': 'ember',
        'label': 'Ember · ' + wall.stem,
        'description': 'Ember palette · ' + wall.name,
        'scheme': ember_scheme(),
        'wallpaper': str(wall),
        'generated': True,
    }


def wallpaper_images(*, home=HOME):
    root = home / 'Pictures/Wallpapers/Best'
    if not root.is_dir():
        root = home / 'Pictures/Wallpapers'
    if not root.is_dir():
        return []
    return sorted((path.resolve() for path in root.rglob('*')
                   if path.is_file() and path.suffix.lower() in WALLPAPER_EXTENSIONS
                   and not any(part.startswith('.') for part in path.relative_to(root).parts)),
                  key=lambda path: path.name.casefold())


def pretty_wallpaper_name(path):
    stem = re.sub(r'[\x00-\x1f\x7f]+', ' ', Path(path).stem)
    name = re.sub(r'[-_]+', ' ', stem).strip()
    return re.sub(r'(^|\s)([a-z])', lambda match: match.group(1) + match.group(2).upper(), name) or Path(path).stem


def atomic_png(path, image):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    os.close(descriptor)
    temporary = Path(name)
    try:
        image.save(temporary, 'PNG')
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def wallpaper_card(path, *, home=HOME):
    from PIL import Image, ImageOps

    path = Path(path).resolve()
    cache = home / '.cache/caelestia/wallpapers/deck'
    key = hashlib.sha256(str(path).encode()).hexdigest()[:20]
    card = cache / (key + '.png')
    meta = cache / (key + '.json')
    try:
        info = path.stat()
        stamp = {'source': str(path), 'mtime_ns': info.st_mtime_ns, 'size': info.st_size,
                 'palette': 'ember'}
        if card.is_file() and meta.is_file() and json.loads(meta.read_text()) == stamp:
            return card
    except (OSError, ValueError):
        stamp = None
    try:
        accent = EMBER_COLOURS['primary']
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert('RGB')
            card_image = ImageOps.fit(image, (480, 270), method=Image.Resampling.LANCZOS)
        stripe = Image.new('RGB', (480, 12), '#' + accent)
        card_image.paste(stripe, (0, 270 - 12))
        atomic_png(card, card_image)
        stamp = stamp or {'source': str(path), 'mtime_ns': path.stat().st_mtime_ns,
                          'size': path.stat().st_size, 'palette': 'ember'}
        atomic_write(meta, json.dumps(stamp) + '\n')
        return card
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        return None


def wallpaper_deck(images, *, home=HOME):
    from concurrent.futures import ThreadPoolExecutor

    if not images:
        return []
    with ThreadPoolExecutor(max_workers=min(4, len(images))) as pool:
        return list(pool.map(lambda image: wallpaper_card(image, home=home), images))


def cycle_wallpaper(*, home=HOME):
    images = wallpaper_images(home=home)
    if not images:
        raise ValueError('Add wallpaper images to ' + str(home / 'Pictures/Wallpapers'))
    current = get_wallpaper()
    try:
        current_path = Path(current).resolve() if current else None
    except OSError:
        current_path = None
    index = images.index(current_path) if current_path in images else -1
    wall = images[(index + 1) % len(images)]
    apply(wallpaper_profile(wall, home=home))


def pick_wallpaper(*, home=HOME):
    from desktop_wallpaper_picker import open_picker

    images = wallpaper_images(home=home)
    if not images:
        raise ValueError('Add wallpaper images to ' + str(home / 'Pictures/Wallpapers'))
    open_picker(images=images, home=home)


def rebuild_bat_cache():
    if not shutil.which('bat'):
        return
    try:
        result = subprocess.run(['bat', 'cache', '--build'], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        print('Bat theme cache was not rebuilt: ' + str(error), file=sys.stderr)
        return
    if result.returncode:
        details = (result.stderr or result.stdout).strip() or 'bat cache failed'
        print('Bat theme cache was not rebuilt: ' + details, file=sys.stderr)


def reload_kitty():
    try:
        subprocess.run(['pkill', '-SIGUSR1', '-x', 'kitty'], capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def apply(profile, *, reload=True):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'desktop-wallpaper.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        wallpaper = wallpaper_for(profile)
        files = render(profile, wallpaper=wallpaper)
        apply_files(files, wallpaper)
        rebuild_bat_cache()
    print('Wallpaper applied: ' + profile['label'])
    print('Palette: Ember')
    if wallpaper is not None:
        print('Wallpaper: ' + str(wallpaper))
    if reload:
        from desktop_bar import reload_style
        reload_style()
        reload_kitty()
        result = subprocess.run(['hyprctl', 'reload'], capture_output=True, text=True, timeout=5)
        if result.returncode:
            print('Colors saved. Run hyprctl reload from your desktop to refresh window borders.', file=sys.stderr)
    print('Colors saved. Reopen affected applications to load their styles.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--pick-wallpaper', action='store_true', help='choose a wallpaper')
    mode.add_argument('--cycle-wallpaper', action='store_true', help='apply the next wallpaper')
    mode.add_argument('--from-wallpaper', nargs='?', const='', metavar='IMAGE',
                      help='apply IMAGE (default: current wallpaper) with the Ember palette')
    parser.add_argument('--no-reload', action='store_true')
    args = parser.parse_args()
    try:
        if args.pick_wallpaper:
            pick_wallpaper()
            return 0
        if args.cycle_wallpaper:
            cycle_wallpaper()
            return 0
        if args.from_wallpaper is not None:
            wall = args.from_wallpaper or get_wallpaper()
            if not wall:
                raise ValueError('No current wallpaper; pass an image path')
            apply(wallpaper_profile(Path(wall)), reload=not args.no_reload)
            return 0
        parser.print_help(sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
