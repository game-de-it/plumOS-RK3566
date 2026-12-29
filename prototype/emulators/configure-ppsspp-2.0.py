#!/usr/bin/env python3
"""Install PPSSPP 2.0 as the default frontend route alongside 1.20.4."""

import hashlib
import json
from pathlib import Path
import shutil
import sys


root = Path(sys.argv[1])
runtime = Path("emulator/standalone/ppsspp-2.0")
binary = (runtime / "bin/PPSSPPSDL").as_posix()
license_path = (runtime / "licenses/PPSSPP.txt").as_posix()
default = "standalone:ppsspp20"
gles = "standalone:ppsspp20-gles"
if not (root / binary).is_file():
    raise SystemExit("Build and stage the PPSSPP 2.0 runtime before configuring the frontend")


def update_json(relative, amend):
    path = root / relative
    data = json.loads(path.read_text())
    amend(data)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def configure_systems(data):
    psp = next(system for system in data["systems"] if system["id"] == "psp")
    psp["default_launch_profile"] = default
    psp["launch_profiles"] = [default, gles, "standalone:ppsspp", "standalone:ppsspp-gles"]


def configure_apps(data):
    apps = [app for app in data["apps"] if app["id"] != "ppsspp-legacy"]
    index = next(i for i, app in enumerate(apps) if app["id"] == "ppsspp")
    app = apps[index]
    launcher = "shell:$PLUMOS_ROOT/bin/plumos-standalone-launch"
    apps[index:index + 1] = [
        {**app, "display_name": "PPSSPP 2.0", "launch_profile": f"{launcher} ppsspp20 --menu"},
        {**app, "id": "ppsspp-legacy", "display_name": "PPSSPP 1.20.4",
         "launch_profile": f"{launcher} ppsspp --menu"},
    ]
    data["apps"] = apps


def configure_coverage(data):
    psp = next(system for system in data["systems"] if system["system_id"] == "psp")
    psp["default_launch_profile"] = default
    by_profile = {route["profile"]: route for route in psp["routes"]}
    legacy = [by_profile[profile] for profile in ("standalone:ppsspp", "standalone:ppsspp-gles")]
    upgraded = []
    for source, profile in zip(legacy, (default, gles)):
        upgraded.append({
            **source,
            "profile": profile,
            "runtime_id": profile.split(":", 1)[1],
            "binary": binary,
            "license": {**source["license"], "path": license_path},
        })
    psp["routes"] = upgraded + legacy


def configure_manifest(data):
    emulators = [emulator for emulator in data["emulators"] if emulator["id"] != "ppsspp20"]
    original = next(emulator for emulator in emulators if emulator["id"] == "ppsspp")
    emulators.append({
        **original,
        "id": "ppsspp20",
        "version": "2.0.2",
        "binary": binary,
        "source_commit": (root / runtime / "SOURCE_COMMIT").read_text().strip(),
    })
    data["emulators"] = emulators


update_json("config/frontend/systems.json", configure_systems)
update_json("config/frontend/apps.json", configure_apps)
update_json("config/frontend/runtime-coverage.json", configure_coverage)
update_json("components/standalone/manifest.json", configure_manifest)

