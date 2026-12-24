"""Register the secondary Saturn core without changing the default or ROM overrides."""
import hashlib
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
core = 'yabanjin'
profile = 'retroarch:' + core
binary = 'cores/yabanjin_libretro.so'
info = 'info/yabanjin_libretro.info'
license_path = 'licenses/yabanjin-LICENSE'
if not (root / binary).is_file():
    sys.exit(0)


def load(path):
    return json.loads(path.read_text())


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')


def insert(entries, key, entry, after):
    entries[:] = [x for x in entries if key(x) != key(entry)]
    index = next(i for i, x in enumerate(entries) if key(x) == after)
    entries.insert(index + 1, entry)


frontend = root / 'config/frontend'
systems_path = frontend / 'systems.json'
systems = load(systems_path)
saturn = next(x for x in systems['systems'] if x['id'] == 'saturn')
default = 'standalone:yabasanshiro-pirry'
insert(saturn['launch_profiles'], str, profile, default)

coverage_path = frontend / 'runtime-coverage.json'
coverage = load(coverage_path)
routes = next(x for x in coverage['systems'] if x['system_id'] == 'saturn')['routes']
base = next(x for x in routes if x['profile'] == 'retroarch:yabasanshiro')
extensions = next(line.split('"')[1].split('|') for line in (root / info).read_text().splitlines()
                  if line.startswith('supported_extensions ='))
route = dict(base, profile=profile, runtime_id=core, source_core_id=core, binary=binary,
             renderer='software', core_supported_extensions=extensions,
             content_extensions=[x for x in saturn['extensions'] if x in extensions],
             license=dict(base['license'], declared='GPL-2.0-or-later', path=license_path))
insert(routes, lambda x: x['profile'], route, default)

component = root / 'components/libretro-cores'
manifest_path = component / 'manifest.json'
manifest = load(manifest_path)
manifest['cores'] = [x for x in manifest['cores'] if x['id'] != core]
manifest['cores'].append(dict(
    id=core, source='https://github.com/PitiBatou/yabanjin',
    source_commit='29de5c8ba1a323a6d8992e70cf6a2d7b9ee06ec2',
    binary=Path(binary).name, binary_aliases=[], rendering='software',
    package_revision='rk3566-yabanjin-v0.7.0-ccd1-cdstate1-history1', system_asset_root='', runtime_libraries=[]))

checksums = component / 'checksums.sha256'
entries = dict(line.split('  ', 1)[::-1] for line in checksums.read_text().splitlines())
for name in (binary, info, license_path, 'licenses/yabanjin-NOTICES.txt'):
    entries[name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
for path, data in ((systems_path, systems), (coverage_path, coverage), (manifest_path, manifest)):
    save(path, data)
    name = path.relative_to(root).as_posix()
    if name in entries:
        entries[name] = hashlib.sha256(path.read_bytes()).hexdigest()
checksums.write_text(''.join(f'{digest}  {path}\n' for path, digest in entries.items()))
