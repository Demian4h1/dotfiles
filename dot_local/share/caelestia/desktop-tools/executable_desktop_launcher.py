#!/usr/bin/env python3
"""Toggle Sherlock, the standalone application launcher."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time

HOME = Path.home()
CONFIG_DIR = HOME / '.config/sherlock'
CONFIG = CONFIG_DIR / 'config.toml'
RUNTIME_DIR = Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp')
PID_FILE = RUNTIME_DIR / f'desktop-launcher-{os.getuid()}.pid'
LOG_FILE = RUNTIME_DIR / f'desktop-launcher-{os.getuid()}.log'
SHERLOCK_LOCK = Path('/tmp/sherlock.lock')
SHERLOCK_DAEMON = Path('/tmp/sherlock_daemon.sock')
SHERLOCK = 'sherlock'


def sherlock_binary() -> str | None:
    """Return the Sherlock executable, preferring the local user install."""
    local = HOME / '.local/bin/sherlock'
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    return shutil.which(SHERLOCK)


def process_args(pid: int) -> list[str] | None:
    try:
        raw = Path(f'/proc/{pid}/cmdline').read_bytes()
    except OSError:
        return None
    return [part.decode(errors='replace') for part in raw.split(b'\0') if part]


def is_launcher_process(pid: int) -> bool:
    """Return whether pid is an owned Sherlock launcher process."""
    if pid <= 1:
        return False
    try:
        if Path(f'/proc/{pid}').stat().st_uid != os.getuid():
            return False
    except OSError:
        return False
    args = process_args(pid)
    if not args:
        return False
    return Path(args[0]).name == SHERLOCK


def _pid_if_launcher(path: Path) -> int | None:
    try:
        pid = int(path.read_text().strip())
    except (OSError, ValueError):
        return None
    return pid if is_launcher_process(pid) else None


def running_pid(pid_file: Path | None = None) -> int | None:
    """Return the live Sherlock PID tracked by this helper (or its lock file)."""
    path = pid_file if pid_file is not None else PID_FILE
    pid = _pid_if_launcher(path)
    if pid is not None:
        return pid
    if pid_file is None:
        # Sherlock keeps its own single-instance lock; use it to toggle an
        # instance that was started outside this wrapper as well.
        pid = _pid_if_launcher(SHERLOCK_LOCK)
        if pid is not None:
            return pid
    return None


def close(pid_file: Path | None = None) -> bool:
    path = pid_file if pid_file is not None else PID_FILE
    pid = running_pid(path)
    if pid is None:
        path.unlink(missing_ok=True)
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    else:
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline and is_launcher_process(pid):
            time.sleep(0.02)
        if is_launcher_process(pid):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    path.unlink(missing_ok=True)
    if pid_file is None:
        try:
            if SHERLOCK_LOCK.read_text().strip() == str(pid):
                SHERLOCK_LOCK.unlink(missing_ok=True)
        except OSError:
            pass
    return True


def show_payload(sub_menu: str = '') -> bytes:
    return json.dumps({'Show': sub_menu or 'all'}, separators=(',', ':')).encode()


def send_daemon(payload: bytes, timeout: float = 2.0) -> None:
    """Send one length-prefixed API message to the resident Sherlock process."""
    deadline = time.monotonic() + timeout
    last_error: OSError | None = None
    while time.monotonic() < deadline:
        if SHERLOCK_DAEMON.exists():
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.settimeout(0.5)
                    client.connect(str(SHERLOCK_DAEMON))
                    client.sendall(struct.pack('>I', len(payload)) + payload)
                    return
            except OSError as error:
                last_error = error
        time.sleep(0.02)
    message = 'Sherlock daemon did not accept a request'
    raise RuntimeError(message + (f': {last_error}' if last_error else ''))


def launcher_visible() -> bool:
    """Return whether Sherlock currently has a visible layer-shell surface."""
    try:
        result = subprocess.run(
            ['hyprctl', '-j', 'layers'], capture_output=True, text=True, timeout=2)
        layers = json.loads(result.stdout) if result.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return False

    def contains(node) -> bool:
        if isinstance(node, dict):
            if node.get('namespace') == 'sherlock':
                return True
            return any(contains(value) for value in node.values())
        if isinstance(node, list):
            return any(contains(value) for value in node)
        return False

    return contains(layers)


def launch(pid_file: Path | None = None, log_file: Path | None = None) -> int:
    binary = sherlock_binary()
    if not binary:
        raise RuntimeError('Sherlock is not installed (expected sherlock in PATH or ~/.local/bin)')
    if not CONFIG.is_file():
        raise RuntimeError(f'The Sherlock configuration is missing: {CONFIG}')
    pid_path = pid_file if pid_file is not None else PID_FILE
    log_path = log_file if log_file is not None else LOG_FILE
    env = os.environ.copy()
    for name in ('DESKTOP_LAUNCHER_QUERY', 'DESKTOP_LAUNCHER_CATEGORY'):
        env.pop(name, None)
    command = [binary, '--daemonize']
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open('ab') as log:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            env=env, start_new_session=True, close_fds=True,
        )
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(f'{process.pid}\n')
    return process.pid


def warm() -> int:
    """Start the hidden resident Sherlock process for the next open."""
    if running_pid() is None:
        launch()
    return 0


def toggle(sub_menu: str = '') -> int:
    if running_pid() is None:
        launch()
        send_daemon(show_payload(sub_menu))
        return 0
    if launcher_visible():
        send_daemon(b'"Close"')
        if not sub_menu:
            return 0
        time.sleep(0.05)
    send_daemon(show_payload(sub_menu))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sub-menu', default='', help='start Sherlock inside a sub-menu alias')
    parser.add_argument('--warm', action='store_true', help='preload Sherlock without showing it')
    args = parser.parse_args()
    try:
        if args.warm:
            return warm()
        return toggle(args.sub_menu)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
