"""Extend the pinned FAT helpers after RK3566 runtime name normalization."""
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
manager = (here.parent / 'boot-system/manage-sd2').read_text()
manager = manager.replace('$payload/frontend/bin/plumos-bubble-mount-sd2',
                          '$storage/frontend/bin/plumos-mount-sd2')
manager = manager.replace('plumos-bubble-mount-sd2', 'plumos-mount-sd2')
target = root / 'bin/plumos-manage-sd2'
target.write_text(manager)
target.chmod(0o755)
if 'exfat) flags=' not in (root / 'bin/plumos-mount-sd2').read_text():
    subprocess.run(['patch', '-F0', '-p1', '-i', str(here / 'exfat.patch')],
                   cwd=root, stdin=subprocess.DEVNULL, check=True)
for name in ('plumos-storage-health-core', 'plumos-sd2-repair'):
    if 'bin/fsck.exfat' not in (root / 'bin' / name).read_text():
        raise SystemExit(f'Missing exFAT checker dispatch in {name}')
