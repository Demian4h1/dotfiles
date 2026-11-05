#!/usr/bin/env python3
"""Open and reuse a course's editor, terminal, notes, and browser workspace."""
from __future__ import annotations

import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import time

from desktop_tools import atomic_json, expand_path
from desktop_workflows import single_instance

HOME = Path.home()
CONFIG = HOME / '.config/caelestia/desktop-tools/courses.json'
STATE = HOME / '.local/state/caelestia/desktop-tools/courses'


def load_courses(path: Path = CONFIG, home: Path = HOME) -> list[dict]:
    if not path.exists():
        return []
    entries = json.loads(path.read_text()).get('courses')
    if not isinstance(entries, list):
        raise ValueError('courses.json must contain a courses list')
    result, ids, workspaces, directories = [], set(), set(), set()
    for entry in entries:
        if not isinstance(entry, dict) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', entry.get('id', '')):
            raise ValueError('Each course needs a simple unique id')
        if type(entry.get('workspace')) is not int or not 1 <= entry['workspace'] <= 99:
            raise ValueError('Course workspaces must be numbers from 1 to 99')
        if not isinstance(entry.get('directory'), str) or not isinstance(entry.get('label'), str):
            raise ValueError('Each course needs a directory and label')
        directory = expand_path(entry['directory'], home).resolve()
        notes_name = entry.get('notes', 'notes.md')
        if not isinstance(notes_name, str) or not notes_name or Path(notes_name).name != notes_name or notes_name in {'.', '..'}:
            raise ValueError('Course notes must be a filename inside the course directory')
        url = entry.get('browserUrl', directory.as_uri() + '/')
        if not isinstance(url, str) or not url.startswith(('https://', 'http://', 'file://')) or '\x00' in url:
            raise ValueError('Course browser URLs must use https, http, or file')
        if entry['id'] in ids or entry['workspace'] in workspaces or directory in directories:
            raise ValueError('Course ids, workspaces, and directories must be unique')
        ids.add(entry['id']); workspaces.add(entry['workspace']); directories.add(directory)
        result.append({**entry, 'directory': directory, 'notes': directory / notes_name, 'browserUrl': url})
    return result


def course_for(project: Path, courses: list[dict]) -> dict | None:
    # Nested repositories keep the normal project-picker behavior.
    return next((course for course in courses if project.resolve() == course['directory']), None)


def launch_plan(course: dict) -> list[dict]:
    directory, notes = course['directory'], course['notes']
    plan = []
    for role, suffix in (('editor', ['nvim', '--', str(directory)]),
                         ('terminal', []), ('notes', ['nvim', '--', str(notes)])):
        app_id = f'course-{course["id"]}-{role}'
        command = ['foot', '--app-id=' + app_id, '--title=' + course['label'] + ' · ' + role,
                   '--working-directory=' + str(directory), *suffix]
        plan.append({'role': role, 'class': app_id, 'command': command})
    plan.append({'role': 'browser', 'class': 'zen',
                 'command': ['zen-browser', '--new-window', course['browserUrl']]})
    return plan


def query_clients() -> list[dict]:
    result = subprocess.run(['hyprctl', '-j', 'clients'], capture_output=True, text=True, timeout=5)
    if result.returncode:
        raise RuntimeError('Open the course picker from your Hyprland desktop terminal')
    data = json.loads(result.stdout)
    if not isinstance(data, list):
        raise RuntimeError('Hyprland returned an invalid window list')
    return data


def dispatch(code: str) -> None:
    result = subprocess.run(['hyprctl', 'dispatch', code], capture_output=True, text=True, timeout=5)
    if result.returncode or result.stdout.strip() != 'ok':
        raise RuntimeError('Hyprland could not open the course workspace: ' + (result.stderr or result.stdout).strip())


def exec_code(command: list[str], workspace: int) -> str:
    # Quote the shell command and the Lua string separately.
    quoted = json.dumps(shlex.join(command), ensure_ascii=False)
    return f'hl.dsp.exec_cmd({quoted}, {{ workspace = "{workspace} silent" }})'


def valid_address(window: dict) -> str:
    address = window.get('address', '')
    if not re.fullmatch(r'0x[0-9a-fA-F]+', address):
        raise ValueError('Hyprland returned an invalid window address')
    return address


def locate(role: dict, windows: list[dict], saved: dict) -> dict | None:
    record = saved.get(role['role'], {})
    for window in windows:
        if window.get('address') == record.get('address') and window.get('pid') == record.get('pid') and window.get('class') == record.get('class'):
            return window
    if role['role'] != 'browser':
        return next((window for window in windows if window.get('class') == role['class']), None)
    # Recover a browser that finished opening after an earlier timeout.
    pending = saved.get('browser_pending')
    if pending:
        candidates = [window for window in windows
                      if 'zen' in window.get('class', '').lower()
                      and window.get('address') not in pending.get('before', [])]
        if len(candidates) == 1:
            return candidates[0]
    return None


def open_course(course: dict, state: Path = STATE) -> None:
    if not course['directory'].is_dir():
        raise ValueError('The course folder no longer exists')
    for executable in ('foot', 'nvim', 'zen-browser'):
        if not shutil.which(executable):
            raise ValueError('Required course application is unavailable: ' + executable)
    with single_instance(state / (course['id'] + '.lock')) as acquired:
        if not acquired:
            return
        windows = query_clients()  # Fail before creating notes or launching apps.
        record_path = state / (course['id'] + '.json')
        try:
            saved = json.loads(record_path.read_text())
        except (OSError, ValueError):
            saved = {}
        if not isinstance(saved, dict):
            saved = {}
        dispatch(f'hl.dsp.focus({{ workspace = {course["workspace"]} }})')
        for role in launch_plan(course):
            window = locate(role, windows, saved)
            if window is None:
                if role['role'] == 'notes':
                    try:
                        with course['notes'].open('x') as stream:
                            stream.write('# ' + course['label'] + '\n\n## Notes\n\n## Assignments\n\n')
                    except FileExistsError:
                        pass
                if role['role'] == 'browser':
                    pending = saved.get('browser_pending', {})
                    if pending and time.time() - pending.get('started', 0) < 30:
                        raise RuntimeError('The course browser is still opening. Select the course again in a moment.')
                    saved['browser_pending'] = {'before': [item.get('address') for item in windows], 'started': time.time()}
                    atomic_json(record_path, saved)
                try:
                    dispatch(exec_code(role['command'], course['workspace']))
                except RuntimeError:
                    if role['role'] == 'browser':
                        saved.pop('browser_pending', None)
                        atomic_json(record_path, saved)
                    raise
                deadline = time.monotonic() + 12
                while time.monotonic() < deadline:
                    windows = query_clients()
                    window = locate(role, windows, saved)
                    if window is not None:
                        break
                    time.sleep(0.1)
                else:
                    raise RuntimeError('The course ' + role['role'] + ' did not appear. Select the course again to continue.')
            address = valid_address(window)
            # Explicitly place browser windows too: an existing browser process
            # can handle --new-window without inheriting the exec workspace rule.
            if window.get('workspace', {}).get('id') != course['workspace']:
                dispatch('hl.dsp.window.move({ window = "address:' + address + '", workspace = ' +
                         str(course['workspace']) + ', follow = false })')
            saved[role['role']] = {key: window.get(key) for key in ('address', 'pid', 'class')}
            if role['role'] == 'browser':
                saved.pop('browser_pending', None)
            atomic_json(record_path, saved)
