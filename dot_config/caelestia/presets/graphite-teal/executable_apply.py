#!/usr/bin/env python3
"""Apply the local Graphite + Teal appearance preset without restarting the shell."""
from pathlib import Path
import argparse
import configparser
import io
import json
import os
import re
import subprocess
import tempfile

BASE = Path(__file__).resolve().parent
USER_DIR = BASE.parents[3]
CONFIG = USER_DIR / '.config'
STATE = USER_DIR / '.local/state/caelestia'


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(text)
        os.chmod(temporary, path.stat().st_mode & 0o777 if path.exists() else 0o644)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def template(text, colours):
    for name, colour in colours.items():
        text = text.replace('{{ $' + name + ' }}', '#' + colour)
    if '{{' in text:
        raise ValueError('Unresolved palette fields')
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, help='render files under a temporary directory for validation')
    args = parser.parse_args()
    scheme = json.loads((BASE / 'scheme.json').read_text())
    colours = scheme['colours']
    if any(not re.fullmatch('[0-9a-fA-F]{6}', colour) for colour in colours.values()):
        raise ValueError('Invalid palette colour')
    # Import only the CLI's pure formatters; no external app hooks or service actions.
    from caelestia.utils.theme import gen_lua, gen_sequences
    from caelestia.utils.paths import templates_dir

    files = {
        CONFIG / 'caelestia/shell.json': (BASE / 'shell.json').read_text(),
        CONFIG / 'caelestia/shell-tokens.json': (BASE / 'shell-tokens.json').read_text(),
        CONFIG / 'caelestia/hypr-vars.lua': (BASE / 'hypr-vars.lua').read_text(),
        CONFIG / 'caelestia/hypr-user.lua': (BASE / 'hypr-user.lua').read_text(),
        CONFIG / 'hypr/scheme/current.lua': gen_lua(colours) + '\n',
        STATE / 'scheme.json': json.dumps(scheme, indent=2) + '\n',
        STATE / 'sequences.txt': gen_sequences(colours),
    }
    foot = configparser.ConfigParser(interpolation=None)
    foot.optionxform = str
    foot.read_string('[main]\n' + (CONFIG / 'foot/foot.ini').read_text())
    foot['main']['pad'] = '16x16'
    if not foot.has_section('colors-dark'):
        foot.add_section('colors-dark')
    foot['colors-dark'].update({'alpha':'1.0', 'blur':'no', 'background':colours['surface'],
        'foreground':colours['onSurface'], 'selection-background':colours['primaryContainer'],
        'selection-foreground':colours['onPrimaryContainer']})
    for index in range(8):
        foot['colors-dark'][f'regular{index}'] = colours[f'term{index}']
        foot['colors-dark'][f'bright{index}'] = colours[f'term{index+8}']
    buffer = io.StringIO()
    foot.write(buffer, space_around_delimiters=False)
    # Foot's top-level options have no section header.
    foot_text = buffer.getvalue().replace('[main]\n', '', 1)
    files[CONFIG / 'foot/foot.ini'] = foot_text
    gtk = template((templates_dir / 'gtk.css').read_text(), colours)
    gtk = gtk.replace('@define-color theme_selected_fg_color @primary;',
                      '@define-color theme_selected_fg_color #' + colours['primary'] + ';')
    thunar = template((templates_dir / 'thunar.css').read_text(), colours)
    for version in ('gtk-3.0', 'gtk-4.0'):
        files[CONFIG / version / 'gtk.css'] = gtk
        files[CONFIG / version / 'thunar.css'] = thunar
    files[CONFIG / 'gtk-3.0/colors.css'] = gtk.split('@import')[0]
    files[CONFIG / 'qtengine/caelestia.colors'] = template((templates_dir / 'qtdark.colors').read_text(), colours)

    if args.stage:
        for path, text in files.items():
            atomic_write(args.stage / path.relative_to(USER_DIR), text)
        print('Preset rendered for validation:', args.stage)
        return

    for path, text in files.items():
        atomic_write(path, text)

    theme = USER_DIR / '.local/bin/desktop-theme'
    if theme.exists():
        subprocess.run([str(theme), '--set', 'graphite-teal', '--keep-wallpaper', '--no-reload'], check=True)

    print('Graphite + Teal applied. Your selected wallpaper is preserved.')
    print('Run hyprctl reload on the desktop to refresh Hyprland. Open a new Foot window for its new settings.')


if __name__ == '__main__':
    main()
