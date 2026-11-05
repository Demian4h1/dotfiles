#!/usr/bin/env python3
"""Restore the preceding Caelestia bar layout, preserving other settings."""
from pathlib import Path
import json
import os
import tempfile


def main():
    base = Path(__file__).resolve().parent
    home = base.parents[3]
    backup = Path((base / 'bar-backup-path.txt').read_text().strip())
    for path in (home / '.config/caelestia/shell.json', base / 'shell.json'):
        old = json.loads((backup / path.relative_to(home)).read_text())
        current = json.loads(path.read_text())
        if 'bar' in old:
            current['bar'] = old['bar']
        else:
            current.pop('bar', None)
        descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
        try:
            with os.fdopen(descriptor, 'w') as stream:
                json.dump(current, stream, indent=4, ensure_ascii=False)
                stream.write('\n')
            os.chmod(name, path.stat().st_mode & 0o777)
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)
    print('Previous bar restored. Caelestia will reload its settings automatically.')


if __name__ == '__main__':
    main()
