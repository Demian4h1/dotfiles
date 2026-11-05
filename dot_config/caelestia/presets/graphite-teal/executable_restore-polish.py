#!/usr/bin/env python3
"""Undo the editor/browser/font polish and return to the previous minimal preset."""
from pathlib import Path
import json, os, shutil, subprocess, tempfile

base=Path(__file__).resolve().parent
user=base.parents[3]
backup=Path((base/'polish-backup-path.txt').read_text().strip())
for entry in json.loads((backup/'manifest.json').read_text()):
    target=Path(entry['path'])
    saved=backup/target.relative_to(user)
    if not entry['existed']:
        target.unlink(missing_ok=True)
        continue
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.'+target.name+'-restore-',dir=target.parent)
    os.close(fd)
    tmp=Path(name)
    try:
        if saved.is_symlink():
            tmp.unlink();tmp.symlink_to(saved.readlink())
        else:
            shutil.copy2(saved,tmp)
        os.replace(tmp,target)
    finally:
        tmp.unlink(missing_ok=True)
if shutil.which('update-desktop-database'):
    subprocess.run(['update-desktop-database',str(user/'.local/share/applications')],check=True)
if (backup/'gsettings.json').exists():
    for key,value in json.loads((backup/'gsettings.json').read_text()).items():
        subprocess.run(['gsettings','set','org.gnome.desktop.interface',key,value],timeout=5)
shutil.copytree(backup/'preset',base,dirs_exist_ok=True)
print('Previous minimal preset and editor defaults restored. Run hyprctl reload, then restart Zen and Neovim.')
