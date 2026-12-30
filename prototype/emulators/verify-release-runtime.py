#!/usr/bin/env python3
"""Verify the packaged runtime behind every FE emulator profile."""

import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys


root = Path(sys.argv[1])
subprocess.run([
    sys.executable, str(Path(__file__).with_name("configure-standalone-menu-chords.py")),
    "--check", str(root),
], check=True)
frontend = root / "config/frontend"
catalog = json.loads((frontend / "systems.json").read_text())
coverage = json.loads((frontend / "runtime-coverage.json").read_text())
routes = {
    (system["system_id"], route["profile"]): route
    for system in coverage["systems"]
    for route in system["routes"]
}
expected = {
    (system["id"], profile)
    for system in catalog["systems"]
    for profile in system["launch_profiles"]
}
if routes.keys() != expected:
    raise SystemExit("FE catalog and generated runtime coverage disagree")


def require(relative, executable=False):
    path = root / relative
    if not path.is_file() or (executable and not os.access(path, os.X_OK)):
        raise SystemExit(f"Missing release runtime file: {relative}")
    return path


for system in catalog["systems"]:
    if system.get("default_cpu_policy") != "ondemand":
        raise SystemExit(f"Release CPU policy must default to Ondemand: {system['id']}")
    if not system.get("enabled", True):
        raise SystemExit(f"Release system is hidden from the FE: {system['id']}")
    if system.get("builtin_entry"):
        require(Path("share/frontend-builtins") / system["builtin_entry"])

for route in routes.values():
    require(route["binary"], executable=route["runtime"] not in {"retroarch", "picoarch"})
    if route["license"]["status"] in {"packaged", "project-approved-inclusion"}:
        require(route["license"]["path"])
    require(coverage["ownership_policies"][route["runtime"]]["loader"], executable=True)

psp = next(system for system in catalog["systems"] if system["id"] == "psp")
psp_coverage = next(system for system in coverage["systems"] if system["system_id"] == "psp")
ppsspp20 = Path("emulator/standalone/ppsspp-2.0")
ppsspp_legacy = Path("emulator/standalone/ppsspp")
psp_routes = {
    "standalone:ppsspp20": (ppsspp20, "malisx2-vulkan-kmsdrm"),
    "standalone:ppsspp20-gles": (ppsspp20, "mali-g52-kmsdrm-gles2"),
    "standalone:ppsspp": (ppsspp_legacy, "malisx2-vulkan-kmsdrm"),
    "standalone:ppsspp-gles": (ppsspp_legacy, "mali-g52-kmsdrm-gles2"),
}
if (psp["default_launch_profile"] != "standalone:ppsspp20" or
        psp_coverage["default_launch_profile"] != psp["default_launch_profile"] or
        psp["launch_profiles"] != list(psp_routes)):
    raise SystemExit("PSP requires PPSSPP 2.0 MaliSX2 as its default and both legacy routes")
for profile, (runtime, renderer) in psp_routes.items():
    route = routes[("psp", profile)]
    if route["renderer"] != renderer or route["binary"] != (runtime / "bin/PPSSPPSDL").as_posix():
        raise SystemExit(f"Unexpected PPSSPP renderer or binary for {profile}")
for runtime in (ppsspp20, ppsspp_legacy):
    if b"PLUMOS_PPSSPP_BACKEND\0" not in require(runtime / "bin/PPSSPPSDL", executable=True).read_bytes():
        raise SystemExit(f"PPSSPP FE backend selection is missing from {runtime}")
require(ppsspp20 / "launch", executable=True)
require(ppsspp20 / "SHA256SUMS")
require(ppsspp20 / "bin/assets/ppge_atlas.zim")
require(ppsspp20 / "bin/assets/ui_images/icon.png")
if (ppsspp20 / "bin/assets").is_symlink():
    raise SystemExit("PPSSPP 2.0 assets must be bundled directly for signed runtime updates")
if require(ppsspp20 / "SOURCE_COMMIT").read_text().strip() != "facf1f401c5fe1cf56c66463352c80ec1f2f7419":
    raise SystemExit("Unexpected PPSSPP 2.0.2 source revision")
for dependency in ("libmali.so.1", "libEGL.so.1", "libGLESv2.so.2", "libgbm.so.1"):
    require(Path("emulator/lib") / dependency)
