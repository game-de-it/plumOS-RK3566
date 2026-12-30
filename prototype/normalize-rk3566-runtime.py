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

# Refresh board detection and its consumer even when reusing an older SYSTEM.
for name in ("bin/plumos-board-model", "bin/plumos-network-control", "bin/plumos-storage-health"):
    shutil.copyfile(prototype / "system/usr/lib/plumos-353m/frontend" / name, root / name)
    (root / name).chmod(0o755)
    changed.add(name)

for path in (
    *root.glob("bin/plumos-*"),
    *root.glob("apps/portmaster/adapter/*.py"),
    *root.glob("apps/portmaster/adapter/shims/python*"),
    root / "apps/portmaster/adapter/control.txt",
    payload / "manage-sd2",
):
    edit_text(path)

# Share the TF2 controller selection with runtime updates on pre-exFAT SYSTEMs.
subprocess.run([sys.executable, str(prototype / "storage/configure.py"), str(root)], check=True)
changed.update("bin/" + name for name in ("plumos-mount-sd2", "plumos-manage-sd2",
                                          "plumos-sd2-repair", "plumos-storage-health-core"))

# Refresh the hardware audio policy when the build starts from an existing SYSTEM.
audio_route = "bin/plumos-rk3566-audio-route"
shutil.copyfile(prototype / "emulators/plumos-rk3566-audio-route", root / audio_route)
(root / audio_route).chmod(0o755)
changed.add(audio_route)
audio_output = "bin/plumos-audio-output"
shutil.copyfile(prototype / "emulators/plumos-rk3566-audio-output", root / audio_output)
(root / audio_output).chmod(0o755)
changed.add(audio_output)
router_script = (root / audio_output).read_text()
for abi, token in (("alsa-lib", "@ROUTER64@"), ("alsa-lib-armhf", "@ROUTER32@")):
    module = f"lib/{abi}/libasound_module_pcm_plumos_hotplug.so"
    changed.add(module)
    router_script = router_script.replace(token, hashlib.sha256((root / module).read_bytes()).hexdigest())
(root / audio_output).write_text(router_script)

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

text = launcher.read_text()
ppsspp_gkd_display = r"""            ppsspp_model=$("$BB" tr -d '\000' </proc/device-tree/model 2>/dev/null || :)
            if [ "$ppsspp_model" = 'GameKiddy GKD Geek' ] || [ "$ppsspp_model" = 'GameKiddy GKDmini PRO' ]; then
                export PLUMOS_GKD_MALISX2_PRIMARY_PLANE=1
                export LD_PRELOAD="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"
            elif [ "$("$BB" uname -r)" = 4.19.172 ]; then
                export LD_PRELOAD="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"
            fi
"""
if ppsspp_gkd_display not in text:
    ppsspp_bubble_display = r"""            if [ "$("$BB" tr -d '\000' </proc/device-tree/model 2>/dev/null || :)" = 'GameKiddy GKD Geek' ]; then
                export PLUMOS_GKD_MALISX2_PRIMARY_PLANE=1
                export LD_PRELOAD="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"
            elif [ "$("$BB" uname -r)" = 4.19.172 ]; then
                export LD_PRELOAD="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"
            fi
"""
    ppsspp_legacy_display = r"""            if [ "$("$BB" uname -r)" = 4.19.172 ]; then
                export LD_PRELOAD="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"
            fi
"""
    old_display = ppsspp_bubble_display if ppsspp_bubble_display in text else ppsspp_legacy_display
    if text.count(old_display) != 1:
        raise SystemExit("Cannot locate the PPSSPP MaliSX2 display selection")
    write(launcher, text.replace(old_display, ppsspp_gkd_display, 1), text)
    changed.add("bin/plumos-standalone-launch")

ppsspp_gles_profile = "standalone:ppsspp-gles"

mame2010_profile = "retroarch:mame2010"
mame2010_core = "cores/mame2010_libretro.so"
mame2010_info = "info/mame2010_libretro.info"
mame2010_license = "licenses/MAME2010-LICENSE"
mame2010_systems = {"arcade", "mame2003plus"}
mame2010 = (root / mame2010_core).is_file()
if mame2010:
    (root / mame2010_info).write_text(
        'display_name = "Arcade (MAME 2010)"\n'
        'corename = "MAME 2010"\n'
        'supported_extensions = "zip|7z|chd"\n'
        'license = "MAME Noncommercial"\n'
    )

flycast_profile = "retroarch:flycast_malisx2"
flycast_core = "cores/flycast_malisx2_libretro.so"
vulkan_frontend = "bin/retroarch-vulkan"
malisx2_legacy_kms = "frontend/lib/libplumos-malisx2-legacy-kms.so"
n64_malisx2_id = "mupen64plus_next_malisx2"
n64_malisx2_profile = f"retroarch:{n64_malisx2_id}"
n64_malisx2_core = f"cores/{n64_malisx2_id}_libretro.so"
n64_malisx2_info = f"info/{n64_malisx2_id}_libretro.info"
n64_malisx2_license = "licenses/Mupen64Plus-Next-MaliSX2-LICENSE"
n64_malisx2 = (root / n64_malisx2_core).is_file()
parallel_n64_vulkan = (root / "cores/parallel_n64_malisx2_libretro.so").is_file()
ares_n64 = (root / "cores/ares_n64_libretro.so").is_file()
n64_alternatives = {}
if parallel_n64_vulkan:
    parallel_binary = root / "cores/parallel_n64_malisx2_libretro.so"
    shutil.copyfile(parallel_binary, root / "cores/parallel_n64_gles_libretro.so")
    for core_id, renderer in (
        ("parallel_n64_gles", "hardware-gles"),
        ("parallel_n64_malisx2", "malisx2-vulkan-kmsdrm"),
    ):
        n64_alternatives[core_id] = {
            "renderer": renderer,
            "source": "https://github.com/libretro/parallel-n64.git",
            "source_commit": "7baf0f5ceb592682c945d2212eb76faf8d6dd681",
            "license": "licenses/ParaLLEl-N64-Vulkan-LICENSE",
            "spdx": "GPL-2.0-only",
            "name": "ParaLLEl N64 (GLideN64)",
        }
