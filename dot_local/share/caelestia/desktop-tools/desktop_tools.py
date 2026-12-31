#!/usr/bin/env python3
"""Small on-demand project and keyboard-shortcut menus for this desktop."""
from __future__ import annotations
import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

USER_HOME = Path.home()
CONFIG_DIR = USER_HOME / '.config/caelestia/desktop-tools'
MODULE_DIR = Path(__file__).resolve().parent
STATE_DIR = USER_HOME / '.local/state/caelestia/desktop-tools'
DEFAULT_CONFIG = {'roots': ['~/Projects', '~/learn', '~/cp', '~/Fall_2026'],
                  'extraProjects': ['~/accendlab-native'], 'scanHomeProjects': True,
                  'ignoreHomeNames': ['paru', 'yay'], 'maxDepth': 3}
MARKERS = {'.git', 'pyproject.toml', 'package.json', 'Cargo.toml', 'go.mod',
           'CMakeLists.txt', 'Makefile', 'pom.xml', 'build.gradle', 'build.gradle.kts',
           'mix.exs', 'composer.json', 'Gemfile', 'flake.nix', 'meson.build'}
IGNORED = {'node_modules', 'vendor', 'build', 'dist', 'target', 'venv', '__pycache__',
           'site-packages', 'coverage', 'out', 'Pods'}


def clean_label(value: str) -> str:
    return re.sub(r'[\x00-\x1f\x7f]', ' ', value).strip()


def atomic_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def expand_path(value: str, home: Path) -> Path:
    if value == '~': return home
    if value.startswith('~/'): return home / value[2:]
    return Path(os.path.expandvars(value)).expanduser()


def load_config(path: Path) -> dict:
    config = {**DEFAULT_CONFIG, **(json.loads(path.read_text()) if path.exists() else {})}
    for key in ('roots', 'extraProjects', 'ignoreHomeNames'):
        if not isinstance(config[key], list) or not all(isinstance(v, str) for v in config[key]):
            raise ValueError(f'{key} must be a list of folder names')
    if not isinstance(config['maxDepth'], int) or not 0 <= config['maxDepth'] <= 6:
        raise ValueError('maxDepth must be between 0 and 6')
    if not isinstance(config['scanHomeProjects'], bool):
        raise ValueError('scanHomeProjects must be true or false')
    return config


def is_project(path: Path) -> bool:
    return any((path / marker).exists() for marker in MARKERS)


def discover_projects(home: Path, config: dict, recent: list[str] | None = None) -> list[Path]:
    found: set[Path] = set()
    def add(path: Path) -> None:
        try:
            if path.is_dir(): found.add(path.resolve())
        except (OSError, RuntimeError):
            pass
    for extra in config['extraProjects']: add(expand_path(extra, home))
    if config['scanHomeProjects']:
        for path in home.iterdir():
            if not path.name.startswith('.') and path.name not in config['ignoreHomeNames'] and path.is_dir() and is_project(path):
                add(path)
    for root_name in config['roots']:
        root = expand_path(root_name, home)
        if not root.is_dir(): continue
        try: root = root.resolve()
        except (OSError, RuntimeError): continue
        for directory, children, _files in os.walk(root, followlinks=False):
            current = Path(directory)
            depth = len(current.relative_to(root).parts)
            children[:] = sorted(name for name in children if not name.startswith('.') and name not in IGNORED)
            if is_project(current):
                add(current)
                children[:] = []  # A repo/monorepo is one project, not every package within it.
            else:
                if depth == 0 and config['maxDepth'] > 0:
                    for name in children: add(current / name)
                if depth >= config['maxDepth']: children[:] = []
            if len(found) >= 500: break
    rank = {path: index for index, path in enumerate(recent or [])}
    return sorted(found, key=lambda p: (rank.get(str(p), 10_000), p.name.casefold(), str(p)))


def project_label(path: Path, home: Path) -> str:
    try: location = '~/' + str(path.relative_to(home))
    except ValueError: location = str(path)
    return clean_label(f'{path.name}  ·  {location}')