ppsspp_driver = Path("emulator/standalone/ppsspp/vulkan")
for dependency in (
    "libvulkan.so.1", "libvulkan_malisx2.so", "malisx2_icd.json", "MANIFEST.json",
    "licenses/MaliSX2-LICENSE", "licenses/Mesa-license.rst", "licenses/libvulkan1-copyright",
):
    require(ppsspp_driver / dependency)
require("frontend/lib/libplumos-malisx2-legacy-kms.so")

core_manifest = json.loads(require("components/libretro-cores/manifest.json").read_text())
installed = {c["id"]: c for c in core_manifest["cores"]}
for row in Path(__file__).with_name("core-updates.tsv").read_text().splitlines():
    if not row or row.startswith("#"):
        continue
    name, revision, _ = row.split("\t")
    record = installed.get(name)
    if not record or record["source_commit"] != revision:
        raise SystemExit(f"Unexpected {name} source revision")
    for alias in record["binary_aliases"]:
        if require("cores/" + alias).read_bytes() != require("cores/" + record["binary"]).read_bytes():
            raise SystemExit(f"Stale core alias: {alias}")

# These upgrades failed ROM/state compatibility or still need platform
# patches. Check the staged result, including SYSTEM repacks where a newer
# base could otherwise silently replace a core absent from core-updates.tsv.
retained = {
    "gpsp": "8da094d7e04a08e5e2b9f916174d962071f91bf0",
    "chimerasnes": "0542329f32ab524ce8606c2c859bcd49905a3c98",
    "tgbdual": "a6f3018e6a23030afc1873845ee54d4b2d8ec9d3",
    "gearsystem": "5d6fedacb3ef2a9481fa52aac67fefb47aaf72c0",
    "quicknes": "058d66516ed3f1260b69e5b71cd454eb7e9234a3",
    "mame2003_plus": "4bf97d5a4954c2fcb4b9dc19c864357f94e2fbf1",
    "fbneo": "bce2754588b17ce7a69acc5faf4ce15bc1a4b80e",
}
for name, revision in retained.items():
    if installed.get(name, {}).get("source_commit") != revision:
        raise SystemExit(f"Unapproved change to retained core: {name}")
if installed["quicknes"].get("patch_sha256") in (None, "", "none"):
    raise SystemExit("QuickNES requires the RK3566 compatibility patch")

for system_id in ("arcade", "mame2003plus"):
    system = next(item for item in catalog["systems"] if item["id"] == system_id)
    covered = next(item for item in coverage["systems"] if item["system_id"] == system_id)
    default = "retroarch:mame2003_plus"
    if (system["default_launch_profile"] != default or
            covered["default_launch_profile"] != default or
            routes.get((system_id, default), {}).get("binary") != "cores/mame2003_plus_libretro.so"):
        raise SystemExit(f"MAME 2003-Plus must remain the default for {system_id}")
    mame2010 = routes.get((system_id, "retroarch:mame2010"))
    if not mame2010 or mame2010["binary"] != "cores/mame2010_libretro.so":
        raise SystemExit(f"MAME 2010 is missing from {system_id}")
require("info/mame2010_libretro.info")
require("licenses/MAME2010-LICENSE")

psx = next(system for system in catalog["systems"] if system["id"] == "psx")
psx_coverage = next(system for system in coverage["systems"] if system["system_id"] == "psx")
psx_default = "retroarch:pcsx_rearmed"
swanstation = routes.get(("psx", "retroarch:swanstation_malisx2"))
if (psx["default_launch_profile"] != psx_default or
        psx_coverage["default_launch_profile"] != psx_default or
        ("psx", psx_default) not in routes or not swanstation):
    raise SystemExit("PlayStation requires PCSX-ReARMed as its default and SwanStation MaliSX2 as an option")
if swanstation["renderer"] != "malisx2-vulkan-kmsdrm":
    raise SystemExit("SwanStation MaliSX2 requires the Vulkan renderer")
require("bin/retroarch-vulkan", executable=True)
require("info/swanstation_malisx2_libretro.info")
require("licenses/SwanStation-MaliSX2-LICENSE")

