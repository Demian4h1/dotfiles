#!/usr/bin/env python3
"""Restore the desktop files saved before adding the flat bar and theme picker."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    home = base.parents[3]
    backup = Path((base / 'topbar-backup-path.txt').read_text().strip())
    entries = [item for item in json.loads((backup / 'manifest.json').read_text())
               if not Path(item['path']).is_relative_to(home / 'Projects/desktop-dotfiles')]
    for item in entries:
        path = Path(item['path'])
        saved = backup / path.relative_to(home)
        if item['existed'] and not (saved.exists() or saved.is_symlink()):
            raise FileNotFoundError('Missing backup: ' + str(saved))
    if not args.dry_run:
        control = home / '.local/bin/desktop-bar'
        if control.exists():
            subprocess.run([str(control), 'disable'], check=True)
    for item in entries:
        path = Path(item['path'])
        print(('Restore: ' if item['existed'] else 'Remove: ') + str(path))
        if args.dry_run:
            continue
        if not item['existed']:
            path.unlink(missing_ok=True)
            continue
        saved = backup / path.relative_to(home)
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
        os.close(descriptor)
        temporary = Path(name)
        try:
            if saved.is_symlink():
                temporary.unlink()
                temporary.symlink_to(saved.readlink())
            else:
                shutil.copy2(saved, temporary)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    if not args.dry_run:
        subprocess.run(['update-desktop-database', str(home / '.local/share/applications')], check=True)
        print('Previous bar and colors restored. Run hyprctl reload and restart affected apps.')


if __name__ == '__main__':
    main()
