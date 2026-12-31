#!/usr/bin/env python3
"""Quick actions modal for screenshots, recording, clipboard, and session tools."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
import sys

from desktop_tools import rofi_error, rofi_select

HOME = Path.home()
CONFIG_DIR = HOME / '.config/caelestia/desktop-tools'
THEME = CONFIG_DIR / 'actions.rasi'


@dataclass(frozen=True)
class Action:
    ident: str
    label: str
    icon: str


def notify(message: str, icon: str = 'audio-input-microphone', urgency: str = 'normal') -> None:
    if shutil.which('notify-send'):
        try:
            subprocess.run(['notify-send', '--app-name=Desktop', '--expire-time=3000',
                            '--urgency=' + urgency, '--icon=' + icon, '--', 'Quick actions', message],
                           capture_output=True, timeout=3)
        except (OSError, subprocess.SubprocessError):
            pass


def mic_muted() -> bool:
    try:
        result = subprocess.run(['wpctl', 'get-volume', '@DEFAULT_AUDIO_SOURCE@'],
                                capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and '[MUTED]' in result.stdout


def recording_active() -> bool:
    try:
        return subprocess.run(['pidof', 'gpu-screen-recorder'], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def quick_actions() -> list[Action]:
    muted = mic_muted()
    recording = recording_active()
    return [
        Action('screenshot-area', 'Screenshot  ·  area', 'camera-photo'),
        Action('screenshot-frozen', 'Screenshot  ·  frozen area', 'camera-photo'),
        Action('screenshot-full', 'Screenshot  ·  full screen', 'camera-photo'),
        Action('ocr', 'Copy text from screen (OCR)', 'edit-find'),
        Action('color', 'Pick a color', 'color-picker'),
        Action('microphone', 'Unmute microphone' if muted else 'Mute microphone',
               'microphone-sensitivity-muted' if muted else 'audio-input-microphone'),
        Action('record', 'Stop screen recording' if recording else 'Start screen recording',
               'media-playback-stop' if recording else 'media-record'),
        Action('clipboard', 'Clipboard history', 'edit-paste'),
        Action('emoji', 'Emoji picker', 'face-smile'),
        Action('wallpaper', 'Choose wallpaper', 'preferences-desktop-wallpaper'),
        Action('desktop-menu', 'Desktop menu', 'view-grid'),
        Action('lock', 'Lock screen', 'system-lock-screen'),
    ]


def spawn(command: list[str]) -> None:
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def toggle_microphone() -> None:
    result = subprocess.run(['wpctl', 'set-mute', '@DEFAULT_AUDIO_SOURCE@', 'toggle'],
                            capture_output=True, text=True, timeout=5)
    if result.returncode:
        raise RuntimeError('Could not toggle the microphone: ' +
                           (result.stderr.strip() or result.stdout.strip() or 'wpctl failed'))
    muted = mic_muted()
    notify('Microphone muted' if muted else 'Microphone unmuted',
           icon='microphone-sensitivity-muted' if muted else 'audio-input-microphone')


def run_action(ident: str) -> None:
    commands = {
        'screenshot-full': ['caelestia', 'screenshot', '-c'],
        'screenshot-area': ['caelestia', 'screenshot', '-c', 'region'],
        'screenshot-frozen': ['caelestia', 'screenshot', '-c', 'region'],
        'ocr': [str(HOME / '.local/bin/desktop-ocr')],
        'color': ['hyprpicker', '-a'],
        'clipboard': [str(HOME / '.local/bin/desktop-clipboard')],
        'emoji': ['caelestia', 'emoji', '-p'],
        'record': ['caelestia', 'record'],
        'wallpaper': [str(HOME / '.local/bin/desktop-wallpaper'), '--pick-wallpaper'],
        'desktop-menu': [str(HOME / '.local/bin/desktop-menu')],
        'lock': ['hyprctl', 'dispatch', 'global', 'caelestia:lock'],
    }
    if ident == 'microphone':
        toggle_microphone()
        return
    if ident not in commands:
        raise ValueError('Unknown quick action: ' + ident)
    spawn(commands[ident])


def run(query: str = '') -> None:
    actions = quick_actions()
    rows = [action.label + '\x00icon\x1f' + action.icon for action in actions]
    index = rofi_select(rows, THEME, 'Actions', 'Enter runs action · Esc closes', icons=True, query=query)
    if index is None:
        return
    run_action(actions[index].ident)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--query', default='', help='start with a search query')
    parser.add_argument('--list', action='store_true', help='list actions without opening the modal')
    args = parser.parse_args()
    try:
        if args.list:
            for action in quick_actions():
                print(action.label)
            return 0
        run(args.query)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        if not args.list:
            rofi_error(str(error), THEME)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
