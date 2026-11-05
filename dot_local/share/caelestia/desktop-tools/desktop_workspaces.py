#!/usr/bin/env python3
"""Feed numbered Waybar modules and switch workspaces with Hyprland's Lua API."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import select
import socket
import subprocess
import sys
import threading

HOME = Path.home()
CACHE = HOME / '.local/state/caelestia/topbar/workspaces'
EVENTS = {'workspace', 'workspacev2', 'focusedmon', 'focusedmonv2', 'createworkspacev2',
          'destroyworkspacev2', 'openwindow', 'closewindow', 'movewindow', 'movewindowv2',
          'urgent', 'configreloaded'}


def workspace_id(workspace):
    if not isinstance(workspace, dict):
        return None
    value = workspace.get('id')
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r'-?\d+', value):
        return int(value)
    name = workspace.get('name')
    if isinstance(name, str) and re.fullmatch(r'\d+', name):
        return int(name)
    return None


def workspace_rows(monitors, workspaces, count=9):
    monitors = [monitor for monitor in (monitors or []) if isinstance(monitor, dict)]
    monitor = next((m for m in monitors if m.get('focused')), monitors[0] if monitors else {})
    active = workspace_id(monitor.get('activeWorkspace'))
    occupied = set()
    for workspace in workspaces or []:
        number = workspace_id(workspace)
        if number is None:
            continue  # Incomplete or named-only records must not stop the bar.
        windows = workspace.get('windows', 0)
        if isinstance(windows, (int, float)) and windows > 0:
            occupied.add(number)
    return {number: {'text': str(number),
                     'class': 'active' if number == active else 'occupied' if number in occupied else 'empty',
                     'tooltip': 'Workspace ' + str(number)} for number in range(1, count + 1)}


def switch(number):
    if not 1 <= number <= 99:
        raise ValueError('Workspace number must be between 1 and 99')
    result = subprocess.run(['hyprctl', 'dispatch', f'hl.dsp.focus({{ workspace = {number} }})'],
                            capture_output=True, text=True, timeout=5)
    if result.returncode or result.stdout.strip() != 'ok':
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'Could not switch workspace')


class WorkspaceFeed:
    def __init__(self, query, on_error, cache=CACHE):
        self.query = query
        self.on_error = on_error
        self.cache = cache
        self.stopping = threading.Event()
        self.thread = None
        self.error = None
        self.last = {}

    def publish(self):
        self.cache.mkdir(parents=True, exist_ok=True, mode=0o700)
        rows = workspace_rows(self.query('monitors'), self.query('workspaces'))
        for number, data in rows.items():
            contents = json.dumps(data, ensure_ascii=False) + '\n'
            path = self.cache / f'{number}.jsonl'
            if contents != self.last.get(number) or not path.exists():
                # Append-only files let one tiny `tail -F` per button stream updates.
                # Reset on process start; active-session files grow only on state changes.
                append = number in self.last and path.exists() and path.stat().st_size < 1024 * 1024
                with path.open('a' if append else 'w') as stream:
                    stream.write(contents)
                self.last[number] = contents

    def start(self):
        self.publish()
        self.thread = threading.Thread(target=self.watch, name='workspace-feed', daemon=True)
        self.thread.start()

    def watch(self):
        try:
            signature = os.environ['HYPRLAND_INSTANCE_SIGNATURE']
            runtime = os.environ['XDG_RUNTIME_DIR']
            path = Path(runtime) / 'hypr' / signature / '.socket2.sock'
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(3)
                connection.connect(str(path))
                connection.settimeout(None)
                self.publish()  # Cover changes between the first snapshot and subscription.
                pending = ''
                while not self.stopping.is_set():
                    ready, _, _ = select.select([connection], [], [], 0.5)
                    if not ready:
                        continue
                    chunk = connection.recv(65536)
                    if not chunk:
                        raise RuntimeError('The Hyprland workspace connection closed')
                    pending += chunk.decode(errors='replace')
                    lines = pending.split('\n')
                    pending = lines.pop()
                    if any(line.split('>>', 1)[0] in EVENTS for line in lines):
                        self.publish()
        except (OSError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            if not self.stopping.is_set():
                self.error = str(error)
                self.on_error()

    def stop(self):
        self.stopping.set()
        if self.thread is not None:
            self.thread.join(timeout=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('number', type=int)
    args = parser.parse_args()
    try:
        switch(args.number)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
