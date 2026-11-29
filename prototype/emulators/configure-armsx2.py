#!/usr/bin/env python3
"""Register a staged ARMSX2 runtime with the RK3566 frontend."""

import hashlib
import json
from pathlib import Path
import shutil
import sys


root = Path(sys.argv[1])
source = Path(__file__).resolve().parent
runtime = root / "emulator/standalone/armsx2"
binary = runtime / "armsx2-sdl"
if not binary.is_file():
    sys.exit(0)

revision = (runtime / "SOURCE_COMMIT").read_text().strip()
license_file = runtime / "licenses/COPYING.GPLv3"
if not license_file.is_file() or not (runtime / "resources/GameIndex.yaml").is_file():
    raise SystemExit("ARMSX2 requires its license and runtime resources")

launcher = root / "bin/plumos-standalone-launch"
text = launcher.read_text()
guard = '    [ "$emulator_id" = ppsspp ] ||\n'
allowed = guard + '    [ "$emulator_id" = armsx2 ] ||\n'
anchor = 'if [ "$emulator_id" = drastic ]; then\n'
dispatch = ('if [ "$emulator_id" = armsx2 ]; then\n'
            '    export PLUMOS_ROOT PLUMOS_BIOS_ROOT\n'
            '    exec "$PLUMOS_ROOT/bin/plumos-armsx2-launch" "$content"\n'
            'fi\n\n')
if allowed not in text:
    if text.count(guard) != 1 or anchor not in text:
        raise SystemExit("Cannot locate the standalone launch dispatch for ARMSX2")
    launcher.write_text(text.replace(guard, allowed, 1).replace(anchor, dispatch + anchor, 1))

helper = root / "bin/plumos-armsx2-launch"
shutil.copyfile(source / helper.name, helper)
helper.chmod(0o755)
defaults = root / "factory-defaults/standalone/armsx2/PCSX2.ini"
defaults.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(source / "armsx2-defaults.ini", defaults)
system_logo = root / "themes/default/logos/systems/ps2.png"
system_logo.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(source / "ps2.png", system_logo)

profile = "standalone:armsx2"
aliases = [{"name": "ps2", "source": "plumos", "priority": 10}]
extensions = ["iso", "bin", "img", "mdf", "gz", "cso", "zso", "chd", "elf"]
binary_path = binary.relative_to(root).as_posix()
renderer = "malisx2-vulkan-direct"
component = root / "components/standalone"
catalog = root / "config/frontend"


def set_record(path, collection, key, record):
    document = json.loads(path.read_text())
    entries = document[collection]
    entries[:] = [entry for entry in entries if entry[key] != record[key]]
    entries.append(record)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n")


set_record(catalog / "systems.json", "systems", "id", {
    "id": "ps2", "display_name": "PlayStation 2", "short_name": "PS2",
    "sort_order": 146, "hardware": "console", "enabled": True, "pinned": False,
    "directory_aliases": aliases, "extensions": extensions,
    "artwork": {"lookup": [{"root": "sdcard", "path": "Images/ps2"}]},
    "launch_profiles": [profile], "default_launch_profile": profile,
    "default_cpu_policy": "ondemand",
    "scraper": {"enabled": False, "reason": "cd_media_crc_expensive"},
})
set_record(catalog / "runtime-coverage.json", "systems", "system_id", {
    "system_id": "ps2", "directory_aliases": aliases, "extensions": extensions,
    "default_launch_profile": profile, "support": {"state": "experimental"},
    "routes": [{
        "profile": profile, "runtime": "standalone", "runtime_id": "armsx2",
        "ownership_policy": "standalone", "content_extensions": extensions,
        "binary": binary_path, "renderer": renderer,
        "bios": {"root": "user:BIOS/ps2", "policy": "user-supplied", "files": []},
        "license": {"declared": "GPL-3.0", "status": "packaged",
                    "path": license_file.relative_to(root).as_posix()},
        "save_supported": True, "state_supported": True,
    }],
})
set_record(component / "manifest.json", "emulators", "id", {
    "id": "armsx2", "binary": binary_path, "renderer": renderer,
    "source_commit": revision, "source": "https://github.com/ARMSX2/ARMSX2",
    "audio": "sdl3-alsa-plumos-output", "route_status": "experimental",
})

checksums = component / "checksums.sha256"
entries = dict(line.split("  ", 1)[::-1] for line in checksums.read_text().splitlines())
runtime_prefix = runtime.relative_to(root).as_posix() + "/"
entries = {path: digest for path, digest in entries.items() if not path.startswith(runtime_prefix)}
for path in (launcher, helper, defaults, system_logo, component / "manifest.json",
             *sorted(runtime.rglob("*"))):
    if path.is_file():
        entries[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
checksums.write_text("".join(f"{digest}  {path}\n" for path, digest in entries.items()))