n64 = next(system for system in catalog["systems"] if system["id"] == "n64")
n64_coverage = next(system for system in coverage["systems"] if system["system_id"] == "n64")
n64_default = "retroarch:parallel_n64"
gliden64 = routes.get(("n64", "standalone:mupen64plus-gliden64"))
if (n64["default_launch_profile"] != n64_default or
        n64_coverage["default_launch_profile"] != n64_default or
        ("n64", n64_default) not in routes or not gliden64):
    raise SystemExit("N64 requires ParaLLEl N64 as its default and Mupen64Plus GLideN64 as a standalone option")
if set(gliden64["content_extensions"]) != {"z64", "n64", "v64"}:
    raise SystemExit("Mupen64Plus GLideN64 requires an uncompressed N64 ROM")
gliden64_dir = Path("emulator/standalone/mupen64plus-gliden64")
for file in (
    "plumos-mupen64plus-gliden64-launch", "mupen64plus", "libmupen64plus.so.2.0.0",
    "mupen64plus-video-GLideN64.so", "mupen64plus-audio-sdl.so",
    "mupen64plus-input-sdl.so", "mupen64plus-rsp-hle.so", "InputAutoCfg.ini",
    "GLideN64.custom.ini", "mupen64plus.ini", "font.ttf", "licenses/SOURCE.txt",
):
    require(gliden64_dir / file, executable=file in {"mupen64plus", "plumos-mupen64plus-gliden64-launch"})

n64_malisx2 = routes.get(("n64", "retroarch:mupen64plus_next_malisx2"))
if n64_malisx2:
    if n64_malisx2["renderer"] != "malisx2-vulkan-kmsdrm":
        raise SystemExit("N64 MaliSX2 requires the Vulkan renderer")
    require("bin/retroarch-vulkan", executable=True)
    require("info/mupen64plus_next_malisx2_libretro.info")
    require("licenses/Mupen64Plus-Next-MaliSX2-LICENSE")

parallel_gles = routes.get(("n64", "retroarch:parallel_n64_gles"))
parallel_vulkan = routes.get(("n64", "retroarch:parallel_n64_malisx2"))
if parallel_gles or parallel_vulkan:
    if not parallel_gles or not parallel_vulkan:
        raise SystemExit("ParaLLEl N64 requires both GLideN64 launch profiles")
    if parallel_gles["renderer"] != "hardware-gles" or parallel_vulkan["renderer"] != "malisx2-vulkan-kmsdrm":
        raise SystemExit("Unexpected ParaLLEl N64 renderer")
    if require(parallel_gles["binary"]).read_bytes() != require(parallel_vulkan["binary"]).read_bytes():
        raise SystemExit("Both ParaLLEl N64 routes must use the same core build")
    require("info/parallel_n64_gles_libretro.info")
    require("info/parallel_n64_malisx2_libretro.info")
    require("bin/retroarch-vulkan", executable=True)

ares_n64 = routes.get(("n64", "retroarch:ares_n64"))
if ares_n64:
    if ares_n64["renderer"] != "malisx2-vulkan-kmsdrm":
        raise SystemExit("ares N64 requires the Vulkan renderer")
    require("info/ares_n64_libretro.info")
    require("bin/retroarch-vulkan", executable=True)

armsx2 = routes.get(("ps2", "standalone:armsx2"))
if armsx2:
    if armsx2["renderer"] != "malisx2-vulkan-direct":
        raise SystemExit("PS2 launch profile requires the direct-display MaliSX2 renderer")
    require("bin/plumos-armsx2-launch", executable=True)
    require("factory-defaults/standalone/armsx2/PCSX2.ini")
    require("themes/default/logos/systems/ps2.png")
    require("emulator/lib/libgbm.so.1")
    require("emulator/standalone/armsx2/resources/GameIndex.yaml")
    require("emulator/standalone/armsx2/resources/fonts/Roboto-Regular.ttf")
    require("emulator/standalone/armsx2/licenses/SOURCE.txt")

dreamcast = next(system for system in catalog["systems"] if system["id"] == "dreamcast")
dreamcast_coverage = next(system for system in coverage["systems"] if system["system_id"] == "dreamcast")
dreamcast_default = "retroarch:flycast2021_malisx2"
flycast2021_malisx2 = routes.get(("dreamcast", dreamcast_default))
if (dreamcast["default_launch_profile"] != dreamcast_default or
        dreamcast_coverage["default_launch_profile"] != dreamcast_default or
        not flycast2021_malisx2 or
        flycast2021_malisx2["renderer"] != "malisx2-vulkan-kmsdrm" or
        flycast2021_malisx2["binary"] != "cores/flycast2021_malisx2_libretro.so"):
    raise SystemExit("Dreamcast requires Flycast 2021 MaliSX2 with Vulkan as its default")
