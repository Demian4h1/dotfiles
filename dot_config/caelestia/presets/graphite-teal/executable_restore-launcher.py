#!/usr/bin/env python3
"""Undo the compact launcher settings while keeping the rest of the desktop."""
from pathlib import Path
import json,os,tempfile
base=Path(__file__).resolve().parent
root=base.parents[3]
backup=Path((base/'launcher-backup-path.txt').read_text().strip())
for entry in json.loads((backup/'manifest.json').read_text()):
    path=Path(entry['path'])
    original=json.loads((backup/path.relative_to(root)).read_text())
    current=json.loads(path.read_text())
    if path.name=='shell.json':
        old_parent,new_parent=original,current
    else:
        old_parent=original.get('sizes',{})
        new_parent=current.setdefault('sizes',{})
    if 'launcher' in old_parent:
        new_parent['launcher']=old_parent['launcher']
    else:
        new_parent.pop('launcher',None)
    fd,name=tempfile.mkstemp(prefix='.'+path.name,dir=path.parent)
    with os.fdopen(fd,'w') as stream:json.dump(current,stream,indent=4);stream.write('\n')
    os.chmod(name,path.stat().st_mode & 0o777);os.replace(name,path)
print('Previous launcher dimensions restored. Caelestia will reload its settings automatically.')
