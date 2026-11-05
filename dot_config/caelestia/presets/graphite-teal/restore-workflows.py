#!/usr/bin/env python3
"""Undo terminal, focus and OCR helpers while preserving earlier desktop changes."""
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import tempfile


def atomic_text(path: Path, text: str) -> None:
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
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    home = base.parents[3]
    backup = Path((base / 'workflows-backup-path.txt').read_text().strip())
    sections = {
        home / '.config/caelestia/hypr-user.lua': ('-- BEGIN desktop-workflows', '-- END desktop-workflows'),
        base / 'hypr-user.lua': ('-- BEGIN desktop-workflows', '-- END desktop-workflows'),
        base / 'README.md': ('<!-- BEGIN desktop-workflows -->', '<!-- END desktop-workflows -->'),
    }
    entries = json.loads((backup / 'manifest.json').read_text())
    for entry in entries:
        path = Path(entry['path'])
        if path not in sections and entry['existed']:
            if not (backup / path.relative_to(home)).is_file():
                raise FileNotFoundError('Missing saved file: ' + str(path))
    for entry in entries:
        path = Path(entry['path'])
        if path in sections:
            if path.exists():
                old = path.read_text()
                start, end = sections[path]
                new = re.sub(r'\n?' + re.escape(start) + '.*?' + re.escape(end) + r'\n?', '\n', old, flags=re.DOTALL)
                if old != new:
                    print('Remove workflow section: ' + str(path))
                    if not args.dry_run:
                        atomic_text(path, new)
        elif entry['existed']:
            print('Restore: ' + str(path))
            if not args.dry_run:
                atomic_text(path, (backup / path.relative_to(home)).read_text())
        elif path.exists():
            print('Remove: ' + str(path))
            if not args.dry_run:
                path.unlink()
    if not args.dry_run:
        print('Workflow helpers removed. Run hyprctl reload from your desktop. The Git backup remains available.')


if __name__ == '__main__':
    main()