relative_launcher = "bin/plumos-standalone-launch"
launcher = root / relative_launcher
text = launcher.read_text()
if 'ppsspp_version=1.20.4\n' not in text:
    old_dispatch = '''ppsspp_backend=vulkan
if [ "$emulator_id" = ppsspp-gles ]; then
    emulator_id=ppsspp
    ppsspp_backend=gles2
fi'''
    dispatch = '''ppsspp_backend=vulkan
ppsspp_version=1.20.4
case "$emulator_id" in
    ppsspp20|ppsspp20-gles) ppsspp_version=2.0 ;;
esac
case "$emulator_id" in
    ppsspp-gles|ppsspp20-gles) ppsspp_backend=gles2 ;;
esac
case "$emulator_id" in
    ppsspp-gles|ppsspp20|ppsspp20-gles) emulator_id=ppsspp ;;
esac'''
    init = '''    ppsspp_pid=""

    if [ "$ppsspp_backend" = vulkan ]; then'''
    profile = '''    ppsspp_pid=""
    if [ "$ppsspp_version" = 2.0 ]; then
        runtime="$PLUMOS_ROOT/emulator/standalone/ppsspp-2.0"
        ppsspp="$runtime/bin/PPSSPPSDL"
        state_root="$PLUMOS_ROOT/state/standalone/ppsspp-2.0"
        config_root="$state_root/config"
        active_system="$config_root/ppsspp/PSP/SYSTEM"
        cache_root="$state_root/cache"
        saves="$PLUMOS_ROOT/config/standalone/ppsspp/ppsspp/PSP/SAVEDATA"
        "$BB" mkdir -p "${active_system%/*}" "$saves"
        if [ ! -e "${active_system%/*}/SAVEDATA" ] && [ ! -L "${active_system%/*}/SAVEDATA" ]; then
            "$BB" ln -s "$saves" "${active_system%/*}/SAVEDATA"
        fi
    fi

    if [ "$ppsspp_backend" = vulkan ]; then'''
    launch = '''        cd "$runtime"
        export HOME="$state_root"
        export XDG_CONFIG_HOME="$config_root"
        export XDG_DATA_HOME="$state_root/data"
        export XDG_CACHE_HOME="$cache_root"
        export PLUMOS_PPSSPP_BACKEND="$ppsspp_backend"'''
    new_launch = '''        if [ "$ppsspp_version" = 2.0 ]; then
            export PLUMOS_ROOT
            export PLUMOS_PPSSPP20_PROFILE="$state_root"
            if [ "$ppsspp_menu" -eq 0 ]; then
                set -- --pause-menu-exit "$content"
            else
                set --
            fi
            if [ "$ppsspp_backend" = gles2 ]; then
                set -- --gles "$@"
            fi
            exec "$runtime/launch" "$@"
        fi
''' + launch
    old_log = '''    printf 'ppsspp_start=renderer-%s content-%s\\n' \\
        "$renderer" "${content##*/}" >>"$log"'''
    new_log = '''    printf 'ppsspp_start=version-%s renderer-%s content-%s\\n' \\
        "$ppsspp_version" "$renderer" "${content##*/}" >>"$log"'''
    assets_check = '    [ -x "$ppsspp" ] && [ -d "$runtime/assets" ] &&'
    assets_by_binary = '''    assets="$runtime/assets"
    if [ "$ppsspp_version" = 2.0 ]; then
        assets="$runtime/bin/assets"
    fi
    [ -x "$ppsspp" ] && [ -d "$assets" ] &&'''
    for before, after in ((old_dispatch, dispatch), (init, profile), (launch, new_launch),
                          (old_log, new_log), (assets_check, assets_by_binary)):
        if text.count(before) != 1:
            raise SystemExit("Unexpected PPSSPP standalone launcher layout")
        text = text.replace(before, after, 1)
    launcher.write_text(text)

# Both profiles use the same factory scale. Track ownership so carrying the
# card to another handheld never resets a manually chosen scale of zero.
ui_anchor = '    if [ "$ppsspp_menu" -eq 1 ]; then'
ui_scale = r'''    # E5 Plus has a 720p panel. Double the factory menu size only.
    ui_ini="$active_system/ppsspp.ini"
    ui_marker="$active_system/.plumos-e5plus-ui"
    ui_scale=$("$BB" sed -n 's/^UIScaleFactor = //p' "$ui_ini")
    if [ "$("$BB" tr -d '\000' </proc/device-tree/model 2>/dev/null || :)" = "GameMT E5 Plus" ]; then
        if [ "$ui_scale" = -8 ] && [ ! -f "$ui_marker" ]; then
            : > "$ui_marker"
            "$BB" sed -i 's/^UIScaleFactor = -8$/UIScaleFactor = 0/' "$ui_ini"
        fi
    elif [ -f "$ui_marker" ]; then
        if [ "$ui_scale" = 0 ]; then
            "$BB" sed -i 's/^UIScaleFactor = 0$/UIScaleFactor = -8/' "$ui_ini"
        fi
        "$BB" rm -f "$ui_marker"
    fi
'''
if ui_scale not in text:
    if text.count(ui_anchor) != 1:
        raise SystemExit("Unexpected PPSSPP menu dispatch")
    text = text.replace(ui_anchor, ui_scale + ui_anchor)
    launcher.write_text(text)

# Use the current launcher even when the emulator binaries came from a cached build.
runtime_launcher = root / runtime / "launch"
shutil.copyfile(Path(__file__).with_name("plumos-ppsspp-2.0-launch"), runtime_launcher)
runtime_launcher.chmod(0o755)

checksums = root / "components/standalone/checksums.sha256"
entries = {relative: digest for digest, relative in
           (line.split("  ", 1) for line in checksums.read_text().splitlines())
           if not relative.startswith(runtime.as_posix() + "/")}
for relative in (Path(relative_launcher), Path("components/standalone/manifest.json"),
                 *sorted(path.relative_to(root) for path in (root / runtime).rglob("*") if path.is_file())):
    entries[relative.as_posix()] = hashlib.sha256((root / relative).read_bytes()).hexdigest()
checksums.write_text("".join(f"{digest}  {relative}\n" for relative, digest in entries.items()))
