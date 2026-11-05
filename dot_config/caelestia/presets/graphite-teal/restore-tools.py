#!/usr/bin/env python3
"""Undo the project picker and shortcut sheet without changing desktop styling."""
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile


def remove_section(text: str, start: str, end: str) -> str:
    return re.sub(r'\n?' + re.escape(start) + r'.*?' + re.escape(end) + r'\n?',
                  '\n', text, flags=re.DOTALL)


def write_text(path: Path, text: str) -> None:
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(text)
        os.chmod(name, path.stat().st_mode & 0o777)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='show changes without writing files')
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    home = base.parents[3]
    backup = Path((base / 'tools-backup-path.txt').read_text().strip())
    section_files = {
        home / '.config/caelestia/hypr-user.lua':
            ('-- BEGIN desktop-tools:', '-- END desktop-tools'),
        base / 'hypr-user.lua':
            ('-- BEGIN desktop-tools:', '-- END desktop-tools'),
        base / 'README.md':
            ('<!-- BEGIN desktop-tools -->', '<!-- END desktop-tools -->'),
    }
    entries = json.loads((backup / 'manifest.json').read_text())
    # Check the saved copies before changing anything.
    for entry in entries:
        path = Path(entry['path'])
        saved = backup / path.relative_to(home)
        if path not in section_files and entry['existed'] and not saved.exists():
            raise FileNotFoundError(f'Missing backup: {saved}')
    for entry in entries:
        path = Path(entry['path'])
        if path in section_files:
            if path.exists():
                before = path.read_text()
                after = remove_section(before, *section_files[path])
                if before != after:
                    print(f'Remove tool section: {path}')
                    if not args.dry_run:
                        write_text(path, after)
        elif entry['existed']:
            print(f'Restore: {path}')
            if not args.dry_run:
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup / path.relative_to(home), path)
        elif path.exists():
            print(f'Remove: {path}')
            if not args.dry_run:
                path.unlink()
    if not args.dry_run:
        if shutil.which('update-desktop-database'):
            subprocess.run(['update-desktop-database', str(home / '.local/share/applications')], check=True)
        print('Tools removed. Run hyprctl reload from your desktop.')


if __name__ == '__main__':
    main()
