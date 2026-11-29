#!/usr/bin/env python3
"""Apply RK3566-owned names to the staged runtime from the pinned upstream."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

payload = Path(sys.argv[1])
root = payload / "frontend"
prototype = Path(__file__).resolve().parent

renames = {
    "bin/plumos-bubble-mount-sd2": "bin/plumos-mount-sd2",
    "bin/plumos-network-control-bubble": "bin/plumos-wifi-control",
    "bin/plumos-python-bubble": "bin/plumos-python",
    "bin/plumos-pyxel-bubble-launch": "bin/plumos-pyxel-launch",
    "bin/plumos-storage-health-bubble": "bin/plumos-storage-health-core",
    "factory-defaults/retroarch/retroarch-bubble.cfg":
        "factory-defaults/retroarch/retroarch-rk3566.cfg",
    "factory-defaults/retroarch/retroarch-bubble-pre-v90s.cfg":
        "factory-defaults/retroarch/retroarch-rk3566-pre-v90s.cfg",
    "factory-defaults/retroarch/autoconfig/udev/gkd-bubble-retrogame-joypad.cfg":
        "factory-defaults/retroarch/autoconfig/udev/rk3566-retrogame-joypad.cfg",
}
names = {Path(old).name: Path(new).name for old, new in renames.items()}
names.update({
    "PLUMOS_BUBBLE_PYTHON_": "PLUMOS_RK3566_PYTHON_",
    "PLUMOS_BUBBLE_PYXEL_ROOT": "PLUMOS_PYXEL_ROOT",
    "PLUMOS_BUBBLE_MAX_BRIGHTNESS": "PLUMOS_MAX_BRIGHTNESS",
    "PLUMOS_BUBBLE_BACKLIGHT": "PLUMOS_BACKLIGHT",
    "pyxel:bubble": "pyxel:rk3566",
    "bubble-rk3566-backlight": "rk3566-backlight",
    "bubble-sdl2-kmsdrm-gles2": "rk3566-sdl2-kmsdrm-gles2",
    "bubble_only_start_entries": "device_specific_start_entries",
    "bubble_only_apps_entries": "device_specific_apps_entries",
    "bubble_portmaster_route_only_accepts_top_level_sh_launchers":
        "portmaster_route_only_accepts_top_level_sh_launchers",
    "bubble_daphne_core_uses_zip_game_bundles": "daphne_core_uses_zip_game_bundles",
    "plumos-bubble-portmaster-v1": "plumos-rk3566-portmaster-v1",
    "plumOS-Bubble-PortMaster/1": "plumOS-RK3566-PortMaster/1",
    "plumos-bubble-1": "plumos-rk3566-1",
    "bubble-gui-": "rk3566-gui-",
    ":-bubble-$(date": ":-rk3566-$(date",
    "/bubble.cfg": "/rk3566.cfg",
    "before-bubble-softvol": "before-rk3566-softvol",
    "Bubble Mali": "RK3566 Mali",
    "Bubble Python": "Bundled Python",
    "Bubble graphics devices": "graphics devices",
    "PPSSPP Bubble devices": "PPSSPP display devices",
    "the Bubble app layer": "the RK3566 app layer",
    "PortMaster Bubble ": "PortMaster ",
    "required Bubble audio helper": "required audio helper",
})
changed = set()


def substitute(text):
    for old, new in names.items():
        text = text.replace(old, new)
    return text


def write(path, text, original):
    if text != original:
        path.write_text(text)
        if path.is_relative_to(root):
            changed.add(str(path.relative_to(root)))


def edit_text(path):
    if path.is_symlink() or not path.is_file():
        return
    with path.open("rb") as stream:
        if stream.read(4) == b"\x7fELF":
            return
    text = path.read_text()
    write(path, substitute(text), text)


def update_metadata(data):
    if isinstance(data, list):
        return [update_metadata(value) for value in data]
    if isinstance(data, dict):
        return {
            substitute(key): "rk3566"
            if key in {"device", "device_specific", "runtime_id"} and value == "bubble"
            else update_metadata(value)
            for key, value in data.items()
        }
    if not isinstance(data, str):
        return data
    data = substitute(data)
    for old, new in (
        ("for plumOS Bubble", "for plumOS-RK3566"),
        ("for Bubble", "for plumOS-RK3566"),
        ("plumOS Bubble", "plumOS-RK3566"),
        ("miyoo-flip pending per-port Bubble validation", "miyoo-flip compatibility profile"),
    ):
        data = data.replace(old, new)
    return data


for old, new in renames.items():
    if (root / old).exists():
        if (root / new).exists():
            raise SystemExit(f"Both runtime paths exist: {old}, {new}")
        (root / old).rename(root / new)

for path in (
    *root.glob("bin/plumos-*"),
    *root.glob("apps/portmaster/adapter/*.py"),
    *root.glob("apps/portmaster/adapter/shims/python*"),
    root / "apps/portmaster/adapter/control.txt",
    payload / "manage-sd2",
):
    edit_text(path)

portmaster_control = root / "bin/plumos-portmaster-frontend-control"
text = portmaster_control.read_text()
old_hold = 'VALIDATION_HOLD="${PLUMOS_FRONTEND_VALIDATION_HOLD:-/run/plumos/validation/frontend-hold}"'
hold = 'FRONTEND_HOLD="${PLUMOS_RUNTIME_ROOT:-/run/plumos-353m}/portmaster-frontend-hold"'
if old_hold not in text and hold not in text:
    raise SystemExit(f"Unexpected frontend hold in {portmaster_control}")
updated = text.replace(old_hold, hold).replace("VALIDATION_HOLD", "FRONTEND_HOLD").replace(
    "refusing foreign validation hold", "refusing foreign frontend hold",
)
write(portmaster_control, updated, text)

launcher = root / "bin/plumos-standalone-launch"
if 'ppsspp_menu=0\n' not in launcher.read_text():
    with (prototype / "patches/rk3566-ppsspp-app-launch.patch").open() as patch:
        subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                       stdin=patch, check=True)
    changed.add("bin/plumos-standalone-launch")
if 'PLUMOS_PPSSPP_BROWSE_DIR=' not in launcher.read_text():
    with (prototype / "patches/rk3566-ppsspp-runtime.patch").open() as patch:
        subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                       stdin=patch, check=True)
    changed.add("bin/plumos-standalone-launch")
if 'export PLUMOS_PPSSPP_BACKEND=' not in launcher.read_text():
    with (prototype / "patches/rk3566-ppsspp-opengles-launch.patch").open() as patch:
        subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                       stdin=patch, check=True)
    changed.add("bin/plumos-standalone-launch")

ppsspp_gles_profile = "standalone:ppsspp-gles"

flycast_profile = "retroarch:flycast_malisx2"
flycast_core = "cores/flycast_malisx2_libretro.so"
vulkan_frontend = "bin/retroarch-vulkan"
malisx2_legacy_kms = "frontend/lib/libplumos-malisx2-legacy-kms.so"
flycast_vulkan = (root / flycast_core).is_file()
if flycast_vulkan != (root / vulkan_frontend).is_file():
    raise SystemExit("Flycast MaliSX2 requires both its core and Vulkan RetroArch")
if flycast_vulkan:
    launcher = root / "bin/plumos-retroarch-launch"
    if 'retroarch=$PLUMOS_ROOT/bin/retroarch-vulkan\n' not in launcher.read_text():
        with (prototype / "patches/rk3566-flycast-malisx2-launch.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
    info = root / "info/flycast_malisx2_libretro.info"
    existing = (root / "info/flycast_libretro.info").read_text()
    info.write_text(existing.replace('corename = "Flycast"', 'corename = "Flycast (MaliSX2)"'))
    changed.update((flycast_core, vulkan_frontend, info.relative_to(root).as_posix()))

flycast2021_profile = "retroarch:flycast2021"
flycast2021_core = "cores/flycast2021_libretro.so"
flycast2021_license = "licenses/Flycast2021-LICENSE"
flycast2021_info = "info/flycast2021_libretro.info"
flycast2021 = (root / flycast2021_core).is_file()
if flycast2021:
    if not (root / flycast2021_license).is_file():
        raise SystemExit("Flycast 2021 requires its upstream license")
    launcher = root / "bin/plumos-retroarch-launch"
    if 'if [ "$core_id" = flycast2021 ]; then' not in launcher.read_text():
        with (prototype / "patches/rk3566-flycast2021-launch.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
    existing = (root / "info/flycast_libretro.info").read_text()
    (root / flycast2021_info).write_text(
        existing.replace('display_name = "Sega - Dreamcast/NAOMI (Flycast)"',
                         'display_name = "Sega - Dreamcast/NAOMI (Flycast 2021)"')
                .replace('corename = "Flycast"', 'corename = "Flycast 2021"')
    )
    changed.update((flycast2021_core, flycast2021_info, flycast2021_license))

flycast2021_malisx2_id = "flycast2021_malisx2"
flycast2021_malisx2_profile = f"retroarch:{flycast2021_malisx2_id}"
flycast2021_malisx2_core = f"cores/{flycast2021_malisx2_id}_libretro.so"
flycast2021_malisx2_info = f"info/{flycast2021_malisx2_id}_libretro.info"
flycast2021_malisx2 = flycast2021 and flycast_vulkan
if flycast2021_malisx2:
    launcher = root / "bin/plumos-retroarch-launch"
    if 'flycast_malisx2|flycast2021_malisx2)' not in launcher.read_text():
        with (prototype / "patches/rk3566-flycast2021-malisx2-launch.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
    shutil.copyfile(root / flycast2021_core, root / flycast2021_malisx2_core)
    (root / flycast2021_malisx2_info).write_text(
        (root / flycast2021_info).read_text().replace("Flycast 2021", "Flycast 2021 (MaliSX2)")
    )
    changed.update((flycast2021_malisx2_core, flycast2021_malisx2_info))

if flycast2021:
    launcher = root / "bin/plumos-retroarch-launch"
    text = launcher.read_text()
    if "restore_flycast_dmc() {" not in text and "plumos_dmc_apply 780000000" not in text:
        with (prototype / "patches/rk3566-flycast2021-dmc.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")

dmc_floor = "share/runtime/dmc-floor.sh"
if flycast2021 or (root / "emulator/standalone/armsx2/armsx2-sdl").is_file():
    path = root / dmc_floor
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(prototype / "emulators/dmc-floor.sh", path)
    changed.add(dmc_floor)

if flycast_vulkan and (root / malisx2_legacy_kms).is_file():
    launcher = root / "bin/plumos-retroarch-launch"
    original = launcher.read_text()
    anchor = "    unset VK_ADD_DRIVER_FILES\n    drm_preload=\n"
    configured = anchor + (
        '    if [ "$(uname -r)" = 4.19.172 ]; then\n'
        '        drm_preload="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"\n'
        '    fi\n'
    )
    if configured not in original:
        if original.count(anchor) != 1:
            raise SystemExit("Cannot locate the MaliSX2 DRM preload setting")
        write(launcher, original.replace(anchor, configured), original)
    changed.add(malisx2_legacy_kms)

for path in (
    *root.glob("components/*/manifest.json"),
    *root.glob("config/frontend/*.json"),
    root / "factory-defaults/system/settings.json",
):
    text = path.read_text()
    data = json.loads(text)
    updated = update_metadata(data)
    if path == root / "config/frontend/apps.json":
        apps = updated["apps"]
        if not any(app["id"] == "ppsspp" for app in apps):
            apps.append({
                "id": "ppsspp",
                "display_name": "PPSSPP",
                "kind": "emulator",
                "launch_profile": "shell:$PLUMOS_ROOT/bin/plumos-standalone-launch ppsspp --menu",
                "visible": True,
                "menu": "apps",
            })
    elif path == root / "config/frontend/systems.json":
        psp = next(system for system in updated["systems"] if system["id"] == "psp")
        if ppsspp_gles_profile not in psp["launch_profiles"]:
            psp["launch_profiles"].append(ppsspp_gles_profile)
        dreamcast = next(system for system in updated["systems"] if system["id"] == "dreamcast")
        if flycast_vulkan and flycast_profile not in dreamcast["launch_profiles"]:
            dreamcast["launch_profiles"].append(flycast_profile)
        if flycast2021 and flycast2021_profile not in dreamcast["launch_profiles"]:
            dreamcast["launch_profiles"].append(flycast2021_profile)
        if flycast2021_malisx2 and flycast2021_malisx2_profile not in dreamcast["launch_profiles"]:
            dreamcast["launch_profiles"].append(flycast2021_malisx2_profile)
    elif path == root / "config/frontend/runtime-coverage.json":
        psp = next(system for system in updated["systems"] if system["system_id"] == "psp")
        if not any(route["profile"] == ppsspp_gles_profile for route in psp["routes"]):
            ppsspp = next(route for route in psp["routes"] if route["profile"] == "standalone:ppsspp")
            psp["routes"].append({
                **ppsspp,
                "profile": ppsspp_gles_profile,
                "runtime_id": "ppsspp-gles",
                "renderer": "mali-g52-kmsdrm-gles2",
                "rendering": "mali-g52-kmsdrm-gles2",
            })
        dreamcast = next(system for system in updated["systems"] if system["system_id"] == "dreamcast")
        if flycast_vulkan and not any(route["profile"] == flycast_profile for route in dreamcast["routes"]):
            flycast = next(route for route in dreamcast["routes"] if route["profile"] == "retroarch:flycast")
            dreamcast["routes"].append({
                **flycast,
                "profile": flycast_profile,
                "runtime_id": "flycast_malisx2",
                "binary": flycast_core,
                "renderer": "malisx2-vulkan-kmsdrm",
            })
        if flycast2021 and not any(route["profile"] == flycast2021_profile for route in dreamcast["routes"]):
            flycast = next(route for route in dreamcast["routes"] if route["profile"] == "retroarch:flycast")
            dreamcast["routes"].append({
                **flycast,
                "profile": flycast2021_profile,
                "runtime_id": "flycast2021",
                "source_core_id": "flycast2021",
                "binary": flycast2021_core,
                "renderer": "hardware-gles",
                "license": {**flycast["license"], "path": flycast2021_license},
            })
        if flycast2021_malisx2 and not any(route["profile"] == flycast2021_malisx2_profile for route in dreamcast["routes"]):
            flycast = next(route for route in dreamcast["routes"] if route["profile"] == flycast2021_profile)
            dreamcast["routes"].append({
                **flycast,
                "profile": flycast2021_malisx2_profile,
                "runtime_id": flycast2021_malisx2_id,
                "binary": flycast2021_malisx2_core,
                "renderer": "malisx2-vulkan-kmsdrm",
            })
    elif path == root / "components/libretro-cores/manifest.json":
        cores = updated["cores"]
        if flycast_vulkan and not any(core["id"] == "flycast_malisx2" for core in cores):
            flycast = next(core for core in cores if core["id"] == "flycast")
            cores.append({
                **flycast,
                "id": "flycast_malisx2",
                "binary": Path(flycast_core).name,
                "rendering": "malisx2-vulkan-kmsdrm",
                "package_revision": "rk3566-malisx2-v1",
            })
        if flycast2021 and not any(core["id"] == "flycast2021" for core in cores):
            cores.append({
                **next(core for core in cores if core["id"] == "flycast"),
                "id": "flycast2021",
                "source": "https://github.com/metallic77/flycast.git",
                "source_commit": "603814c9f73b773c455d9a497f389d2f93a257fd",
                "binary": Path(flycast2021_core).name,
                "package_revision": "ROCKNIX-20261101",
            })
        if flycast2021_malisx2 and not any(core["id"] == flycast2021_malisx2_id for core in cores):
            flycast = next(core for core in cores if core["id"] == "flycast2021")
            cores.append({
                **flycast,
                "id": flycast2021_malisx2_id,
                "binary": Path(flycast2021_malisx2_core).name,
                "rendering": "malisx2-vulkan-kmsdrm",
            })
    if updated != data:
        write(path, json.dumps(updated, ensure_ascii=False, indent=2) + "\n", text)

for component in ("music-player", "nextcommander", "pyxel"):
    path = root / f"share/doc/{component}/README.txt"
    text = path.read_text()
    write(path, substitute(text).replace("for Bubble", "for plumOS-RK3566"), text)

# The v0.1.x public-key filename belongs to the old updater. Stamp the
# official key at the canonical path used by both fresh build paths.
update = root / "share/update"
(update / "plumos-bubble-update-public.pem").unlink(missing_ok=True)
key = update / "plumos-rk3566-update-public.pem"
key.write_bytes((prototype / "update/rk3566-update-public.pem").read_bytes())
key.chmod(0o644)
updater = update / "plumos-system-update.py"
text = updater.read_text()
configured = subprocess.run(
    ["sed", "-f", str(prototype / "update/configure-rk3566-update.sed")],
    input=text, text=True, check=True, stdout=subprocess.PIPE,
).stdout
write(updater, configured, text)

for path in root.glob("components/*/checksums.sha256"):
    text = path.read_text()
    entries = []
    for line in text.splitlines():
        digest, relative = line.split("  ", 1)
        relative = renames.get(relative, relative)
        if relative in changed:
            digest = hashlib.sha256((root / relative).read_bytes()).hexdigest()
        entries.append(f"{digest}  {relative}")
    new_files = ()
    if path.parent.name == "libretro-cores":
        if flycast_vulkan:
            new_files += (flycast_core, "info/flycast_malisx2_libretro.info")
        if flycast2021:
            new_files += (flycast2021_core, flycast2021_info, flycast2021_license)
        if flycast2021_malisx2:
            new_files += (flycast2021_malisx2_core, flycast2021_malisx2_info)
    elif path.parent.name == "retroarch" and flycast_vulkan:
        new_files = (vulkan_frontend,)
    elif path.parent.name == "standalone":
        if (root / malisx2_legacy_kms).is_file():
            new_files += (malisx2_legacy_kms,)
        if dmc_floor in changed:
            new_files += (dmc_floor,)
    recorded = {line.split("  ", 1)[1] for line in entries}
    for relative in new_files:
        if relative not in recorded:
            digest = hashlib.sha256((root / relative).read_bytes()).hexdigest()
            entries.append(f"{digest}  {relative}")
    write(path, "\n".join(entries) + "\n", text)

subprocess.run([sys.executable, str(prototype / "emulators/configure-armsx2.py"), str(root)], check=True)
