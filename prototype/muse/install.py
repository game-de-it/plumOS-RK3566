"""Run with the target's bundled Python after installing the optional app."""
import json
import dialog
import os
from pathlib import Path

if os.uname().sysname != 'Linux' or os.uname().machine.lower() not in ('aarch64', 'arm64'):
    raise SystemExit('This Muse build requires Linux on ARM64')
if not os.environ.get('PLUMOS_ROOT'):
    raise SystemExit('Run the installer from the plumOS environment')
root = Path(os.environ['PLUMOS_ROOT'])
for item in ('config/frontend/apps.json', 'bin/plumos-python',
             'apps/music-player/lib/ld-linux-aarch64.so.1'):
    if not (root/item).is_file():
        raise SystemExit(f'Missing plumOS component: {item}')
# Keep the existing private data directory when moving a shared SD.
base = Path('/storage/.muse-rgb30')
for item in ('app/launch','app/game.py','app/native','app/ui.py','app/bridge.py','app/device.py','app/downloads.py',
             'app/onboarding.py','app/provision.py','lib/OpenSSL/SSL.py',
             'app/dialog.py','app/activities.py','app/desk.py','app/layers.py','app/themes.py','app/fallback.z',*(f'app/lang/{code}.json' for code in dialog.LANGUAGES),'app/internal.conf','app/internal.so','lib/musegadget/__init__.py'):
    if not (base/item).is_file():
        raise SystemExit('Install the complete bundle first')
path = root/'config/frontend/apps.json'
cfg = json.loads(path.read_bytes())
apps = cfg['apps']
entry = dict(id='muse', display_name='Muse', kind='tool', menu='apps',
             launch_profile=f'shell:{base}/app/launch', visible=True)
if entry not in apps:
    if any(a['id']=='muse' for a in apps):
        raise SystemExit('An existing Muse entry differs')
    idx = next((i for i,a in enumerate(apps) if a['id']=='music_player'), len(apps)-1)
    backup = base/'apps-before.json'
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    apps.insert(idx+1, entry)
    tmp = path.with_suffix('.muse-new')
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2)+'\n')
    tmp.chmod(path.stat().st_mode & 0o777)
    tmp.replace(path)
