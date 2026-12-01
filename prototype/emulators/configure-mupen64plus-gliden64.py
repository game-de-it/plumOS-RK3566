#!/usr/bin/env python3
"""Register Mupen64Plus standalone alongside the existing N64 default."""

import hashlib
import json
from pathlib import Path
import sys


root = Path(sys.argv[1])
emulator = "mupen64plus-gliden64"
profile = f"standalone:{emulator}"
runtime = root / "emulator/standalone" / emulator
helper = runtime / f"plumos-{emulator}-launch"
binary = runtime / "mupen64plus"
if not binary.is_file():
    raise SystemExit("Mupen64Plus GLideN64 is required. For a SYSTEM repack, set PLUMOS_MUPEN64PLUS_GLIDEN64_BUILD.")
license_path = runtime / "licenses/GLideN64.txt"
sources = runtime / "licenses/SOURCE.txt"
for path in (helper, license_path, sources):
    if not path.is_file():
        raise SystemExit(f"Incomplete Mupen64Plus standalone build: {path}")
helper.write_bytes(Path(__file__).with_name(helper.name).read_bytes())

launcher = root / "bin/plumos-standalone-launch"
launch_text = launcher.read_text()
guard = '    [ "$emulator_id" = yabasanshiro ] ||\n'
allowed = guard + f'    [ "$emulator_id" = {emulator} ] ||\n'
anchor = 'if [ "$emulator_id" = drastic ]; then\n'
dispatch = (
    f'if [ "$emulator_id" = {emulator} ]; then\n'
    '    export PLUMOS_ROOT\n'
    '    export PLUMOS_ALSA_DEVICE=plumos_output\n'
    f'    exec "$PLUMOS_ROOT/{helper.relative_to(root)}" "$content"\n'
    'fi\n\n'
)
# Insert before the standalone input dispatch, after common content and audio checks.
if allowed not in launch_text:
    if launch_text.count(guard) != 1:
        raise SystemExit("Mupen64Plus standalone dispatch guard changed")
    launch_text = launch_text.replace(guard, allowed, 1)
if dispatch not in launch_text:
    if anchor not in launch_text:
        raise SystemExit("Mupen64Plus standalone dispatch entry point changed")
    launch_text = launch_text.replace(anchor, dispatch + anchor, 1)
launcher.write_text(launch_text)

catalog = root / "config/frontend"
systems_file = catalog / "systems.json"
systems = json.loads(systems_file.read_text())
n64 = next(system for system in systems["systems"] if system["id"] == "n64")
if profile not in n64["launch_profiles"]:
    n64["launch_profiles"].append(profile)
systems_file.write_text(json.dumps(systems, ensure_ascii=False, indent=2) + "\n")

coverage_file = catalog / "runtime-coverage.json"
coverage = json.loads(coverage_file.read_text())
n64 = next(system for system in coverage["systems"] if system["system_id"] == "n64")
renderer = "mali-g52-kmsdrm-gles2"
route = {
    "profile": profile,
    "runtime": "standalone",
    "runtime_id": emulator,
    "ownership_policy": "standalone",
    "content_extensions": ["z64", "n64", "v64"],
    "binary": binary.relative_to(root).as_posix(),
    "renderer": renderer,
    "bios": {"root": None, "policy": "none", "files": []},
    "license": {
        "declared": "GPL-2.0-only (GLideN64)",
        "status": "packaged",
        "path": license_path.relative_to(root).as_posix(),
    },
    "save_supported": True,
    "state_supported": True,
}
n64["routes"] = [entry for entry in n64["routes"] if entry["profile"] != profile] + [route]
coverage_file.write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + "\n")

component = root / "components/standalone"
manifest_file = component / "manifest.json"
manifest = json.loads(manifest_file.read_text())
manifest["emulators"] = [entry for entry in manifest["emulators"] if entry["id"] != emulator]
manifest["emulators"].append({
    "id": emulator,
    "binary": route["binary"],
    "renderer": renderer,
    "audio": "sdl2-alsa-plumos-output",
    "sources": sources.relative_to(root).as_posix(),
})
manifest_file.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

for checksum, files in (
    (component / "checksums.sha256", (launcher, manifest_file, *sorted(runtime.rglob("*")))),
    (root / "components/frontend/checksums.sha256", (systems_file, coverage_file)),
):
    if not checksum.is_file():
        continue
    entries = dict(line.split("  ", 1)[::-1] for line in checksum.read_text().splitlines())
    for path in files:
        if path.is_file():
            entries[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    checksum.write_text("".join(f"{digest}  {path}\n" for path, digest in entries.items()))
