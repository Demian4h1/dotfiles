#!/usr/bin/env python3
"""Restore the appearance files saved before Graphite + Teal was applied."""
from pathlib import Path
import json
import os
import shutil
import tempfile
import subprocess

base=Path(__file__).resolve().parent
backup=Path((base/'backup-path.txt').read_text().strip())
user_dir=base.parents[3]
bar_helper=user_dir/'.local/bin/desktop-bar'
if bar_helper.exists():
    subprocess.run([str(bar_helper),'disable'],check=True)
lock_overlay=user_dir/'.config/caelestia/shell-root/quickshell/caelestia'
generated_lock=user_dir/'.local/share/caelestia/lock-theme-shell'
if lock_overlay.is_symlink() and lock_overlay.resolve()==generated_lock.resolve():
    # Return shell selection to the installed version before removing local helpers.
    subprocess.run([str(user_dir/'.local/bin/desktop-lock-style'),'restore'],check=True)
for entry in json.loads((backup/'manifest.json').read_text()):
    target=Path(entry['path'])
    relative=target.relative_to(user_dir)
    saved=backup/relative
    if not entry['existed']:
        target.unlink(missing_ok=True)
        continue
    target.parent.mkdir(parents=True,exist_ok=True)
    descriptor,name=tempfile.mkstemp(prefix='.'+target.name+'-restore-',dir=target.parent)
    os.close(descriptor)
    temporary=Path(name)
    try:
        if saved.is_symlink():
            temporary.unlink()
            temporary.symlink_to(saved.readlink())
        else:
            shutil.copy2(saved,temporary)
        os.replace(temporary,target)
    finally:
        temporary.unlink(missing_ok=True)
if shutil.which('update-desktop-database'):
    subprocess.run(['update-desktop-database',str(user_dir/'.local/share/applications')],check=True)
if (backup/'gsettings.json').exists():
    for key,value in json.loads((backup/'gsettings.json').read_text()).items():
        subprocess.run(['gsettings','set','org.gnome.desktop.interface',key,value],timeout=5)
print('Previous appearance restored. Run hyprctl reload on your desktop and open a new Foot window.')