def launch_spec(project: Path, home: Path) -> dict:
    project = project.expanduser().resolve()
    if not project.is_dir(): raise ValueError('The selected project folder no longer exists')
    launcher = home / '.local/bin/nvim-desktop'
    if not launcher.is_file() or not os.access(launcher, os.X_OK):
        raise ValueError('The Neovim desktop launcher is unavailable')
    return {'command': [str(launcher), str(project)], 'cwd': str(project)}


def read_recent(state_dir: Path) -> list[str]:
    try:
        data = json.loads((state_dir / 'recent-projects.json').read_text())
        return [p for p in data if isinstance(p, str)] if isinstance(data, list) else []
    except (OSError, ValueError): return []


def remember_project(project: Path, state_dir: Path) -> None:
    path = str(project.resolve())
    recent = [path] + [item for item in read_recent(state_dir) if item != path]
    atomic_json(state_dir / 'recent-projects.json', recent[:30])


@dataclass(frozen=True)
class Shortcut:
    key: str
    description: str
    group: str
    raw_key: str


DESCRIPTIONS = {
    'kbTerminal': ('Apps', 'Open terminal'), 'kbBrowser': ('Apps', 'Open Zen Browser'),
    'kbEditor': ('Apps', 'Open Neovim'), 'kbFileExplorer': ('Apps', 'Open file manager'),
    'kbAudioSettings': ('Apps', 'Open audio settings'),
    'kbLauncher': ('Desktop', 'Open app launcher'), 'kbSession': ('Desktop', 'Open power/session menu'),
    'kbShowSidebar': ('Desktop', 'Open notifications sidebar'), 'kbClearNotifs': ('Desktop', 'Clear notifications'),
    'kbShowPanels': ('Desktop', 'Toggle desktop panels'), 'kbLock': ('Desktop', 'Lock screen'),
    'kbRestoreLock': ('Desktop', 'Start shell and lock screen'), 'kbSleep': ('Desktop', 'Suspend'),
    'kbWindowCycleNext': ('Windows', 'Next window in group'), 'kbWindowCyclePrev': ('Windows', 'Previous window in group'),
    'kbWindowGroupCycleNext': ('Windows', 'Next window group'), 'kbWindowGroupCyclePrev': ('Windows', 'Previous window group'),
    'kbUngroup': ('Windows', 'Ungroup window'), 'kbToggleGroup': ('Windows', 'Toggle window grouping'),
    'kbGroupLockActive': ('Windows', 'Lock window group'), 'kbMoveWindow': ('Windows', 'Move window'),
    'kbResizeWindow': ('Windows', 'Resize window'), 'kbCenterWindow': ('Windows', 'Center window'),
    'kbNormalizeWindow': ('Windows', 'Restore normal window size'), 'kbWindowPip': ('Windows', 'Picture-in-picture window'),
    'kbPinWindow': ('Windows', 'Pin window'), 'kbWindowFullscreen': ('Windows', 'Toggle fullscreen'),
    'kbWindowIncreaseWidth': ('Windows', 'Make window wider'), 'kbWindowDecreaseWidth': ('Windows', 'Make window narrower'),
    'kbWindowIncreaseHeight': ('Windows', 'Make window taller'), 'kbWindowDecreaseHeight': ('Windows', 'Make window shorter'),
    'kbWindowBorderedFullscreen': ('Windows', 'Toggle maximized window'),
    'kbToggleWindowFloating': ('Windows', 'Toggle floating window'), 'kbCloseWindow': ('Windows', 'Close window'),
    'kbSpecialWs': ('Workspaces', 'Toggle special workspace'), 'kbSystemMonitorWs': ('Workspaces', 'Open system monitor workspace'),
    'kbMusicWs': ('Workspaces', 'Open music workspace'), 'kbCommunicationWs': ('Workspaces', 'Open communication workspace'),
    'kbTodoWs': ('Workspaces', 'Open to-do workspace'),
    'kbNextWs': ('Workspaces', 'Next workspace'), 'kbPrevWs': ('Workspaces', 'Previous workspace'),
    'kbNextWsGroup': ('Workspaces', 'Next workspace group'), 'kbPrevWsGroup': ('Workspaces', 'Previous workspace group'),
    'kbMoveWinToWsNext': ('Workspaces', 'Move window to next workspace'),
    'kbMoveWinToWsPrev': ('Workspaces', 'Move window to previous workspace'),
    'kbMoveWinToWsSpecial': ('Workspaces', 'Move window to special workspace'),
    'kbMoveWinFromWsSpecial': ('Workspaces', 'Return window from special workspace'),
    'kbScreenshot': ('Capture', 'Take screenshot'), 'kbScreenshotFreeze': ('Capture', 'Freeze screen and capture'),
    'kbScreenshotRegion': ('Capture', 'Capture a screen region'), 'kbRecord': ('Capture', 'Record screen'),
    'kbRecordSound': ('Capture', 'Record screen with audio'), 'kbRecordRegion': ('Capture', 'Record a screen region'),
    'kbColorPicker': ('Capture', 'Pick a color'),
    'kbMediaToggle': ('Media', 'Play/pause media'), 'kbMediaNext': ('Media', 'Next track'),
    'kbMediaPrev': ('Media', 'Previous track'), 'kbMediaStop': ('Media', 'Stop media'),
    'kbVolumeMute': ('Media', 'Mute/unmute audio'),
    'kbClipboard': ('Clipboard', 'Open clipboard history'), 'kbClipboardDel': ('Clipboard', 'Delete clipboard entries'),
    'kbClipboardPasteLatest': ('Clipboard', 'Paste latest clipboard item'), 'kbEmoji': ('Clipboard', 'Open emoji picker'),
}
RANGES = {'kbGoToWs': 'Focus workspace 1–10', 'kbGoToWsGroup': 'Focus workspace group 1–10',
          'kbMoveWinToWs': 'Move window to workspace 1–10', 'kbMoveWinToWsGroup': 'Move window to workspace group 1–10',
          'kbMoveWinToWsSilent': 'Move window without switching workspace'}