if ares_n64:
    n64_alternatives["ares_n64"] = {
        "renderer": "malisx2-vulkan-kmsdrm",
        "source": "https://github.com/altiereslima/Ares-n64-Libretro.git",
        "source_commit": "920026ea1117bea52b0f6d616ebe28f9d79d7260",
        "license": "licenses/ares-N64-LICENSE",
        "spdx": "ISC",
        "name": "ares N64",
    }
flycast_vulkan = (root / flycast_core).is_file()
swanstation_id = "swanstation_malisx2"
swanstation_profile = f"retroarch:{swanstation_id}"
swanstation_core = f"cores/{swanstation_id}_libretro.so"
swanstation_info = f"info/{swanstation_id}_libretro.info"
swanstation_license = "licenses/SwanStation-MaliSX2-LICENSE"
swanstation = (root / swanstation_core).is_file()
vulkan_retroarch = (root / vulkan_frontend).is_file() or (
    flycast_vulkan or n64_malisx2 or bool(n64_alternatives) or swanstation
)
if vulkan_retroarch:
    if not (root / vulkan_frontend).is_file():
        raise SystemExit("MaliSX2 cores require Vulkan RetroArch")
    launcher = root / "bin/plumos-retroarch-launch"
    if 'retroarch=$PLUMOS_ROOT/bin/retroarch-vulkan\n' not in launcher.read_text():
        with (prototype / "patches/rk3566-flycast-malisx2-launch.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
    changed.add(vulkan_frontend)
if flycast_vulkan:
    info = root / "info/flycast_malisx2_libretro.info"
    existing = (root / "info/flycast_libretro.info").read_text()
    info.write_text(existing.replace('corename = "Flycast"', 'corename = "Flycast (MaliSX2)"'))
    changed.update((flycast_core, info.relative_to(root).as_posix()))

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
flycast2021_malisx2 = flycast2021 and vulkan_retroarch
if flycast2021_malisx2 or n64_malisx2 or n64_alternatives:
    launcher = root / "bin/plumos-retroarch-launch"
    if 'flycast_malisx2|flycast2021_malisx2' not in launcher.read_text():
        with (prototype / "patches/rk3566-flycast2021-malisx2-launch.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
if n64_malisx2 or n64_alternatives:
    if f"|{n64_malisx2_id}" not in launcher.read_text():
        with (prototype / "patches/rk3566-n64-malisx2-launch.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
if n64_alternatives:
    if 'parallel_n64_malisx2|ares_n64) malisx2=1' not in launcher.read_text():
        with (prototype / "patches/rk3566-n64-alternatives-launch.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
    for core_id, core in n64_alternatives.items():
        if not (root / core["license"]).is_file():
            raise SystemExit(f"{core_id} requires its upstream license")
        extensions = "n64|v64|z64|zip" if core_id == "ares_n64" else "n64|v64|z64|zip|7z"
        api = "OpenGL ES 3.x" if core_id == "parallel_n64_gles" else "Vulkan"
        (root / f"info/{core_id}_libretro.info").write_text(
            f'display_name = "Nintendo 64 ({core["name"]}, {api})"\n'
            f'corename = "{core["name"]}"\n'
            f'supported_extensions = "{extensions}"\n'
            f'license = "{core["spdx"]}"\n'
            f'required_hw_api = "{api}"\n'
            'categories = "Emulator"\nsystemname = "Nintendo 64"\n'
            'database = "Nintendo - Nintendo 64"\nhw_render = "true"\n'
            'is_experimental = "true"\nsavestate = "true"\n'
        )
        changed.update((f"cores/{core_id}_libretro.so", f"info/{core_id}_libretro.info", core["license"]))
if swanstation:
    source_notice = (root / swanstation_license).read_text().splitlines()
    swanstation_source = source_notice[0].removeprefix("SwanStation source: ")
    swanstation_revision = source_notice[1].removeprefix("Revision: ")
    if 'swanstation_malisx2) malisx2=1' not in launcher.read_text():
        with (prototype / "patches/rk3566-swanstation-malisx2-launch.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
    source = (root / "info/km_duckswanstation_xtreme_amped_libretro.info").read_text()
    source = source.replace('corename = "SwanStation"', 'corename = "SwanStation (MaliSX2)"')
    source = source.replace('PlayStation (SwanStation)"', 'PlayStation (SwanStation / MaliSX2)"')
    source = source[:source.index('description = ')] + (
        'description = "SwanStation with MaliSX2 Vulkan. Uses OpenBIOS if no matching console BIOS is installed."\n'
    )
    (root / swanstation_info).write_text(source)
    changed.update((swanstation_core, swanstation_info, swanstation_license))
if n64_malisx2:
    if not (root / n64_malisx2_license).is_file():
        raise SystemExit("N64 MaliSX2 requires its upstream license")
    source = (root / "info/mupen64plus_next_libretro.info").read_text()
    source = source.replace('corename = "Mupen64Plus-Next"', 'corename = "Mupen64Plus-Next (MaliSX2)"')
    source = source.replace('64 (Mupen64Plus-Next)"', '64 (Mupen64Plus-Next / MaliSX2)"')
    source = source.replace('OpenGL Core >= 3.3 | OpenGL ES >= 2.0', 'Vulkan')
    source = source.replace('is_experimental = "false"', 'is_experimental = "true"')
    source = source[:source.index('description = ')] + (
        'description = "Mupen64Plus-Next with ParaLLEl-RDP and ParaLLEl-RSP on MaliSX2 Vulkan."\n'
    )
    (root / n64_malisx2_info).write_text(source)
    changed.update((n64_malisx2_core, n64_malisx2_info, n64_malisx2_license))
if flycast2021_malisx2:
    original = launcher.read_text()
    flycast2021_pacing = 'if [ "$core_id" = flycast2021 ]; then\n    # Match ROCKNIX'
    write(launcher, original.replace(
        flycast2021_pacing,
        'if [ "$core_id" = flycast2021 ] || [ "$core_id" = flycast2021_malisx2 ]; then\n    # Match ROCKNIX',
    ), original)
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
performance_runner = "bin/plumos-performance-run"
(root / dmc_floor).parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(prototype / "emulators/dmc-floor.sh", root / dmc_floor)
shutil.copyfile(prototype / "emulators/plumos-performance-run", root / performance_runner)
(root / performance_runner).chmod(0o755)
uv_helper = "share/runtime/rgb20pro-undervolt.py"
shutil.copyfile(prototype / "emulators/rgb20pro-undervolt.py", root / uv_helper)
sx_helper = "bin/rgb20sx-uv"
shutil.copyfile(prototype / "emulators/rgb20sx-uv", root / sx_helper)
(root / sx_helper).chmod(0o755)
changed.update((dmc_floor, performance_runner, uv_helper, sx_helper))

if vulkan_retroarch and (root / malisx2_legacy_kms).is_file():
    launcher = root / "bin/plumos-retroarch-launch"
    original = launcher.read_text()
    anchor = "    unset VK_ADD_DRIVER_FILES\n    drm_preload=\n"
    legacy = anchor + (
        '    if [ "$(uname -r)" = 4.19.172 ]; then\n'
        '        drm_preload="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"\n'
        '    fi\n'
    )
    bubble_configured = anchor + (
        '    unset PLUMOS_GKD_MALISX2_PRIMARY_PLANE\n'
        '    if [ "$("$BB" tr -d \'\\000\' </proc/device-tree/model 2>/dev/null || :)" = \'GameKiddy GKD Geek\' ]; then\n'
        '        export PLUMOS_GKD_MALISX2_PRIMARY_PLANE=1\n'
        '        drm_preload="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"\n'
        '    elif [ "$(uname -r)" = 4.19.172 ]; then\n'
        '        drm_preload="$PLUMOS_ROOT/frontend/lib/libplumos-malisx2-legacy-kms.so"\n'
        '    fi\n'
    )
    configured = bubble_configured.replace(
        '    if [ "$("$BB" tr -d \'\\000\' </proc/device-tree/model 2>/dev/null || :)" = \'GameKiddy GKD Geek\' ]; then\n',
        '    display_model=$("$BB" tr -d \'\\000\' </proc/device-tree/model 2>/dev/null || :)\n'
        '    if [ "$display_model" = \'GameKiddy GKD Geek\' ] || [ "$display_model" = \'GameKiddy GKDmini PRO\' ]; then\n',
    )
    if configured not in original:
        old = next((block for block in (bubble_configured, legacy, anchor) if block in original), None)
        if old is None or original.count(old) != 1:
            raise SystemExit("Cannot locate the MaliSX2 DRM preload setting")
        write(launcher, original.replace(old, configured), original)
    changed.add(malisx2_legacy_kms)

shader_root = root / "share/retroarch/shaders"
if vulkan_retroarch:
    launcher = root / "bin/plumos-retroarch-launch"
    if 'shader_setting=$shader_user/$system.txt' not in launcher.read_text():
        with (prototype / "patches/rk3566-retroarch-shaders.patch").open() as patch:
            subprocess.run(["patch", "--batch", "--forward", "-p1", "-d", str(root)],
                           stdin=patch, check=True)
        changed.add("bin/plumos-retroarch-launch")
    subprocess.run([sys.executable, str(prototype / "emulators/stage-retroarch-lcd-shaders.py"),
                    str(shader_root)], check=True)
    shutil.copytree(prototype / "emulators/shaders/crt", shader_root / "crt", dirs_exist_ok=True)
    subprocess.run([sys.executable, str(prototype / "emulators/stage-libretro-shaders.py"),
                    str(shader_root)], check=True)
    shader_files = tuple(sorted(str(path.relative_to(root)) for path in shader_root.rglob("*") if path.is_file()))
    changed.update(shader_files)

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
        for system in updated["systems"]:
            system["default_cpu_policy"] = "ondemand"
            system.pop("default_cpu_freq_khz", None)
        if mame2010:
            for system in updated["systems"]:
                if system["id"] in mame2010_systems and mame2010_profile not in system["launch_profiles"]:
                    system["launch_profiles"].append(mame2010_profile)
        if swanstation:
            psx = next(system for system in updated["systems"] if system["id"] == "psx")
            if swanstation_profile not in psx["launch_profiles"]:
                psx["launch_profiles"].append(swanstation_profile)
        if n64_malisx2 or n64_alternatives:
            n64 = next(system for system in updated["systems"] if system["id"] == "n64")
            profiles = ([n64_malisx2_profile] if n64_malisx2 else []) + [
                f"retroarch:{core_id}" for core_id in n64_alternatives
            ]
            n64["launch_profiles"].extend(profile for profile in profiles if profile not in n64["launch_profiles"])
        psp = next(system for system in updated["systems"] if system["id"] == "psp")
        if ppsspp_gles_profile not in psp["launch_profiles"]:
            psp["launch_profiles"].append(ppsspp_gles_profile)
        dreamcast = next(system for system in updated["systems"] if system["id"] == "dreamcast")
        if flycast2021_malisx2:
            dreamcast["default_launch_profile"] = flycast2021_malisx2_profile
        if flycast_vulkan and flycast_profile not in dreamcast["launch_profiles"]:
            dreamcast["launch_profiles"].append(flycast_profile)
        if flycast2021 and flycast2021_profile not in dreamcast["launch_profiles"]:
            dreamcast["launch_profiles"].append(flycast2021_profile)
        if flycast2021_malisx2 and flycast2021_malisx2_profile not in dreamcast["launch_profiles"]:
            dreamcast["launch_profiles"].append(flycast2021_malisx2_profile)
    elif path == root / "config/frontend/runtime-coverage.json":
        if mame2010:
            for system in updated["systems"]:
                if system["system_id"] not in mame2010_systems:
                    continue
                if any(route["profile"] == mame2010_profile for route in system["routes"]):
                    continue
                base = next(route for route in system["routes"] if route["profile"] == "retroarch:mame2003_plus")
                system["routes"].append({
                    **base,
                    "profile": mame2010_profile,
                    "runtime_id": "mame2010",
                    "source_core_id": "mame2010",
                    "binary": mame2010_core,
                    "core_supported_extensions": ["zip", "7z", "chd"],
                    "license": {**base["license"], "path": mame2010_license},
                })
        if swanstation:
            psx = next(system for system in updated["systems"] if system["system_id"] == "psx")
            base = next(route for route in psx["routes"]
                        if route["profile"] == "retroarch:km_duckswanstation_xtreme_amped")
            route = {
                **base,
                "profile": swanstation_profile,
                "runtime_id": swanstation_id,
                "source_core_id": "swanstation",
                "binary": swanstation_core,
                "renderer": "malisx2-vulkan-kmsdrm",
                "content_extensions": [ext for ext in psx["extensions"] if ext in base["core_supported_extensions"]],
                "license": {**base["license"], "path": swanstation_license, "declared": "GPL-3.0-or-later"},
                "save_supported": True,
            }
            index = next((i for i, old in enumerate(psx["routes"]) if old["profile"] == swanstation_profile),
                         len(psx["routes"]))
            psx["routes"][index:index + 1] = [route]
        if n64_alternatives:
            n64 = next(system for system in updated["systems"] if system["system_id"] == "n64")
            for core_id, core in n64_alternatives.items():
                profile = f"retroarch:{core_id}"
                base = next(route for route in n64["routes"] if route["runtime_id"] == "parallel_n64")
                ares = core_id == "ares_n64"
                extensions = ["z64", "n64", "v64", "zip"]
                route = {
                    **base,
                    "profile": profile,
                    "runtime_id": core_id,
                    "source_core_id": "ares_n64" if ares else "parallel_n64",
                    "binary": f"cores/{core_id}_libretro.so",
                    "renderer": core["renderer"],
                    "content_extensions": extensions if ares else [*extensions, "7z"],
                    "core_supported_extensions": extensions if ares else [*extensions, "7z", "bin", "u1", "ndd"],
                    "bios": {**base["bios"], "files": []} if ares else base["bios"],
                    "license": {**base["license"], "path": core["license"], "declared": core["spdx"]},
                    "save_supported": True,
                }
                index = next((i for i, old in enumerate(n64["routes"]) if old["profile"] == profile),
                             len(n64["routes"]))
                n64["routes"][index:index + 1] = [route]
        if n64_malisx2:
            n64 = next(system for system in updated["systems"] if system["system_id"] == "n64")
            if not any(route["profile"] == n64_malisx2_profile for route in n64["routes"]):
                mupen = next(route for route in n64["routes"] if route["runtime_id"] == "mupen64plus_next")
                n64["routes"].append({
                    **mupen,
                    "profile": n64_malisx2_profile,
                    "runtime_id": n64_malisx2_id,
                    "binary": n64_malisx2_core,
                    "renderer": "malisx2-vulkan-kmsdrm",
                    "rendering": "malisx2-vulkan-kmsdrm",
                    "license": {**mupen["license"], "path": n64_malisx2_license},
                })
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
        if flycast2021_malisx2:
            dreamcast["default_launch_profile"] = flycast2021_malisx2_profile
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
        if mame2010 and not any(core["id"] == "mame2010" for core in cores):
            cores.append({
                "id": "mame2010",
                "source": "https://github.com/libretro/mame2010-libretro.git",
                "source_commit": "16a9093cf0fded4895c035e7fb01e88f38eaf08d",
                "binary": Path(mame2010_core).name,
                "binary_aliases": [],
                "rendering": "software",
                "package_revision": "rk3566-mame2010-v1",
                "system_asset_root": "",
                "runtime_libraries": [],
            })
        if swanstation:
            record = {
                "id": swanstation_id,
                "source": swanstation_source,
                "source_commit": swanstation_revision,
                "binary": Path(swanstation_core).name,
                "binary_aliases": [],
                "rendering": "malisx2-vulkan-kmsdrm",
                "package_revision": "rk3566-swanstation-malisx2-v1",
                "system_asset_root": "",
                "runtime_libraries": [],
            }
            index = next((i for i, core in enumerate(cores) if core["id"] == swanstation_id), len(cores))
            cores[index:index + 1] = [record]
        for core_id, core in n64_alternatives.items():
            record = {
                "id": core_id,
                "source": core["source"],
                "source_commit": core["source_commit"],
                "binary": f"{core_id}_libretro.so",
                "binary_aliases": [],
                "rendering": core["renderer"],
                "package_revision": "rk3566-n64-alternatives-v1",
                "system_asset_root": "",
                "runtime_libraries": [],
            }
            index = next((i for i, item in enumerate(cores) if item["id"] == core_id), len(cores))
            cores[index:index + 1] = [record]
        if n64_malisx2:
            mupen = next(core for core in cores if core["id"] == "mupen64plus_next")
            n64_core = {
                **mupen,
                "id": n64_malisx2_id,
                "binary": Path(n64_malisx2_core).name,
                "package_revision": "rk3566-n64-malisx2-v1",
                "patch_sha256": hashlib.sha256(
                    (prototype / "emulators/rk3566-n64-malisx2.patch").read_bytes()
                ).hexdigest(),
                "rendering": "malisx2-vulkan-kmsdrm",
            }
            existing = next((index for index, core in enumerate(cores) if core["id"] == n64_malisx2_id), len(cores))
            cores[existing:existing + 1] = [n64_core]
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
subprocess.run([sys.executable, str(prototype / "update/configure-progress.py"), str(updater)], check=True)
changed.add(updater.relative_to(root).as_posix())

arc_sdl_selector = '"Powkiddy RGB10 Max 3"|"Powkiddy RGB10MAX3"'
for launcher_name in ("plumos-standalone-launch", "plumos-pyxel-launch"):
    arc_launcher = root / "bin" / launcher_name
    original = text = arc_launcher.read_text()
    panel_selector = arc_sdl_selector + '|"Anbernic RG ARC"|"GameMT E5 Plus")'
    for previous in (arc_sdl_selector + ")", arc_sdl_selector + '|"Anbernic RG ARC")'):
        text = text.replace(previous, panel_selector)
    write(arc_launcher, text, original)

arc_yaba_defaults = root / "factory-defaults/standalone/yabasanshiro"
arc_yaba_keymap = arc_yaba_defaults / "keymapv2-arc.json"
arc_yaba_config = json.loads((arc_yaba_defaults / "keymapv2.json").read_text())
for name, buttons in arc_yaba_config.items():
    if name.startswith("0_retrogame_joypad_"):
        for button, index in {"a": 1, "b": 0, "c": 12, "x": 2, "y": 3, "z": 11, "l": 4, "r": 5}.items():
            buttons[button]["id"] = index
arc_yaba_keymap.write_text(json.dumps(arc_yaba_config, indent=2) + "\n")
arc_yaba_setup = root / "share/runtime/yabasanshiro-keymap.sh"
arc_yaba_setup.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(prototype / "emulators/yabasanshiro-keymap.sh", arc_yaba_setup)
arc_yaba_setup.chmod(0o755)
arc_md_defaults = root / "factory-defaults/retroarch/rg-arc-genesis-plus-gx.rmp"
arc_md_defaults.write_text(
    'input_libretro_device_p1 = "513"\n'
    'input_player1_btn_a = "1"\n'  # Face A -> Genesis A (RetroPad Y).
    'input_player1_btn_r3 = "8"\n'  # Face C -> Genesis C (RetroPad A).
    'input_player1_btn_x = "10"\n'  # Face X -> Genesis X (RetroPad L).
    'input_player1_btn_y = "9"\n'  # Face Y -> Genesis Y (RetroPad X).
    'input_player1_btn_l3 = "11"\n'  # Face Z -> Genesis Z (RetroPad R).
    'input_player1_btn_l = "-1"\n'
    'input_player1_btn_r = "-1"\n'
)
arc_standalone = root / "bin/plumos-standalone-launch"
text = arc_standalone.read_text()
old_yaba_seed = '''    if [ ! -s "$active_keymap" ]; then
        "$BB" cp "$factory_keymap" "$active_keymap.next"
        "$BB" sync
        "$BB" mv "$active_keymap.next" "$active_keymap"
    fi
'''
new_yaba_seed = '''    model=$("$BB" tr -d '\\000' </proc/device-tree/model 2>/dev/null || :)
    "$PLUMOS_ROOT/share/runtime/yabasanshiro-keymap.sh" "$model" "${factory_keymap%/*}" "$active_keymap"
    if [ -n "${rgb10_sdl_dir:-}" ]; then
        kms_sdl2=$rgb10_sdl_dir/libSDL2-2.0.so.0
    fi
'''
previous_yaba_seed = new_yaba_seed.replace(
    'if [ -n "${rgb10_sdl_dir:-}" ]; then',
    "if [ \"$model\" = 'Anbernic RG ARC' ] && [ -n \"${rgb10_sdl_dir:-}\" ]; then",
)
configured = text.replace(previous_yaba_seed, new_yaba_seed, 1)
if new_yaba_seed not in configured and configured.count(old_yaba_seed) != 1:
    raise SystemExit("Missing YabaSanshiro factory keymap setup")
write(arc_standalone, configured.replace(old_yaba_seed, new_yaba_seed, 1), text)

text = arc_standalone.read_text()
pcsx_arc_defaults = '''# Keep emulation and PCM moving when video presentation runs late.
if [ "$("$BB" tr -d '\\000' </proc/device-tree/model 2>/dev/null || :)" = 'Anbernic RG ARC' ] &&
   ! "$BB" grep -Eq '^[[:space:]]*frameskip4[[:space:]]*=' "$active_config"; then
    printf '\\nframeskip4 = 0\\n' >>"$active_config"
fi
'''
if pcsx_arc_defaults not in text:
    anchor = 'configured_gpu="$("$BB" awk'
    if text.count(anchor) != 1:
        raise SystemExit("Missing PCSX-ReARMed config setup")
    write(arc_standalone, text.replace(anchor, pcsx_arc_defaults + anchor, 1), text)

portmaster_runtime = root / "bin/plumos-portmaster-runtime"
text = portmaster_runtime.read_text()
old_portmaster_sdl = '''  link_one libSDL2-2.0.so.0 \\
    "${PLUMOS_ROOT}/apps/pyxel/lib/libSDL2-2.0.so.0"
'''
new_portmaster_sdl = '''  sdl="${PLUMOS_ROOT}/apps/pyxel/lib/libSDL2-2.0.so.0"
  case "$(tr -d '\\000' </proc/device-tree/model 2>/dev/null || :)" in
    'GameMT E5 Plus'|'Anbernic RG ARC'|'Powkiddy RGB10 Max 3'|'Powkiddy RGB10MAX3')
      panel_sdl="${PLUMOS_ROOT}/lib/rgb10max3/libSDL2-2.0.so.0"
      [ ! -f "$panel_sdl" ] || sdl=$panel_sdl
      ;;
  esac
  link_one libSDL2-2.0.so.0 "$sdl"
'''
old_portmaster_sdl_arc = new_portmaster_sdl.replace("'GameMT E5 Plus'|", "")
if old_portmaster_sdl_arc in text:
    old_portmaster_sdl = old_portmaster_sdl_arc
if new_portmaster_sdl not in text and text.count(old_portmaster_sdl) != 1:
    raise SystemExit("Missing PortMaster SDL selection")
write(portmaster_runtime, text.replace(old_portmaster_sdl, new_portmaster_sdl, 1), text)

retroarch_menu = root / "bin/plumos-retroarch-menu-launch"
text = retroarch_menu.read_text()
old_menu_video = 'case "$(get_config_string menu_driver)" in\n    xmb|ozone)'
new_menu_video = '''# The RG-ARC menu uses a GLES surface with the panel scanout transform.
model=$("$BB" tr -d '\\000' </proc/device-tree/model 2>/dev/null || :)
case "$model:$(get_config_string menu_driver)" in
    'GameMT E5 Plus:'*|'Anbernic RG ARC:'*|*:xmb|*:ozone)'''
old_menu_video_arc = new_menu_video.replace("'GameMT E5 Plus:'*|", "")
if old_menu_video_arc in text:
    old_menu_video = old_menu_video_arc
if new_menu_video not in text and text.count(old_menu_video) != 1:
    raise SystemExit("Missing RetroArch menu video selection")
write(retroarch_menu, text.replace(old_menu_video, new_menu_video, 1), text)

retroarch_factory = root / "factory-defaults/retroarch/retroarch-rk3566.cfg"
text = retroarch_factory.read_text()
old_filtering = 'video_smooth = "true"\n'
new_filtering = 'video_smooth = "false"\n'
if text.count(old_filtering) + text.count(new_filtering) != 1:
    raise SystemExit(f"Unexpected bilinear filtering setting in {retroarch_factory}")
defaults = text.replace(old_filtering, new_filtering)
if vulkan_retroarch:
    defaults = defaults.replace('video_shader_enable = "false"', 'video_shader_enable = "true"')
# Avoid formatting per-frame debug messages in the cores. Keep RetroArch
# diagnostics and the core's INFO, WARN and ERROR callbacks available.
old_log_level = 'libretro_log_level = "0"\n'
new_log_level = 'libretro_log_level = "1"\n'
if defaults.count(old_log_level) + defaults.count(new_log_level) != 1:
    raise SystemExit("Unexpected RetroArch core logging default")
write(retroarch_factory, defaults.replace(old_log_level, new_log_level), text)

retroarch_merge = root / "bin/plumos-retroarch-config-merge"
text = retroarch_merge.read_text()
# A reused SYSTEM can still have the migration from the temporary workaround.
# Existing active settings remain user preferences.
legacy_filtering_migration = r'''# Adopt the new scaling default once for configurations that still have the
# previous factory value. Subsequent changes in the RetroArch menu are kept.
filtering_marker=$state_dir/rk3566-bilinear-v1
if [ ! -e "$filtering_marker" ] &&
   $BB grep -qx 'video_smooth = "true"' "$factory"; then
    if $BB grep -qx 'video_smooth = "false"' "$config"; then
        filtering_backup=$state_dir/pre-rk3566-bilinear.cfg
        [ -e "$filtering_backup" ] || atomic_copy "$config" "$filtering_backup"
        filtering_next=${config}.next.$$
        $BB sed 's/^video_smooth = "false"$/video_smooth = "true"/' \
            "$config" >"$filtering_next"
        $BB sync
        $BB mv "$filtering_next" "$config"
        $BB sync
        result=migrated-rk3566-bilinear
    fi
    : >"$filtering_marker"
fi

'''
merge = text.replace(legacy_filtering_migration, "", 1)
log_migration = r'''# Replace the old factory DEBUG setting once. Leave subsequent edits,
# custom configs and users with other log levels alone.
log_marker=$state_dir/rk3566-core-log-v1
if [ ! -e "$log_marker" ] &&
   [ "$config" = "$PLUMOS_ROOT/config/retroarch/retroarch-rk3566.cfg" ] &&
   $BB grep -qx 'libretro_log_level = "1"' "$factory"; then
    if $BB grep -qx 'libretro_log_level = "0"' "$config" &&
       $BB grep -qx 'log_verbosity = "true"' "$config"; then
        log_backup=$state_dir/pre-rk3566-core-log.cfg
        [ -e "$log_backup" ] || atomic_copy "$config" "$log_backup"
        log_next=${config}.next.$$
        $BB sed 's/^libretro_log_level = "0"$/libretro_log_level = "1"/' \
            "$config" >"$log_next"
        $BB mv "$log_next" "$config"
    fi
    : >"$log_marker"
fi

'''
marker_write = r'''printf '%s\n' "$factory_sha256" >"$marker.next"'''
if merge.count(marker_write) != 1:
    raise SystemExit("Unexpected RetroArch config merge marker")
if log_migration not in merge:
    merge = merge.replace(marker_write, log_migration + marker_write)
write(retroarch_merge, merge, text)

# DraStic uses separate ready/presented markers, independent of stderr.
standalone = root / "bin/plumos-standalone-launch"
text = standalone.read_text()
quiet = text.replace("PLUMOS_DRASTIC_DEBUG_LEVEL:-DEBUG", "PLUMOS_DRASTIC_DEBUG_LEVEL:-ERROR")
quiet = quiet.replace("*) drastic_debug_level=DEBUG ;;", "*) drastic_debug_level=ERROR ;;")
if quiet.count("PLUMOS_DRASTIC_DEBUG_LEVEL:-ERROR") != 1 or quiet.count("*) drastic_debug_level=ERROR ;;") != 1:
    raise SystemExit("Unexpected DraStic debug level handling")
write(standalone, quiet, text)

arc_retroarch = root / "bin/plumos-retroarch-launch"
text = arc_retroarch.read_text()
# Explicit shader and Vulkan branches are resolved before the software default.
legacy_gles_profiles = "    ?*:*:*|*:*:xmb|*:*:ozone|"
legacy_drm_default = "            printf '%s\\n' 'video_driver = \"drm\"'\n"
if legacy_gles_profiles in text:
    profiles = text.index(legacy_gles_profiles)
    gles_body = text.index("        {\n", profiles)
    drm_branch = text.index("    *)\n", gles_body)
    case_end = text.index("\nesac\n", drm_branch) + 1
    if legacy_drm_default not in text[drm_branch:case_end]:
        raise SystemExit("Missing RetroArch software DRM default")
    future = text[:profiles] + "    *)\n" + text[gles_body:drm_branch] + text[case_end:]
    write(arc_retroarch, future, text)
    text = future

arc_ra_hook = '''arc_six_button=0
if [ "$system" = megadrive ] && [ "$core_id" = genesis_plus_gx ] &&
    [ "$("$BB" tr -d '\\000' </proc/device-tree/model 2>/dev/null || :)" = 'Anbernic RG ARC' ]; then
    arc_six_button=1
    remaps=$PLUMOS_ROOT/config/retroarch/remaps/rg-arc
    remap="$remaps/Genesis Plus GX/Genesis Plus GX.rmp"
    if [ ! -e "$remap" ]; then
        "$BB" mkdir -p "${remap%/*}"
        "$BB" cp "$PLUMOS_ROOT/factory-defaults/retroarch/rg-arc-genesis-plus-gx.rmp" "$remap"
    fi
    printf 'input_remapping_directory = "%s"\\n' "$remaps" >>"$append_config"
    printf '%s\\n' 'input_remap_sort_by_controller_enable = "false"' >>"$append_config"
fi
'''
arc_ra_anchor = 'if [ "$core_id" = atari800 ]; then'
arc_session_anchor = 'if [ -n "$user_shader" ] ||'
if arc_ra_hook not in text:
    if text.count(arc_ra_anchor) != 1 or text.count(arc_session_anchor) != 1:
        raise SystemExit("Missing RetroArch session setup for the RG-ARC core remap")
    future = text.replace(arc_ra_anchor, arc_ra_hook + arc_ra_anchor, 1)
    future = future.replace(arc_session_anchor, 'if [ "$arc_six_button" -eq 1 ] ||\n   ' + arc_session_anchor[3:], 1)
    write(arc_retroarch, future, text)

arc_n64_defaults = root / "factory-defaults/retroarch/rg-arc-mupen64-malisx2.rmp"
shutil.copyfile(prototype / "emulators/rg-arc-mupen64-malisx2.rmp", arc_n64_defaults)

text = arc_retroarch.read_text()
arc_n64_start = "arc_n64_remap=0\n"
arc_n64_hook = arc_n64_start + """core_name=
stickless_model="$("$BB" tr -d '\\000' </proc/device-tree/model 2>/dev/null || :)"
case "$stickless_model" in
    'Anbernic RG ARC'|'GameKiddy GKDmini PRO')
        case "$system:$core_id" in
            n64:mupen64plus_next) core_name='Mupen64Plus-Next' ;;
            n64:mupen64plus_next_malisx2) core_name='Mupen64Plus-Next (MaliSX2)' ;;
            n64:parallel_n64) core_name='ParaLLEl N64' ;;
            n64:parallel_n64_gles|n64:parallel_n64_malisx2) core_name='ParaLLEl N64 (GLideN64)' ;;
            n64:ares_n64) core_name='ares N64' ;;
            dreamcast:flycast|dreamcast:flycast_xtreme|dreamcast:flycast_malisx2) core_name='Flycast' ;;
            dreamcast:flycast2021|dreamcast:flycast2021_malisx2) core_name='Flycast 2021' ;;
        esac
        ;;
esac
if [ -n "$core_name" ]; then
    common_remaps=$(get_config_string input_remapping_directory)
    common_remaps=${common_remaps:-$PLUMOS_ROOT/config/retroarch/remaps}
    common=$common_remaps/$core_name
    if [ "$(get_config_string input_remap_sort_by_controller_enable)" = true ]; then
        common=$common/retrogame_joypad
    fi
    rom_name=${rom##*/}
    rom_dir=${rom%/*}
    game_remap=${rom_name%.*}.rmp
    folder_remap=${rom_dir##*/}.rmp
    if [ ! -e "$common/$core_name.rmp" ] &&
       [ ! -e "$common/$game_remap" ] && [ ! -e "$common/$folder_remap" ]; then
        legacy_remaps=$PLUMOS_ROOT/config/retroarch/remaps/rg-arc/mupen64-malisx2
        legacy=$legacy_remaps/$core_name
        factory=$PLUMOS_ROOT/factory-defaults/retroarch/rg-arc-mupen64-malisx2.rmp
        if [ "$stickless_model" = 'Anbernic RG ARC' ] &&
           [ "$core_id" = mupen64plus_next_malisx2 ] && {
            [ -e "$legacy/$game_remap" ] || [ -e "$legacy/$folder_remap" ] ||
            { [ -e "$legacy/$core_name.rmp" ] && ! "$BB" cmp -s "$legacy/$core_name.rmp" "$factory"; }
        }; then
            arc_n64_remap=1
            printf 'input_remapping_directory = "%s"\\n' "$legacy_remaps" >>"$append_config"
            printf '%s\\n' 'input_remap_sort_by_controller_enable = "false"' >>"$append_config"
        else
            # Add left-stick bindings at the input driver, keeping the D-pad
            # available to the core and preserving explicit stick bindings.
            for binding in l_y_minus:up:13 l_y_plus:down:14 l_x_minus:left:15 l_x_plus:right:16; do
                axis=${binding%%:*}
                direction=${binding#*:}
                axis_setting=input_player1_${axis}_btn
                case "$(get_config_string "$axis_setting")" in
                    ''|nul)
                        button=$(get_config_string "input_player1_${direction%%:*}_btn")
                        case "$button" in ''|nul) button=${binding##*:} ;; esac
                        printf '%s = "%s"\\n' "$axis_setting" "$button" >>"$append_config"
                        if [ "$stickless_model" = 'GameKiddy GKDmini PRO' ]; then
                            # The vendor joypad reports ADC axes without physical sticks.
                            printf '%s = "nul"\\n' "${axis_setting%_btn}_axis" >>"$append_config"
                        fi
                        arc_n64_remap=1
                        ;;
                esac
            done
        fi
    fi
fi
"""
arc_session_test = 'if [ "$arc_six_button" -eq 1 ] ||'
if arc_n64_hook not in text:
    if text.count(arc_ra_anchor) != 1 or text.count(arc_session_test) != 1:
        raise SystemExit("Missing RetroArch session setup for RG-ARC N64")
    if arc_n64_start in text:
        start = text.index(arc_n64_start)
        end = text.index(arc_ra_anchor, start)
        future = text[:start] + arc_n64_hook + text[end:]
    else:
        future = text.replace(arc_ra_anchor, arc_n64_hook + arc_ra_anchor, 1)
        future = future.replace(arc_session_test, arc_session_test + '\n   [ "$arc_n64_remap" -eq 1 ] ||', 1)
    write(arc_retroarch, future, text)

# Isolate the core's audio driver so config_save_on_exit cannot change
# other cores' audio settings on the shared SD.
text = arc_retroarch.read_text()
legacy_parallel_audio = """if [ "$core_id" = parallel_n64 ]; then
    echo 'audio_driver = "alsathread"' >>"$append_config"
fi
"""
# MaliSX2 already runs in a disposable config. Use the ALSA worker for
# Mupen's uneven Vulkan submissions without changing the user's global cfg.
parallel_audio = legacy_parallel_audio.replace(
    ' = parallel_n64 ]; then',
    ' = parallel_n64 ] || [ "$core_id" = mupen64plus_next_malisx2 ]; then',
)
parallel_session = arc_session_test + '\n   [ "$core_id" = parallel_n64 ] ||'
# Cached SYSTEMs may already contain the previous board-specific hook.
future = text
if "sx_parallel_audio=0" in future:
    start = future.index("sx_parallel_audio=0")
    end = future.index(arc_session_test, start)
    future = future[:start] + future[end:]
    future = future.replace('\n   [ "$sx_parallel_audio" -eq 1 ] ||', '', 1)
future = future.replace(legacy_parallel_audio + parallel_session, parallel_audio + parallel_session, 1)
if parallel_audio + parallel_session not in future:
    if future.count(arc_session_test) != 1 or parallel_session in future:
        raise SystemExit("Unexpected ParaLLEl N64 RetroArch session setup")
    future = future.replace(arc_session_test, parallel_audio + parallel_session, 1)
if "sx_parallel_audio" in future or future.count(parallel_audio + parallel_session) != 1:
    raise SystemExit("Invalid ParaLLEl N64 audio hook")
mame_anchor = 'if [ "$core_id" = flycast2021 ]; then\n'
mame_log = r'''# MAME 2003-Plus logs individual CPU cycles at DEBUG. Keep normal diagnostics
# without writing the per-session minimum back into the shared RetroArch cfg.
if [ "$core_id" = mame2003_plus ] && [ "$(get_config_string libretro_log_level)" = 0 ]; then
    if [ -z "$session_config" ]; then
        session_config=$($BB mktemp "${config%/*}/.mame2003_plus-session.cfg.XXXXXX")
        $BB cp "$config" "$session_config"
        config=$session_config
    fi
    echo 'libretro_log_level = "1"' >>"$append_config"
fi
'''
if future.count(mame_anchor) != 1:
    raise SystemExit("Unexpected RetroArch session setup for MAME 2003-Plus")
if mame_log not in future:
    future = future.replace(mame_anchor, mame_log + mame_anchor, 1)
write(arc_retroarch, future, text)

# A cached SYSTEM may predate the recorder's signal-safe cleanup.
if 'share/diagnostics/mrboom-startup.py' in future:
    recorder = root / "share/diagnostics/mrboom-startup.py"
    recorder.parent.mkdir(parents=True, exist_ok=True)
    source = prototype / "emulators/diagnostics/mrboom-startup.py"
    write(recorder, source.read_text(), recorder.read_text() if recorder.exists() else "")

if vulkan_retroarch:
    browser = prototype / "emulators/retroarch-shader-browser.sh"
    for name in ("plumos-retroarch-launch", "plumos-retroarch-menu-launch"):
        launcher = root / "bin" / name
        original = launcher.read_text()
        start = "# BEGIN RK3566 shader browser\n"
        end = "# END RK3566 shader browser\n"
        text = original
        if start in text:
            text = text[:text.index(start)] + text[text.index(end) + len(end):]
        # The legacy text selector only pointed at the user directory.
        text = "".join(line for line in text.splitlines(keepends=True)
                       if not ("video_shader_dir =" in line and '"$shader_user"' in line))
        # Respect the shared shader toggle, including user-saved automatic presets.
        text = text.replace("""'video_shader_enable = "false"' 'config_save_on_exit = "false"'""",
                            """'config_save_on_exit = "false"'""")
        anchor = 'set +e\nset -- '
        if text.count(anchor) != 1:
            raise SystemExit(f"Missing RetroArch invocation in {name}")
        write(launcher, text.replace(anchor, start + browser.read_text() + end + anchor), original)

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
        if mame2010:
            new_files += (mame2010_core, mame2010_info, mame2010_license)
        if swanstation:
            new_files += (swanstation_core, swanstation_info, swanstation_license)
        for core_id, core in n64_alternatives.items():
            new_files += (f"cores/{core_id}_libretro.so", f"info/{core_id}_libretro.info", core["license"])
        if n64_malisx2:
            new_files += (n64_malisx2_core, n64_malisx2_info, n64_malisx2_license)
        if flycast_vulkan:
            new_files += (flycast_core, "info/flycast_malisx2_libretro.info")
        if flycast2021:
            new_files += (flycast2021_core, flycast2021_info, flycast2021_license)
        if flycast2021_malisx2:
            new_files += (flycast2021_malisx2_core, flycast2021_malisx2_info)
    elif path.parent.name == "retroarch":
        new_files = tuple(item.relative_to(root).as_posix()
                          for item in (arc_md_defaults, arc_n64_defaults, arc_retroarch))
        if vulkan_retroarch:
            new_files += (vulkan_frontend, *shader_files)
    elif path.parent.name == "standalone":
        new_files = (arc_yaba_keymap.relative_to(root).as_posix(), arc_yaba_setup.relative_to(root).as_posix())
        if (root / malisx2_legacy_kms).is_file():
            new_files += (malisx2_legacy_kms,)
        new_files += (dmc_floor, performance_runner)
    recorded = {line.split("  ", 1)[1] for line in entries}
    for relative in new_files:
        if relative not in recorded:
            digest = hashlib.sha256((root / relative).read_bytes()).hexdigest()
            entries.append(f"{digest}  {relative}")
    write(path, "\n".join(entries) + "\n", text)

subprocess.run([sys.executable, str(prototype / "emulators/configure-armsx2.py"), str(root)], check=True)
subprocess.run([sys.executable, str(prototype / "emulators/configure-ppsspp-2.0.py"), str(root)], check=True)
subprocess.run([sys.executable, str(prototype / "emulators/configure-yabasanshiro-pirry.py"), str(root)], check=True)
subprocess.run([sys.executable, str(prototype / "emulators/configure-yabanjin.py"), str(root)], check=True)
subprocess.run([sys.executable, str(prototype / "emulators/configure-mupen64plus-gliden64.py"), str(root)], check=True)
