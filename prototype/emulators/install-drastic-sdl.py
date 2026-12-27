"""Install the shared armhf DraStic renderer in a repacked SYSTEM."""
import hashlib
import json
from pathlib import Path
import sys

root, library = map(Path, sys.argv[1:])
runtime = root / "emulator/standalone/drastic"
sdl = runtime / "lib/libSDL2-2.0.so.0"
manifest = runtime / "build-manifest.json"
inventory = runtime / "checksums.sha256"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def refresh(index, base, files):
    entries = index.read_text().splitlines()
    for path in files:
        suffix = "  " + path.relative_to(base).as_posix()
        matches = [i for i, line in enumerate(entries) if line[64:] == suffix]
        if len(matches) != 1:
            raise ValueError(f"Missing or duplicate {suffix} in {index}")
        entries[matches[0]] = digest(path) + suffix
    index.write_text("\n".join(entries) + "\n")


# The SDL bridge reads a field at a fixed offset in this core's config.
if digest(runtime / "drastic") != "caecd505c79ebb56701906e64bc9f487d9fcb03c06cb8b113a9165e2ca7c016d":
    raise SystemExit("Recheck the DraStic screen_orientation ABI before replacing SDL")
data = library.read_bytes()
if data[:5] != b"\x7fELF\x01" or data[18:20] != b"\x28\x00" or b"PLUMOS_DRASTIC_RGB30_CHORD\0" not in data:
    raise SystemExit("Expected DraStic's armhf SDL with menu support")
if b"/storage/user/Images/DraStic/%s.png" not in data:
    raise SystemExit("DraStic SDL lacks custom backgrounds")
runner = runtime / "runner"
if b"PLUMOS_DRASTIC_PRESENTED\0" not in runner.read_bytes():
    raise SystemExit("DraStic requires a runner with first-frame notification")
sdl.write_bytes(data)
meta = json.loads(manifest.read_text())
meta["source_built_integration"][sdl.name] = digest(sdl)
meta["source_built_integration"]["runner"] = digest(runner)
manifest.write_text(json.dumps(meta, indent=2) + "\n")
refresh(inventory, runtime, [runner, sdl, manifest])
refresh(root / "components/standalone/checksums.sha256", root, [runner, sdl, manifest, inventory])