LITERALS = {
    'CTRL+SUPER+SHIFT+R': ('Desktop', 'Stop Caelestia shell'),
    'CTRL+SUPER+ALT+R': ('Desktop', 'Restart Caelestia shell'),
    'SUPER+mouse:272': ('Windows', 'Drag window with left mouse button'),
    'SUPER+mouse:273': ('Windows', 'Resize window with right mouse button'),
    'SUPER+ALT+F12': ('Desktop', 'Show a test notification'),
    'XF86MonBrightnessUp': ('Media', 'Increase brightness'), 'XF86MonBrightnessDown': ('Media', 'Decrease brightness'),
    'XF86AudioPlay': ('Media', 'Play/pause media'), 'XF86AudioPause': ('Media', 'Play/pause media'),
    'XF86AudioNext': ('Media', 'Next track'), 'XF86AudioPrev': ('Media', 'Previous track'),
    'XF86AudioStop': ('Media', 'Stop media'), 'XF86AudioMute': ('Media', 'Mute/unmute audio'),
    'XF86AudioMicMute': ('Media', 'Mute/unmute microphone'),
    'XF86AudioRaiseVolume': ('Media', 'Increase volume'), 'XF86AudioLowerVolume': ('Media', 'Decrease volume'),
}


def flatten_keys(value):
    if isinstance(value, str):
        if value.strip(): yield value
    elif isinstance(value, (list, tuple)):
        for item in value: yield from flatten_keys(item)


def normalized_key(key: str) -> str:
    return re.sub(r'\s+', '', key).lower()


