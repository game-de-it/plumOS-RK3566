"""Install the clean ARM64 bundle into an offline frontend tree."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

source, root = map(Path, sys.argv[1:])
catalog = root/'config/frontend/apps.json'
config = json.loads(catalog.read_bytes())
apps = [app for app in config['apps'] if app['id'] != 'muse']
pos = next(i for i, app in enumerate(apps) if app['id']=='music_player')
apps.insert(pos+1, dict(id='muse', display_name='Muse', menu='apps', kind='tool',
                        launch_profile='shell:$PLUMOS_ROOT/apps/muse/app/launch', visible=True))
config['apps'] = apps
target = root/'apps/muse'
meta = root/'components/muse'
revision = Path(__file__).with_name('SDK_REVISION').read_text().strip()
if (source/'app/SDK_REVISION').read_text().strip() != revision:
    raise SystemExit('Unexpected Muse SDK revision')
if {p.name for p in source.iterdir()} != {'app','lib'} or any(
    p.is_symlink() or p.name in {'state','identity.json','status.log','__pycache__','.git'}
    for p in source.rglob('*')
):
    raise SystemExit('Expected a fresh Muse package')
for folder in (target, meta):
    if folder.exists():
        shutil.rmtree(folder)
shutil.copytree(source, target)
(target/'app/launch').chmod(0o755)
meta.mkdir(parents=True)
manifest = meta/'manifest.json'
manifest.write_text(json.dumps(dict(id='muse', sdk=revision, ffmpeg='5.1.9'),indent=2)+'\n')
with (meta/'checksums.sha256').open('w') as out:
    for file in sorted([manifest, *target.rglob('*')]):
        if file.is_file():
            print(hashlib.sha256(file.read_bytes()).hexdigest(), file.relative_to(root), sep='  ', file=out)
catalog.write_text(json.dumps(config, indent=2, ensure_ascii=False)+'\n')