require("bin/retroarch-vulkan", executable=True)

flycast2021 = routes.get(("dreamcast", "retroarch:flycast2021"))
saturn = next(system for system in catalog["systems"] if system["id"] == "saturn")
saturn_coverage = next(system for system in coverage["systems"] if system["system_id"] == "saturn")
saturn_default = "standalone:yabasanshiro-pirry"
if (saturn["default_launch_profile"] != saturn_default or
        saturn_coverage["default_launch_profile"] != saturn_default or
        ("saturn", saturn_default) not in routes):
    raise SystemExit("Saturn requires YabaSanshiro-Pirry as its default launcher")
require("bin/plumos-yabasanshiro-pirry-launch", executable=True)
pirry_source = require("emulator/standalone/yabasanshiro-pirry/SOURCE_COMMIT")
if pirry_source.read_text().strip() != "381d4ad9e7118c928231513413318fe18fae138b":
    raise SystemExit("Expected Pirry 1.6.4 with frame register snapshot fix")
yabanjin = routes.get(("saturn", "retroarch:yabanjin"))
if not yabanjin or yabanjin["binary"] != "cores/yabanjin_libretro.so":
    raise SystemExit("Saturn requires the optional Yabanjin core")
if 'display_version = "0.8.0"' not in require("info/yabanjin_libretro.info").read_text().splitlines():
    raise SystemExit("Expected Yabanjin 0.8.0")
require("licenses/yabanjin-NOTICES.txt")
require("apps/pyxel/lib/libSDL2-2.0.so.0")
require("factory-defaults/standalone/yabasanshiro/keymapv2.json")
require("share/runtime/dmc-floor.sh")
require("share/runtime/rgb20pro-undervolt.py")
require("bin/plumos-performance-run", executable=True)
if b"bin/plumos-performance-run\0" not in require("bin/plumos-text-ui", executable=True).read_bytes():
    raise SystemExit("The frontend must run emulator sessions with the shared performance policy")
if (not flycast2021 or flycast2021["renderer"] != "hardware-gles" or
        flycast2021["binary"] != "cores/flycast2021_libretro.so"):
    raise SystemExit("Flycast 2021 requires the KMS GLES renderer")
require("info/flycast2021_libretro.info")
require("info/flycast2021_malisx2_libretro.info")
require("licenses/Flycast2021-LICENSE")
if require(flycast2021_malisx2["binary"]).read_bytes() != require(flycast2021["binary"]).read_bytes():
    raise SystemExit("Both Flycast 2021 routes must use the same core build")

apps = json.loads((frontend / "apps.json").read_text())["apps"]
for app_id, label, launcher_id in (
    ("ppsspp", "PPSSPP 2.0", "ppsspp20"),
    ("ppsspp-legacy", "PPSSPP 1.20.4", "ppsspp"),
):
    entries = [app for app in apps if app["id"] == app_id]
    profile = f"shell:$PLUMOS_ROOT/bin/plumos-standalone-launch {launcher_id} --menu"
    if (len(entries) != 1 or entries[0]["menu"] != "apps" or
            not entries[0].get("visible", True) or entries[0]["display_name"] != label or
            entries[0]["launch_profile"] != profile):
        raise SystemExit(f"Apps must offer its own MaliSX2 launch entry for {label}")
muse = [a for a in apps if a['id']=='muse']
if (len(muse)!=1 or muse[0].get('launch_profile')!='shell:$PLUMOS_ROOT/apps/muse/app/launch'
        or muse[0].get('menu')!='apps' or not muse[0].get('visible')):
    raise SystemExit("Missing or duplicate Muse entry in Apps")