def pretty_key(key: str) -> str:
    if normalized_key(key) == 'super+super_l': return 'Super (tap)'
    substitutions = {'SUPER': 'Super', 'CTRL': 'Ctrl', 'ALT': 'Alt', 'SHIFT': 'Shift',
                     'TAB': 'Tab', 'Return': 'Enter', 'Page_Down': 'Page Down', 'Page_Up': 'Page Up',
                     'Slash': '/', 'Backslash': '\\', 'Comma': ',', 'Period': '.', 'grave': '`',
                     'Minus': '-', 'Equal': '=', 'mouse_down': 'Wheel↓', 'mouse_up': 'Wheel↑',
                     'mouse:272': 'Left drag', 'mouse:273': 'Right drag'}
    return '+'.join(substitutions.get(part.strip(), part.strip().replace('_', ' ')) for part in key.split('+'))


def build_shortcuts(data: dict) -> list[Shortcut]:
    items: list[Shortcut] = []
    seen = set()
    def add(raw, description, group):
        token = normalized_key(raw)
        if token in seen: return
        seen.add(token)
        items.append(Shortcut(pretty_key(raw), description, group, raw))
    for entry in sorted(data['variables'], key=lambda e: e['variable']):
        name = entry['variable']
        description = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', name.removeprefix('kb')).replace('Ws', 'workspace')
        group, description = DESCRIPTIONS.get(name, ('Workspaces' if 'Ws' in name else 'Windows', description))
        for key in flatten_keys(entry['keys']):
            if name in RANGES: add(key + ' + 1…0', RANGES[name], 'Workspaces')
            else: add(key, description, group)
    for raw in data['literals']:
        group, description = LITERALS.get(re.sub(r'\s+', '', raw), ('Other', 'Custom shortcut'))
        if description != 'Custom shortcut': add(raw, description, group)
    for entry in data['custom']: add(entry['key'], entry['description'], entry.get('group', 'Tools'))
    if data.get('layoutToggle'):
        layouts = data.get('layouts', '').upper().replace(',', '/')
        add('ALT + SHIFT', 'Switch keyboard layout' + (f' ({layouts})' if layouts else ''), 'Desktop')
    groups = ['Apps', 'Tools', 'Desktop', 'Windows', 'Workspaces', 'Capture', 'Clipboard', 'Media', 'Other']
    return sorted(items, key=lambda item: (groups.index(item.group) if item.group in groups else 99, item.description, item.key))


def load_shortcuts(home: Path = USER_HOME) -> list[Shortcut]:
    result = subprocess.run(['lua', str(MODULE_DIR / 'read-shortcuts.lua'), str(home)],
                            capture_output=True, text=True, timeout=5)
    if result.returncode: raise ValueError('Could not read the current Hyprland shortcut settings: ' + result.stderr.strip())
    return build_shortcuts(json.loads(result.stdout))


def rofi_select(rows: list[str], theme: Path, prompt: str, message: str, *,
                icons: bool = False, query: str = '') -> int | None:
    command = ['rofi', '-no-config', '-theme', str(theme), '-dmenu', '-i', '-no-custom',
               '-format', 'i', '-p', prompt, '-mesg', message]
    if icons:
        command += ['-show-icons', '-icon-theme', 'Papirus-Dark',
                    '-fallback-icon-themes', 'Papirus,Adwaita,hicolor']
    if query:
        command += ['-filter', query]
    result = subprocess.run(command, input='\n'.join(rows), capture_output=True, text=True)
    if result.returncode == 1 or result.returncode < 0: return None  # Escape, click outside, or pkill.
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or 'The menu could not be opened')
    try: selected = int(result.stdout.strip())
    except ValueError as error: raise ValueError('The menu returned an invalid selection') from error
    if not 0 <= selected < len(rows): raise ValueError('The selected item is no longer available')
    return selected


def rofi_error(message: str, theme: Path) -> None:
    if shutil.which('rofi'):
        subprocess.run(['rofi', '-no-config', '-theme', str(theme), '-e', str(message)], check=False)


def choose(rows: list[str], prompt: str, message: str, query: str = '') -> int | None:
    return rofi_select([clean_label(row) for row in rows], CONFIG_DIR / 'menu.rasi',
                       prompt, message, query=query)


