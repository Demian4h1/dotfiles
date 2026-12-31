#!/usr/bin/env python3
"""Prepare, enable, or restore the local minimal Caelestia lock layout."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HOME = Path.home()
SOURCE = Path(__file__).resolve().parent
SYSTEM = Path('/etc/xdg/quickshell/caelestia')
GENERATED = HOME / '.local/share/caelestia/lock-theme-shell'
LINK = HOME / '.config/caelestia/shell-root/quickshell/caelestia'
STATE = HOME / '.local/state/caelestia/lock-theme'
FILES = [HOME / '.config/caelestia/shell.json']


def minimal_surface(source):
    # Limit this patch to geometry. Fail before activation if upstream changes.
    changes = {
        '    required property Pam pam\n': '''    required property Pam pam

    readonly property real minimalScale: Math.max(0.85, Math.min(1.1, (screen?.height ?? 1080) / 1080))
    readonly property int minimalWidth: Math.min((screen?.width ?? 1920) - 48, 440 * minimalScale)
    readonly property int minimalHeight: Math.min((screen?.height ?? 1080) - 48, Math.max(340 * minimalScale, content.implicitHeight + 64 * minimalScale))
''',
        'to: (root.screen?.height ?? 0) * lockContent.Tokens.sizes.lock.heightMult * lockContent.Tokens.sizes.lock.ratio': 'to: root.minimalWidth',
        'to: (root.screen?.height ?? 0) * lockContent.Tokens.sizes.lock.heightMult': 'to: root.minimalHeight',
        'width: (root.screen?.height ?? 0) * Tokens.sizes.lock.heightMult * Tokens.sizes.lock.ratio - Tokens.padding.extraLargeIncreased': 'width: root.minimalWidth - Tokens.padding.extraLargeIncreased',
        'height: (root.screen?.height ?? 0) * Tokens.sizes.lock.heightMult - Tokens.padding.extraLargeIncreased': 'height: root.minimalHeight - Tokens.padding.extraLargeIncreased',
        '        readonly property int radius: size / 4 * Tokens.rounding.scale\n': '''        readonly property int radius: size / 4 * Tokens.rounding.scale

        Binding {
            target: lockContent
            property: "implicitWidth"
            value: root.minimalWidth
            when: !initAnim.running && !unlockAnim.running
            restoreMode: Binding.RestoreNone
        }

        Binding {
            target: lockContent
            property: "implicitHeight"
            value: root.minimalHeight
            when: !initAnim.running && !unlockAnim.running
            restoreMode: Binding.RestoreNone
        }
''',
    }
    for before, after in changes.items():
        if source.count(before) != 1:
            raise ValueError('Installed lock surface changed; review the minimal sizing patch before applying')
        source = source.replace(before, after, 1)
    return source


def command(args):
    result = subprocess.run(args, capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip() or 'Command failed: ' + args[0])
    return result.stdout.strip()


def atomic_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(text)
        os.chmod(name, path.stat().st_mode & 0o777 if path.exists() else 0o644)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def write_json(path, data):
    atomic_text(path, json.dumps(data, ensure_ascii=False, indent=4) + '\n')


def overlay_tree(upstream, overrides, target, special=None, prefix=()):
    """Mirror upstream into target, copying local overrides and symlinking the rest."""
    target.mkdir(parents=True, exist_ok=True)
    names = {entry.name for entry in upstream.iterdir()}
    if overrides.is_dir():
        names |= {entry.name for entry in overrides.iterdir()}
    for name in sorted(names):
        source = upstream / name
        override = overrides / name
        relative = prefix + (name,)
        destination = target / name
        has_special = special and any(key[:len(relative)] == relative for key in special)
        if special and relative in special:
            shutil.copy2(special[relative], destination)
        elif override.is_file():
            shutil.copy2(override, destination)
        elif source.is_dir() and (override.is_dir() or has_special):
            overlay_tree(source, override, destination, special, relative)
        elif source.is_dir():
            destination.symlink_to(source, target_is_directory=True)
        elif override.is_dir():
            shutil.copytree(override, destination)
        elif source.exists():
            destination.symlink_to(source)


def prepare(output):
    if output.exists() and any(output.iterdir()):
        raise ValueError('Prepare needs an empty output folder: ' + str(output))
    output.mkdir(parents=True, exist_ok=True)
    for entry in SYSTEM.iterdir():
        if entry.name == 'shell.qml':
            shutil.copy2(entry, output / entry.name)
        elif entry.name not in ('modules', 'components'):
            (output / entry.name).symlink_to(entry, target_is_directory=entry.is_dir())
    overlay_tree(
        SYSTEM / 'components',
        SOURCE / 'components',
        output / 'components',
        special={('widgets', 'WallpaperImpl.qml'): SOURCE / 'WallpaperImpl.qml'},
    )
    shutil.copytree(SOURCE / 'shaders', output / 'shaders')
    modules = output / 'modules'
    modules.mkdir()
    for entry in (SYSTEM / 'modules').iterdir():
        if entry.name == 'lock':
            continue
        override = SOURCE / entry.name
        if override.is_dir():
            overlay_tree(entry, override, modules / entry.name)
        else:
            (modules / entry.name).symlink_to(entry, target_is_directory=entry.is_dir())
    lock = modules / 'lock'
    lock.mkdir()
    for entry in (SYSTEM / 'modules/lock').iterdir():
        target = lock / entry.name
        if entry.name == 'Content.qml':
            shutil.copy2(SOURCE / 'Content.qml', target)
        elif entry.name == 'LockSurface.qml':
            target.write_text(minimal_surface(entry.read_text()))
        elif entry.name == 'Lock.qml':
            shutil.copy2(entry, target)
        else:
            target.symlink_to(entry, target_is_directory=entry.is_dir())
    shutil.copy2(SOURCE / 'MinimalPanel.qml', lock / 'MinimalPanel.qml')
    for name in ('Lock.qml', 'Pam.qml', 'center/PasswordInput.qml', 'center/StateMessage.qml'):
        assert (lock / name).read_bytes() == (SYSTEM / 'modules/lock' / name).read_bytes()
    assert (output / 'assets/pam.d').resolve() == (SYSTEM / 'assets/pam.d').resolve()
    write_json(output / '.desktop-lock-theme.json', {'source': str(SYSTEM), 'layoutOnly': True})


def selector(path):
    return ['qs', '-c', 'caelestia'] if path is None else ['qs', '-p', str(path)]


def instances(path):
    output = command(selector(path) + ['list', '-j'])
    if output.startswith('No running instances'):
        return []
    data = json.loads(output)
    if not isinstance(data, list):
        raise ValueError('Unexpected shell instance list')
    return [(path, int(item['pid'])) for item in data]


def check_session():
    # Fail before writing files or selecting a new shell when IPC is unavailable.
    command(['hyprctl', '-j', 'monitors'])
    found = instances(SYSTEM)
    if owned_link():
        found += instances(None)
    found = list({pid: (path, pid) for path, pid in found}.values())
    for path, pid in found:
        status = command(selector(path) + ['ipc', '--pid', str(pid), 'call', 'lock', 'isLocked'])
        if status != 'false':
            raise RuntimeError('Unlock the session before changing its lock-screen layout')
    return found


def stop(found):
    for path, pid in found:
        status = command(selector(path) + ['ipc', '--pid', str(pid), 'call', 'lock', 'isLocked'])
        if status != 'false':
            raise RuntimeError('The session locked while preparing; unlock before trying again')
        command(selector(path) + ['kill', '--pid', str(pid)])
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        alive = False
        for _path, pid in found:
            try:
                os.kill(pid, 0)
                alive = True
            except ProcessLookupError:
                pass
        if not alive:
            return
        time.sleep(0.1)
    raise RuntimeError('The old shell has not exited; no lock layout was activated')


def start():
    command(['qs', '-c', 'caelestia', '-n', '-d'])
    for _ in range(30):
        try:
            output = command(['qs', '-c', 'caelestia', 'list', '-j'])
            if output.startswith('[') and json.loads(output):
                command(['qs', '-c', 'caelestia', 'ipc', 'call', 'lock', 'isLocked'])
                return
        except (RuntimeError, ValueError):
            pass  # The IPC handler may still be loading.
        time.sleep(0.1)
    raise RuntimeError('The shell did not start; restoring the preceding configuration')


def owned_link():
    return LINK.is_symlink() and LINK.resolve() == GENERATED.resolve()


def read_settings():
    previous = []
    for path in FILES:
        data = json.loads(path.read_text())
        parent = data.setdefault('sizes', {}) if path.name == 'shell-tokens.json' else data
        previous.append({'path': str(path), 'present': 'lock' in parent, 'value': parent.get('lock')})
    return previous


def change_settings(enable, saved=None):
    settings = json.loads((SOURCE / 'settings.json').read_text())
    for path in FILES:
        data = json.loads(path.read_text())
        parent = data.setdefault('sizes', {}) if path.name == 'shell-tokens.json' else data
        if enable:
            parent.setdefault('lock', {}).update(settings['sizes']['lock'] if path.name == 'shell-tokens.json' else settings['lock'])
        else:
            old = next(item for item in saved if item['path'] == str(path))
            if old['present']:
                parent['lock'] = old['value']
            else:
                parent.pop('lock', None)
        write_json(path, data)


def apply():
    if (LINK.exists() or LINK.is_symlink()) and not owned_link():
        raise RuntimeError('A different user Caelestia configuration already exists: ' + str(LINK))
    found = check_session()
    old_settings = read_settings()
    GENERATED.parent.mkdir(parents=True, exist_ok=True)
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(prefix='lock-layout-', dir=GENERATED.parent) as temp:
        stage = Path(temp) / 'shell'
        prepare(stage)
        was_enabled = owned_link()
        previous_tree = Path(temp) / 'previous'
        stop(found)
        try:
            if GENERATED.exists():
                if not (GENERATED / '.desktop-lock-theme.json').is_file():
                    raise RuntimeError('The generated shell folder is not owned by this helper')
                GENERATED.rename(previous_tree)
            stage.rename(GENERATED)
            LINK.parent.mkdir(parents=True, exist_ok=True)
            if not was_enabled:
                LINK.symlink_to(GENERATED, target_is_directory=True)
            change_settings(True)
            start()
            baseline = STATE / 'previous-settings.json'
            if not baseline.exists():
                write_json(baseline, old_settings)
        except Exception:
            # A failed launch returns both selection and sizing to their previous state.
            try:
                for path, pid in instances(None):
                    command(selector(path) + ['kill', '--pid', str(pid)])
            except (RuntimeError, ValueError):
                pass
            change_settings(False, old_settings)
            if not was_enabled and owned_link():
                LINK.unlink()
            if GENERATED.exists() and (GENERATED / '.desktop-lock-theme.json').exists():
                shutil.rmtree(GENERATED)
            if previous_tree.exists():
                previous_tree.rename(GENERATED)
            command(['qs', '-c', 'caelestia', '-n', '-d'])
            raise
    print('Minimal lock screen enabled. Super+L opens it when you are ready.')


def restore():
    if not owned_link():
        print('The minimal lock layout is not active.')
        return
    found = check_session()
    saved = json.loads((STATE / 'previous-settings.json').read_text())
    stop(found)
    before = read_settings()
    try:
        change_settings(False, saved)
        LINK.unlink()
        start()
    except Exception:
        change_settings(False, before)
        if not LINK.exists():
            LINK.symlink_to(GENERATED, target_is_directory=True)
        command(['qs', '-c', 'caelestia', '-n', '-d'])
        raise
    print('Installed Caelestia lock layout restored.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'apply', 'restore', 'status'])
    parser.add_argument('--output', type=Path, help='empty output directory for prepare')
    args = parser.parse_args()
    try:
        if args.action == 'prepare':
            if args.output is None:
                parser.error('prepare requires --output')
            prepare(args.output.expanduser())
            print('Layout prepared:', args.output)
        elif args.action == 'apply':
            apply()
        elif args.action == 'restore':
            restore()
        else:
            print('active' if owned_link() else 'prepared; run desktop-lock-style apply from your desktop terminal')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