require("apps/muse/app/native", executable=True)
require("apps/muse/app/internal.so")
require("apps/muse/lib/musegadget/__init__.py")
require("components/muse/manifest.json")
require("licenses/exfatprogs.copyright")
internal_tools = {
    "internal:scraping": ("bin/plumos-thumbnail-scraper", "bin/curl", "scraper/lib/plumos-curl"),
    "internal:sd2-repair": ("bin/plumos-sd2-repair", "bin/plumos-fsck-fat", "storage-tools/fsck.fat",
                             "bin/fsck.exfat", "bin/plumos-manage-sd2", "bin/plumos-mount-sd2"),
}
for app in apps:
    if app["menu"] != "apps" or not app.get("visible", True):
        continue
    profile = app["launch_profile"]
    if profile in internal_tools:
        for tool in internal_tools[profile]:
            require(tool, executable=True)
    elif profile.startswith("shell:$PLUMOS_ROOT/"):
        require(shlex.split(profile.removeprefix("shell:$PLUMOS_ROOT/"))[0], executable=True)
    else:
        raise SystemExit(f"Unsupported release Apps entry: {app['id']}")

for kind, count in (("glsl", 623), ("slang", 2663)):
    library = f"share/retroarch/shaders/shaders_{kind}"
    require(f"{library}/crt/crt-pi.{kind}p")
    require(f"{library}/stock.{kind}")
    if len(list((root / library).rglob(f"*.{kind}p"))) != count:
        raise SystemExit(f"Incomplete RetroArch shader library: {library}")
for launcher in ("plumos-retroarch-launch", "plumos-retroarch-menu-launch"):
    path = require("bin/" + launcher, executable=True)
    subprocess.run(["sh", "-n", str(path)], check=True)
    if path.read_text().count("# BEGIN RK3566 shader browser") != 1:
        raise SystemExit(f"Missing or duplicate shader browser in {launcher}")

for executable in (
    "bin/retroarch",
    "bin/plumos-retroarch-menu-launch",
    "picoarch/bin/picoarch",
    "bin/plumos-python",
    "bin/plumos-pyxel-setup",
    "apps/python/lib/ld-linux-aarch64.so.1",
    "bin/plumos-portmaster-launch",
    "bin/plumos-portmaster-frontend-control",
    "bin/plumos-portmaster-port-stop",
    "bin/plumos-portmaster-runtime",
    "apps/portmaster/adapter/bin/aarch64/bash",
    "apps/nextcommander/bin/NextCommander",
    "apps/music-player/bin/plumos-music-player.bin",
    "bin/plumos-ggfe",
    "share/libretro-system/freej2me-plus/freej2me_plus_runtime/linux-arm64/bin/java",
):
    require(executable, executable=True)
for dependency in (
    "config/frontend/scraper-sources.tsv",
    "lib/alsa-lib/libasound_module_pcm_plumos_hotplug.so",
    "lib/alsa-lib-armhf/libasound_module_pcm_plumos_hotplug.so",
    "apps/pyxel/lib/libSDL2-2.0.so.0",
    "emulator/standalone/pcsx_rearmed/lib/libSDL2-2.0.so.0",
    "apps/pyxel/lib/plumos-pyxel-fit.so",
    "lib/rgb10max3/libSDL2-2.0.so.0",
    "lib/rgb10max3/librga.so.2",
    "licenses/linux-rga-Apache-2.0.txt",
    "apps/portmaster/upstream/PortMaster/pylibs.zip",
    "share/libretro-system/freej2me-plus/freej2me_plus_runtime/linux-arm64/bin/freej2me_plus-lr.jar",
):
    require(dependency)

music = json.loads(require("components/music-player/manifest.json").read_text())
if music.get("themes") != 8 or music.get("display") != "DRM/KMS":
    raise SystemExit("Stale music player in SYSTEM")
require("bin/plumos-music-player-launch", executable=True)
for lib in ("libavformat.so.59", "libavcodec.so.59", "libswresample.so.4",
            "libgme.so.0", "libopenmpt.so.0", "libdrm.so.2"):
    require(f"apps/music-player/lib/{lib}")

for component in ("retroarch", "libretro-cores", "picoarch", "standalone", "pyxel",
                  "portmaster", "freej2me-plus", "nextcommander", "music-player", "muse"):
    checksums = require(f"components/{component}/checksums.sha256").read_text().splitlines()
    if not checksums:
        raise SystemExit(f"Empty release checksums for {component}")
    for line in checksums:
        expected_hash, relative = line.split("  ", 1)
        digest = hashlib.sha256()
        with require(relative).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != expected_hash:
            raise SystemExit(f"Release runtime checksum mismatch: {relative}")

print(f"Verified {len(routes)} FE profiles, visible Apps entries and ten packaged components")