def run_projects(args) -> None:
    from desktop_courses import course_for, launch_plan, load_courses, open_course

    config = load_config(CONFIG_DIR / 'projects.json')
    projects = discover_projects(USER_HOME, config, read_recent(STATE_DIR))
    courses = load_courses(CONFIG_DIR / 'courses.json', USER_HOME)
    projects = list(dict.fromkeys([*[course['directory'] for course in courses if course['directory'].is_dir()], *projects]))
    if args.query and (args.list or args.dry_run):
        projects = [p for p in projects if args.query.casefold() in project_label(p, USER_HOME).casefold()]
    if args.list or (args.dry_run and not args.select):
        rows = [{'name': p.name, 'path': str(p), 'label': project_label(p, USER_HOME)} for p in projects]
        print(json.dumps(rows, ensure_ascii=False, indent=2) if args.json or args.dry_run else '\n'.join(r['label'] for r in rows))
        return
    if args.select:
        project = expand_path(args.select, USER_HOME)
    else:
        if not projects: raise ValueError('No project folders found. Add folders to the project picker settings.')
        labels = []
        for path in projects:
            course = course_for(path, courses)
            labels.append(course['label'] + '  ·  workspace ' + str(course['workspace'])
                          if course else project_label(path, USER_HOME))
        selected = choose(labels, 'Projects / Courses', 'Enter opens project or course workspace · Esc closes', args.query)
        if selected is None: return
        project = projects[selected]
    course = course_for(project, courses)
    if course:
        if args.dry_run:
            print(json.dumps({'course': course['label'], 'workspace': course['workspace'],
                              'notes': str(course['notes']), 'applications': launch_plan(course)}, ensure_ascii=False, indent=2))
        else:
            open_course(course)
            remember_project(project, STATE_DIR)
        return
    spec = launch_spec(project, USER_HOME)
    if args.dry_run:
        print(json.dumps(spec, ensure_ascii=False, indent=2)); return
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE_DIR / 'launcher.log').open('a') as log:
        subprocess.Popen(spec['command'], cwd=spec['cwd'], stdout=subprocess.DEVNULL,
                         stderr=log, start_new_session=True)
    remember_project(project, STATE_DIR)


def run_shortcuts(args) -> None:
    entries = load_shortcuts()
    if args.query and (args.list or args.dry_run):
        words = args.query.casefold().split()
        entries = [e for e in entries if all(w in f'{e.key} {e.description} {e.group}'.casefold() for w in words)]
    if args.list or args.dry_run:
        print(json.dumps([asdict(e) for e in entries], ensure_ascii=False, indent=2) if args.json or args.dry_run
              else '\n'.join(f'{e.key:26} {e.description}' for e in entries))
        return
    selected = choose([f'{e.key}  ·  {e.description}' for e in entries], 'Shortcuts', 'Enter copies shortcut · Esc closes', args.query)
    if selected is not None:
        subprocess.run(['wl-copy', '--type', 'text/plain'], input=entries[selected].key, text=True, check=True, timeout=5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['projects', 'shortcuts'])
    parser.add_argument('--list', action='store_true', help='list entries without opening a menu')
    parser.add_argument('--json', action='store_true', help='print entries as JSON with --list')
    parser.add_argument('--query', default='', help='start with a search query')
    parser.add_argument('--select', metavar='DIRECTORY', help='open a project folder directly')
    parser.add_argument('--dry-run', action='store_true', help='inspect entries/launch arguments without opening apps or copying anything')
    args = parser.parse_args()
    if args.mode == 'shortcuts' and args.select: parser.error('--select is only for projects')
    try:
        (run_projects if args.mode == 'projects' else run_shortcuts)(args)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        if not args.list and not args.dry_run and shutil.which('rofi'):
            subprocess.run(['rofi', '-no-config', '-theme', str(CONFIG_DIR / 'menu.rasi'), '-e', str(error)], check=False)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
