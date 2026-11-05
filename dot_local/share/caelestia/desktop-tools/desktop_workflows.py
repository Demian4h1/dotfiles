#!/usr/bin/env python3
"""On-demand terminal, focus, and screenshot text helpers."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

HOME = Path.home()
CONFIG = HOME / '.config/caelestia/desktop-tools/workflows.json'
STATE = HOME / '.local/state/caelestia/desktop-tools'
APP_ID = 'desktop-dropdown'
WORKSPACE = 'special:dropdown'


def notify(message: str, *, error: bool = False) -> None:
    if shutil.which('notify-send'):
        try:
            subprocess.run(['notify-send', '--app-name=Desktop', '--expire-time=3000',
                            '--urgency=normal', '--icon=' + ('dialog-error' if error else 'edit-copy'),
                            '--', 'Desktop tools', message], capture_output=True, timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            pass


def run(command: list[str], **kwargs) -> subprocess.CompletedProcess:
    result = subprocess.run(command, capture_output=True, timeout=kwargs.pop('timeout', 10), **kwargs)
    if result.returncode:
        details = result.stderr
        if isinstance(details, bytes):
            details = details.decode(errors='replace')
        raise RuntimeError(f'{command[0]} failed: {details.strip() or "command unavailable in this session"}')
    return result


@contextmanager
def single_instance(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, 'w') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def clients() -> list[dict]:
    data = json.loads(run(['hyprctl', '-j', 'clients'], text=True).stdout)
    if not isinstance(data, list):
        raise ValueError('Hyprland did not return a window list')
    return data


def dispatch(code: str) -> None:
    response = run(['hyprctl', 'dispatch', code], text=True).stdout.strip()
    if response != 'ok':
        raise RuntimeError('Hyprland rejected the terminal action: ' + response)


def dropdown() -> None:
    with single_instance(STATE / 'dropdown.lock') as acquired:
        if not acquired:
            return
        window = next((c for c in clients() if c.get('class') == APP_ID), None)
        if window is None:
            # Launch as an argument array; no shell interpolation or command injection.
            with (STATE / 'dropdown.log').open('a') as log:
                process = subprocess.Popen(['foot', '--app-id=' + APP_ID, '--title=Drop-down Terminal',
                                            '--working-directory=' + str(HOME)],
                                           stdout=subprocess.DEVNULL, stderr=log, start_new_session=True)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                window = next((c for c in clients() if c.get('class') == APP_ID), None)
                if window is not None:
                    break
                if process.poll() is not None:
                    raise RuntimeError('The terminal could not start; see ' + str(STATE / 'dropdown.log'))
                time.sleep(0.05)
            else:
                raise RuntimeError('The terminal did not appear in Hyprland; try the shortcut again')
        if window.get('workspace', {}).get('name') != WORKSPACE:
            # A manually moved terminal is returned to its dedicated workspace.
            address = window.get('address', '')
            if not re.fullmatch(r'0x[0-9a-fA-F]+', address):
                raise ValueError('Hyprland returned an invalid window address')
            dispatch('hl.dsp.window.move({ window = "address:' + address +
                     '", workspace = "special:dropdown", follow = false })')
        dispatch('hl.dsp.workspace.toggle_special("dropdown")')


def focus(action: str) -> None:
    method = {'toggle': 'toggleDnd', 'on': 'enableDnd', 'off': 'disableDnd', 'status': 'isDndEnabled'}[action]
    result = run(['caelestia', 'shell', 'notifs', method], text=True)
    if action == 'status':
        print(result.stdout.strip())
    # Caelestia supplies its own visible DND toast and quick-settings indicator.


def available_languages() -> list[str]:
    result = run(['tesseract', '--list-langs'], text=True)
    return [line.strip() for line in result.stdout.splitlines()
            if re.fullmatch(r'[A-Za-z0-9_/-]+', line.strip()) and line.strip() != 'osd']


def ocr_settings(language: str | None = None) -> tuple[str, int]:
    config = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    languages = language.split('+') if language else config.get('ocrLanguages', ['eng'])
    if not isinstance(languages, list) or not languages or not all(
            isinstance(item, str) and re.fullmatch(r'[A-Za-z0-9_/-]+', item) and not item.startswith('/')
            and '..' not in item for item in languages):
        raise ValueError('ocrLanguages must contain Tesseract language names, such as eng')
    installed = available_languages()
    missing = set(languages) - set(installed)
    if missing:
        raise ValueError('OCR language data is not installed: ' + ', '.join(sorted(missing)) +
                         '. Available: ' + ', '.join(installed))
    psm = config.get('ocrPageSegmentation', 6)
    if type(psm) is not int or not 3 <= psm <= 13:
        raise ValueError('ocrPageSegmentation must be an integer between 3 and 13')
    return '+'.join(languages), psm


def capture_region() -> bytes | None:
    selection = subprocess.run(['slurp'], capture_output=True, text=True)
    if selection.returncode == 1:
        return None
    if selection.returncode:
        raise RuntimeError('Could not select a screen region: ' + selection.stderr.strip())
    geometry = selection.stdout.strip()
    if not geometry:
        return None
    if not re.fullmatch(r'-?\d+,-?\d+ [1-9]\d*x[1-9]\d*', geometry):
        raise ValueError('The screen selector returned an invalid region')
    return run(['grim', '-g', geometry, '-']).stdout


def recognize(image: bytes, language: str, psm: int) -> str:
    result = run(['tesseract', 'stdin', 'stdout', '-l', language, '--psm', str(psm)],
                 input=image, timeout=60)
    return result.stdout.decode('utf-8').replace('\x0c', '').strip()


def ocr(args) -> None:
    if args.list_languages:
        print('\n'.join(available_languages()))
        return
    language, psm = ocr_settings(args.language)
    if args.check:
        required = ['slurp', 'grim', 'tesseract', 'wl-copy']
        missing = [name for name in required if not shutil.which(name)]
        if missing:
            raise ValueError('Missing tools: ' + ', '.join(missing))
        print(f'OCR ready: language={language}, page segmentation={psm}')
        return
    with single_instance(STATE / 'ocr.lock') as acquired:
        if not acquired:
            return
        image = args.image.read_bytes() if args.image else capture_region()
        if image is None:
            return
        text = recognize(image, language, psm)
        if args.stdout:
            if text:
                print(text)
        elif text:
            run(['wl-copy', '--type', 'text/plain;charset=utf-8'], input=text.encode())
            notify('Text copied to clipboard')
        else:
            notify('No text found; clipboard unchanged')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    modes.add_parser('dropdown', help='show or hide the same terminal')
    focus_parser = modes.add_parser('focus', help='control Caelestia do-not-disturb')
    focus_parser.add_argument('action', choices=['toggle', 'on', 'off', 'status'], default='toggle', nargs='?')
    ocr_parser = modes.add_parser('ocr', help='select a region and copy its text')
    ocr_parser.add_argument('--image', type=Path, help='recognize an existing image instead of selecting a region')
    ocr_parser.add_argument('--stdout', action='store_true', help='print text without changing the clipboard')
    ocr_parser.add_argument('--language', help='Tesseract language names, for example eng or eng+mon')
    ocr_parser.add_argument('--list-languages', action='store_true')
    ocr_parser.add_argument('--check', action='store_true', help='check dependencies and language data without capturing')
    args = parser.parse_args()
    try:
        if args.mode == 'dropdown':
            dropdown()
        elif args.mode == 'focus':
            focus(args.action)
        else:
            ocr(args)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        if not (getattr(args, 'stdout', False) or getattr(args, 'check', False) or args.mode == 'focus' and args.action == 'status'):
            notify(str(error), error=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
