#!/usr/bin/env python3
"""Set the staged Pirry standalone emulator as the Saturn default."""

import hashlib
import json
from pathlib import Path
import shutil
import sys


root = Path(sys.argv[1])
source = Path(__file__).resolve().parent
emulator = "yabasanshiro-pirry"
runtime = root / "emulator/standalone" / emulator
binary = runtime / emulator
if not binary.is_file():
    sys.exit(0)

revision = (runtime / "SOURCE_COMMIT").read_text().strip()
license_file = runtime / "COPYING.txt"
if not license_file.is_file():
    raise SystemExit("YabaSanshiro-Pirry requires its license")

launcher = root / "bin/plumos-standalone-launch"
text = launcher.read_text()
guard = '    [ "$emulator_id" = yabasanshiro ] ||\n'
allowed = guard + f'    [ "$emulator_id" = {emulator} ] ||\n'
anchor = 'if [ "$emulator_id" = drastic ]; then\n'
helper = root / f"bin/plumos-{emulator}-launch"
dispatch = (
    f'if [ "$emulator_id" = {emulator} ]; then\n'
    '    export PLUMOS_ROOT PLUMOS_BIOS_ROOT\n'
    f'    exec "$PLUMOS_ROOT/bin/{helper.name}" "$content"\n'
    'fi\n\n'
)
if allowed not in text or dispatch not in text:
    if text.count(guard) != 1 or anchor not in text:
        raise SystemExit("Cannot locate the standalone launch dispatch for YabaSanshiro-Pirry")
    if allowed not in text:
        text = text.replace(guard, allowed, 1)
    if dispatch not in text:
        text = text.replace(anchor, dispatch + anchor, 1)
    launcher.write_text(text)
shutil.copyfile(source / helper.name, helper)
helper.chmod(0o755)
floor = root / "share/runtime/dmc-floor.sh"
floor.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(source / floor.name, floor)

profile = f"standalone:{emulator}"
catalog = root / "config/frontend"
systems_file = catalog / "systems.json"
systems = json.loads(systems_file.read_text())
saturn = next(system for system in systems["systems"] if system["id"] == "saturn")
saturn["launch_profiles"] = [profile, *(item for item in saturn["launch_profiles"] if item != profile)]
saturn["default_launch_profile"] = profile
systems_file.write_text(json.dumps(systems, ensure_ascii=False, indent=2) + "\n")

coverage_file = catalog / "runtime-coverage.json"
coverage = json.loads(coverage_file.read_text())
saturn = next(system for system in coverage["systems"] if system["system_id"] == "saturn")
base = next(route for route in saturn["routes"] if route["profile"] == "standalone:yabasanshiro")
binary_path = binary.relative_to(root).as_posix()
license_path = license_file.relative_to(root).as_posix()
pirry_route = {
    **base,
    "profile": profile,
    "runtime_id": emulator,
    "binary": binary_path,
    "license": {"declared": "GPL-2.0-or-later", "status": "packaged", "path": license_path},
}
saturn["routes"] = [pirry_route, *(route for route in saturn["routes"] if route["profile"] != profile)]
saturn["default_launch_profile"] = profile
coverage_file.write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + "\n")

component = root / "components/standalone"
manifest_file = component / "manifest.json"
manifest = json.loads(manifest_file.read_text())
manifest["emulators"] = [entry for entry in manifest["emulators"] if entry["id"] != emulator]
manifest["emulators"].append({
    "id": emulator,
    "binary": binary_path,
    "renderer": base["renderer"],
    "source": "https://github.com/pirrypirrypirry/yabasanshiro-pirry",
    "source_commit": revision,
    "audio": "sdl2-alsa-plumos-output",
})
manifest_file.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

checksums = component / "checksums.sha256"
entries = dict(line.split("  ", 1)[::-1] for line in checksums.read_text().splitlines())
for path in (launcher, helper, floor, manifest_file, *sorted(runtime.iterdir())):
    if path.is_file():
        entries[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
checksums.write_text("".join(f"{digest}  {path}\n" for path, digest in entries.items()))

frontend_checksums = root / "components/frontend/checksums.sha256"
if frontend_checksums.is_file():
    recorded = dict(line.split("  ", 1)[::-1] for line in frontend_checksums.read_text().splitlines())
    for path in (systems_file, coverage_file):
        relative = path.relative_to(root).as_posix()
        if relative in recorded:
            recorded[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    frontend_checksums.write_text("".join(f"{digest}  {path}\n" for path, digest in recorded.items()))
