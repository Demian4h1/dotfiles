#!/usr/bin/env python3
"""Manage the flat Waybar and hand off from Caelestia after its window opens."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from desktop_theme import atomic_write, write_files
from desktop_workspaces import WorkspaceFeed

HOME = Path.home()
MODULE = Path(__file__).resolve()
CONFIG = HOME / '.config/waybar/config.jsonc'
STYLE = HOME / '.config/waybar/style.css'
STATE = HOME / '.local/state/caelestia/topbar'
PREFERENCE = HOME / '.config/caelestia/themes/bar.json'
FALLBACK = HOME / '.config/caelestia/themes/fallback-bar.json'
SHELL_FILES = [HOME / '.config/caelestia/shell.json',
               HOME / '.config/caelestia/presets/graphite-teal/shell.json']


def read_json(path, fallback=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return fallback


def write_json(path, value):
    atomic_write(path, json.dumps(value, indent=2) + '\n')


def hypr_json(endpoint):
    result = subprocess.run(['hyprctl', '-j', endpoint], capture_output=True, text=True, timeout=3)
    if result.returncode:
        raise RuntimeError('Desktop IPC is unavailable. Run desktop-bar start in your Hyprland terminal.')
    return json.loads(result.stdout)


def process_record(pid):
    try:
        stat = Path(f'/proc/{pid}/stat').read_text().rpartition(')')[2].split()
        return {'pid': pid, 'start': stat[19]}
    except (OSError, IndexError):
        return {'pid': pid, 'start': None}


def owned_process(record, marker):
    if not isinstance(record, dict) or not isinstance(record.get('pid'), int) or record['pid'] <= 1:
        return False
    try:
        path = Path(f'/proc/{record["pid"]}')
        if path.stat().st_uid != os.getuid():
            return False
        args = (path / 'cmdline').read_bytes().decode().split('\0')
        return marker in args and record.get('start') is not None and process_record(record['pid'])['start'] == record['start']
    except (OSError, UnicodeError):
        return False


def snapshot_view():
    saved = []
    for path in SHELL_FILES:
        data = json.loads(path.read_text())
        bar = data.get('bar', {})
        border = data.get('border', {})
        saved.append({'path': str(path), 'excludedPresent': 'excludedScreens' in bar,
                      'excluded': bar.get('excludedScreens'),
                      'border': {key: {'present': key in border, 'value': border.get(key)}
                                 for key in ['thickness', 'rounding', 'smoothing']}})
    return saved


def change_view(saved, *, hide):
    files = {}
    for item in saved:
        path = Path(item['path'])
        if path not in SHELL_FILES:
            raise ValueError('Invalid shell handoff path')
        data = json.loads(path.read_text())
        bar = data.setdefault('bar', {})
        border = data.setdefault('border', {})
        if hide:
            # Caelestia recognizes regular expressions only when both anchors exist.
            bar['excludedScreens'] = ['^.*$']
            border.update(thickness=0, rounding=0, smoothing=0)
        else:
            if item['excludedPresent']:
                bar['excludedScreens'] = item['excluded']
            else:
                bar.pop('excludedScreens', None)
            for key, original in item['border'].items():
                if original['present']:
                    border[key] = original['value']
                else:
                    border.pop(key, None)
        files[path] = json.dumps(data, ensure_ascii=False, indent=4) + '\n'
    write_files(files)


def layer_names(config):
    entries = config if isinstance(config, list) else [config]
    return {item['name'] if isinstance(item.get('name'), str) else 'waybar'
            for item in entries if isinstance(item, dict)}


def layer_visible(data, pid, namespaces=None):
    if namespaces is None:
        namespaces = {'waybar'}
    if isinstance(data, dict):
        if data.get('namespace') in namespaces and data.get('pid', pid) == pid:
            return True
        return any(layer_visible(value, pid, namespaces) for value in data.values())
    if isinstance(data, list):
        return any(layer_visible(value, pid, namespaces) for value in data)
    return False


def restore_caelestia_bar():
    preference = read_json(PREFERENCE, {'enabled': True})
    return preference.get('restoreCaelestiaBar', True) is not False


def recover_view():
    if not restore_caelestia_bar():
        saved = snapshot_view()
        change_view(saved, hide=True)
        (STATE / 'view-before.json').unlink(missing_ok=True)
        return
    saved = read_json(STATE / 'view-before.json')
    if saved is None:
        current = snapshot_view()
        hidden = any(view.get('excluded') == ['^.*$'] and view['border']['thickness']['value'] == 0 for view in current)
        fallback = read_json(FALLBACK)
        if hidden and isinstance(fallback, list) and len(fallback) == len(SHELL_FILES):
            # Git snapshots can contain the runtime handoff while runtime caches
            # are absent. The portable fallback retains the original left bar.
            saved = [{**view, 'path': str(path)} for view, path in zip(fallback, SHELL_FILES)]
    if saved is not None:
        change_view(saved, hide=False)
        (STATE / 'view-before.json').unlink(missing_ok=True)


def run():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / 'run.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        hypr_json('monitors')
        # Recover the previous left bar after an interrupted earlier run.
        recover_view()
        supervisor = process_record(os.getpid())
        write_json(STATE / 'status.json', {'phase': 'starting'})
        write_json(STATE / 'supervisor.json', supervisor)
        child = None
        stopping = False
        saved = snapshot_view()
        namespaces = layer_names(json.loads(CONFIG.read_text()))

        def request_stop(_signum, _frame):
            nonlocal stopping
            stopping = True
            if child is not None and child.poll() is None:
                child.terminate()

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)
        feed = WorkspaceFeed(hypr_json, lambda: child.terminate() if child is not None and child.poll() is None else None)
        try:
            feed.start()
            with (STATE / 'waybar.log').open('a') as log:
                child = subprocess.Popen(['/usr/bin/waybar', '-c', str(CONFIG), '-s', str(STYLE)],
                                         stdout=log, stderr=log)
            write_json(STATE / 'waybar.json', {**process_record(child.pid), 'namespaces': sorted(namespaces)})
            deadline = time.monotonic() + 8
            layers = None
            while time.monotonic() < deadline:
                if stopping:
                    return
                if feed.error:
                    raise RuntimeError('Workspace status failed: ' + feed.error)
                if child.poll() is not None:
                    raise RuntimeError('Waybar could not start; see ' + str(STATE / 'waybar.log'))
                layers = hypr_json('layers')
                if layer_visible(layers, child.pid, namespaces):
                    break
                time.sleep(0.1)
            else:
                write_json(STATE / 'last-layers.json', layers)
                raise RuntimeError('Could not confirm Waybar\'s layer (' + ', '.join(sorted(namespaces)) +
                                   '); ' + ('the Caelestia bar is retained.' if restore_caelestia_bar()
                                            else 'the Caelestia bar remains disabled.') +
                                   ' Details: ' + str(STATE / 'last-layers.json'))
            if restore_caelestia_bar():
                write_json(STATE / 'view-before.json', saved)
            change_view(saved, hide=True)
            write_json(STATE / 'status.json', {'phase': 'running'})
            child.wait()
            if feed.error:
                raise RuntimeError('Workspace status failed: ' + feed.error)
            write_json(STATE / 'status.json', {'phase': 'stopped'})
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            write_json(STATE / 'status.json', {'phase': 'error', 'message': str(error)})
            print(str(error), file=sys.stderr)
        finally:
            feed.stop()
            if child is not None and child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            recover_view()
            for name in ['supervisor.json', 'waybar.json']:
                (STATE / name).unlink(missing_ok=True)


def start(*, reload=True):
    if read_json(PREFERENCE, {'enabled': True}).get('enabled') is False:
        print('Top bar is disabled. Use desktop-bar enable to select it again.')
        return
    hypr_json('monitors')  # No desktop files are changed when IPC is inaccessible.
    if reload:
        result = subprocess.run(['hyprctl', 'reload'], capture_output=True, text=True, timeout=5)
        if result.returncode:
            raise RuntimeError('Hyprland could not reload its new shortcuts')
    supervisor = read_json(STATE / 'supervisor.json')
    if owned_process(supervisor, str(MODULE)):
        print('Top bar is already running.')
        return
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / 'supervisor.log').open('a') as log:
        worker = subprocess.Popen([sys.executable, str(MODULE), 'run'],
                                  stdout=log, stderr=log, start_new_session=True)
    for _ in range(110):
        state = read_json(STATE / 'status.json', {})
        supervisor = read_json(STATE / 'supervisor.json')
        if state.get('phase') == 'running' and owned_process(supervisor, str(MODULE)):
            print('Flat top bar started. Super+Shift+T opens desktop themes.')
            return
        if worker.poll() is not None:
            raise RuntimeError(state.get('message', 'Top bar could not start; see ' + str(STATE / 'supervisor.log')))
        time.sleep(0.1)
    raise RuntimeError('Top bar is still starting; check desktop-bar status')


def stop():
    supervisor = read_json(STATE / 'supervisor.json')
    child = read_json(STATE / 'waybar.json')
    if (supervisor or child) and not owned_process(supervisor, str(MODULE)) and not owned_process(child, str(CONFIG)):
        try:
            layers = hypr_json('layers')
        except RuntimeError as error:
            raise RuntimeError('The bar process cannot be verified here. Run desktop-bar stop in your desktop terminal.') from error
        namespaces = set(child.get('namespaces', ['waybar'])) if isinstance(child, dict) else {'waybar'}
        if isinstance(child, dict) and isinstance(child.get('pid'), int) and layer_visible(layers, child['pid'], namespaces):
            raise RuntimeError('An active bar cannot be verified as this helper\'s process; no files were changed.')
    if owned_process(supervisor, str(MODULE)):
        os.kill(supervisor['pid'], signal.SIGTERM)
        for _ in range(80):
            if not owned_process(supervisor, str(MODULE)):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError('The top-bar supervisor has not exited yet')
    # An orphaned Waybar can outlive an interrupted supervisor.
    child = read_json(STATE / 'waybar.json')
    if owned_process(child, str(CONFIG)):
        os.kill(child['pid'], signal.SIGTERM)
        for _ in range(30):
            if not owned_process(child, str(CONFIG)):
                break
            time.sleep(0.1)
    recover_view()
    if restore_caelestia_bar():
        print('Top bar stopped; the previous Caelestia bar is restored.')
    else:
        print('Top bar stopped; the Caelestia bar remains disabled.')


def reload_style():
    child = read_json(STATE / 'waybar.json')
    if owned_process(child, str(CONFIG)):
        os.kill(child['pid'], signal.SIGUSR2)
        return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['start', 'run', 'stop', 'status', 'enable', 'disable'], default='start', nargs='?')
    parser.add_argument('--no-reload', action='store_true')
    args = parser.parse_args()
    try:
        if args.action == 'run':
            run()
        elif args.action in ['start', 'enable']:
            if args.action == 'enable':
                write_json(PREFERENCE, {'enabled': True})
            start(reload=not args.no_reload)
        elif args.action in ['stop', 'disable']:
            stop()
            if args.action == 'disable':
                write_json(PREFERENCE, {'enabled': False})
        else:
            running = owned_process(read_json(STATE / 'supervisor.json'), str(MODULE))
            print('running' if running else 'stopped')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
