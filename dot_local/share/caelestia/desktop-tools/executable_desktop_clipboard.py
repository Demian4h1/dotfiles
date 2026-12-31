#!/usr/bin/env python3
"""Search, preview, and restore clipboard history with a Rofi modal."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from desktop_tools import rofi_error, rofi_select

HOME = Path.home()
CONFIG_DIR = HOME / '.config/caelestia/desktop-tools'
THEME = CONFIG_DIR / 'clipboard.rasi'
CACHE = HOME / '.cache/caelestia/clipboard'
BINARY = re.compile(r'^\[\[\s*binary data\s+(.+?)\s+([A-Za-z0-9]+)\s+(\d+)x(\d+)\s*\]\]$')


@dataclass(frozen=True)
class Entry:
    raw: str
    ident: str
    preview: str

    @property
    def binary(self) -> bool:
        return self.preview.startswith('[[ binary data')


def clean_preview(text: str) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'[\x00-\x1f\x7f]+', ' ', text)).strip()


def truncate(text: str, limit: int = 110) -> str:
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


def parse_entries(text: str) -> list[Entry]:
    entries = []
    for line in text.splitlines():
        if not line.strip():
            continue
        ident, separator, preview = line.partition('\t')
        if not separator:
            continue
        entries.append(Entry(line, ident.strip(), preview.strip()))
    return entries


def label_for(entry: Entry) -> str:
    if entry.binary:
        match = BINARY.match(entry.preview)
        if match:
            size, _format, width, height = match.groups()
            return f'Image  ·  {width}×{height}  ·  {clean_preview(size)}'
        text = clean_preview(entry.preview.strip('[] '))
        return 'Binary  ·  ' + truncate(text or 'Clipboard data', 100)
    text = clean_preview(entry.preview) or 'Empty'
    return 'Text  ·  ' + truncate(text)


def list_entries() -> list[Entry]:
    try:
        result = subprocess.run(['cliphist', 'list'], capture_output=True, text=True, timeout=10)
    except FileNotFoundError as error:
        raise RuntimeError('cliphist is not installed') from error
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Could not read clipboard history')
    return parse_entries(result.stdout)


def decode_entry(entry: Entry) -> bytes:
    try:
        result = subprocess.run(['cliphist', 'decode'], input=(entry.raw + '\n').encode(),
                                capture_output=True, timeout=10)
    except FileNotFoundError as error:
        raise RuntimeError('cliphist is not installed') from error
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors='replace').strip() or 'Could not decode clipboard entry')
    return result.stdout


def thumbnail_for(entry: Entry, cache_dir: Path = CACHE) -> Path | None:
    if not entry.binary:
        return None
    key = hashlib.sha256(entry.raw.encode('utf-8', 'surrogatepass')).hexdigest()[:24]
    path = cache_dir / 'thumbs' / (key + '.png')
    if path.is_file():
        return path
    try:
        from PIL import Image, ImageOps

        data = decode_entry(entry)
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image).convert('RGB')
            thumbnail = ImageOps.fit(image, (240, 135), method=Image.Resampling.LANCZOS)
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
        os.close(descriptor)
        temporary = Path(name)
        try:
            thumbnail.save(temporary, 'PNG')
            os.chmod(temporary, 0o644)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return path
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return None


def build_rows(entries: list[Entry], cache_dir: Path = CACHE) -> list[str]:
    rows = []
    for entry in entries:
        if entry.binary:
            thumbnail = thumbnail_for(entry, cache_dir=cache_dir)
            icon = str(thumbnail) if thumbnail is not None else 'image-x-generic'
        else:
            icon = 'text-x-generic'
        rows.append(label_for(entry) + '\x00icon\x1f' + icon)
    return rows


def choose_entry(entries: list[Entry], *, delete: bool = False, query: str = '',
                 cache_dir: Path = CACHE) -> Entry | None:
    prompt = 'Delete clipboard item' if delete else 'Clipboard'
    message = 'Enter deletes item · Esc closes' if delete else 'Enter copies item · Esc closes'
    index = rofi_select(build_rows(entries, cache_dir=cache_dir), THEME, prompt, message,
                        icons=True, query=query)
    if index is None:
        return None
    return entries[index]


def copy_entry(entry: Entry) -> None:
    decoded = decode_entry(entry)
    subprocess.run(['wl-copy'], input=decoded, check=True, timeout=15)


def delete_entry(entry: Entry) -> None:
    try:
        subprocess.run(['cliphist', 'delete'], input=(entry.raw + '\n').encode(), check=True, timeout=10)
    except subprocess.CalledProcessError as error:
        raise RuntimeError('Could not delete the clipboard entry') from error


def run(*, delete: bool = False, query: str = '', cache_dir: Path = CACHE) -> None:
    entries = list_entries()
    if not entries:
        raise ValueError('Clipboard history is empty')
    entry = choose_entry(entries, delete=delete, query=query, cache_dir=cache_dir)
    if entry is None:
        return
    if delete:
        delete_entry(entry)
    else:
        copy_entry(entry)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('-d', '--delete', action='store_true', help='delete the chosen clipboard entry')
    parser.add_argument('--query', default='', help='start with a search query')
    parser.add_argument('--list', action='store_true', help='list clipboard entries without opening the modal')
    args = parser.parse_args()
    try:
        if args.list:
            for entry in list_entries():
                print(label_for(entry))
            return 0
        run(delete=args.delete, query=args.query)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        if not args.list:
            rofi_error(str(error), THEME)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
