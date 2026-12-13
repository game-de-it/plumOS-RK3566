"""Make a single signed v0.2.3-compatible package carrying the signed v0.2.4 delta."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import tempfile

here = Path(__file__).parent
builder, root, inner, out, key = map(Path, sys.argv[1:])
spec = importlib.util.spec_from_file_location('builder', builder)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
with tarfile.open(inner) as archive:
    manifest = json.load(archive.extractfile('META/manifest.json'))
if (manifest['source_version'], manifest['version']) != ('0.2.3', '0.2.4'):
    raise ValueError('wrong versions')
digest = hashlib.sha256(inner.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory() as tmp:
    stage = Path(tmp)
    (stage/'bin').mkdir()
    (stage/'share/update').mkdir(parents=True)
    launcher = stage/'bin/plumos-controller-ui'
    launcher.write_text("""#!/bin/sh
set -eu
exec "$PLUMOS_ROOT/bin/plumos-python" "$PLUMOS_ROOT/share/update/transition.py" "$@" 2>>"$PLUMOS_ROOT/logs/system-update.log"
""")
    launcher.chmod(0o755)
    engine = (root/'share/update/plumos-system-update.py').read_text()
    transition = stage/'share/update/transition.py'
    transition.write_text(engine[:engine.index('if __name__ ==')] +
                          (here/'handoff.py').read_text().replace('@DIGEST@',digest))
    compile(transition.read_text(), str(transition), 'exec')
    display = root/'bin/plumos-update-display'
    files = [(launcher, 'bin/plumos-controller-ui'), (display, 'bin/plumos-update-display'),
             (transition, 'share/update/transition.py'), (inner, 'share/update/next-runtime.tar.gz')]
    entries = []
    for file, name in files:
        entry = b.entry_for_path(file, file.parent)
        entry['path'] = name
        entries.append(entry)
    manifest.update(files=entries, delete=[], full_payload=False,
                    payload_uncompressed_bytes=sum(e['size'] for e in entries))
    raw = b.canonical_json(manifest)
    sig = b.sign_manifest(raw, key, False)
    out.mkdir(exist_ok=True)
    package = out / inner.name
    with tarfile.open(package, 'w:gz', compresslevel=1) as archive:
        b.add_bytes(archive, 'META/manifest.json', raw)
        b.add_bytes(archive, 'META/manifest.sig', sig)
        for (source, name), entry in zip(files, entries):
            b.add_payload_path(archive, source, entry)
    (out/(package.name+'.sha256')).write_text(
        hashlib.sha256(package.read_bytes()).hexdigest()+'  '+package.name+'\n')
