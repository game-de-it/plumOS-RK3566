"""Configure menu chords on handhelds without an FN button."""

import argparse
import hashlib
from pathlib import Path
import re
import textwrap


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("root", type=Path)
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
root = args.root

# The evdev helper and DraStic's native SDL chord share the same boards.
models = []
for line in Path(__file__).with_name("standalone-menu-models.inc").read_text().splitlines():
    match = re.fullmatch(r'MENU_CHORD_MODEL\("([A-Za-z0-9 ]+)"\)', line)
    if not match:
        raise SystemExit(f"Invalid standalone menu model: {line}")
    models.append(f'"{match[1]}"')
if not models or len(set(models)) != len(models):
    raise SystemExit("Standalone menu model list is empty or has duplicates")
model_patterns = "|".join(models)

drastic_sdl = root / "emulator/standalone/drastic/lib/libSDL2-2.0.so.0"
if b"PLUMOS_DRASTIC_RGB30_CHORD\0" not in drastic_sdl.read_bytes():
    raise SystemExit("The packaged DraStic SDL lacks native menu chord support")
runner_sdl = root / "emulator/standalone/drastic/runner-lib/libSDL2-2.0.so.0"
if b"SDL_KMSDRM_DEVICE_INDEX\0" not in runner_sdl.read_bytes():
    raise SystemExit("The packaged DraStic runner SDL lacks KMS card selection")

bindings = {
    "plumos-picoarch-launch": (
        "set +e\nHOME=",
        '"$LOG"',
    ),
    "plumos-standalone-launch": (
        'if [ "$emulator_id" = ppsspp ]; then',
        '"$route_log"',
    ),
}

changed = {}
for launcher, (anchor, log) in bindings.items():
    relative = f"bin/{launcher}"
    path = root / relative
    original = path.read_text()
    source = original
    addition = f'/usr/lib/plumos-353m/standalone-menu-chord "$$" >>{log} 2>&1 &\n'
    if launcher == "plumos-standalone-launch":
        addition = (
            'if [ "$emulator_id" = drastic ]; then\n'
            '    case "$("$BB" tr -d \'\\000\' 2>/dev/null </proc/device-tree/model || :)" in\n'
            f'        {model_patterns}) export PLUMOS_DRASTIC_RGB30_CHORD=1 ;;\n'
            '    esac\n'
            'else\n'
            f'    {addition}'
            'fi\n'
        )
        # A SYSTEM repack may already contain the old or current menu block.
        case_prefix, case_suffix = addition.split(model_patterns, 1)
        existing_menu = re.escape(case_prefix) + r'"[A-Za-z0-9 ]+"(?:\|"[A-Za-z0-9 ]+")*' + re.escape(case_suffix)
        source, blocks = re.subn(existing_menu, lambda _: addition, source)
        if blocks > 1 or source.count("export PLUMOS_DRASTIC_RGB30_CHORD=1") != blocks:
            raise SystemExit(f"Unexpected DraStic menu binding in {path}")
        # The broker retains open KMS descriptors for sleep. On the RN
        # kernel, SDL must skip probing so a temporary FD cannot keep master.
        drm_anchor = 'drm_share_preload="${PLUMOS_DRM_SHARE_LIBRARY:-}"\n'
        kms_card = (
            'if [ "$("$BB" tr -d \'\\000\' 2>/dev/null </proc/device-tree/model || :)" = "Powkiddy RGB20 Pro" ]; then\n'
            '    export SDL_KMSDRM_DEVICE_INDEX=0\n'
            'fi\n'
        )
        if source.count(drm_anchor) != 1:
            raise SystemExit(f"Standalone DRM anchor changed in {path}")
        if kms_card not in source:
            source = source.replace(drm_anchor, drm_anchor + kms_card, 1)
        config_anchor = '    drastic_config="$work/config/drastic.cfg"\n'
        if source.count(config_anchor) != 1:
            raise SystemExit(f"DraStic config anchor changed in {path}")
        if 'if [ ! -e "$work/config/.rk3566-frameskip-v1" ]; then' not in source:
            source = source.replace(config_anchor, config_anchor + '''\
    if [ ! -e "$work/config/.rk3566-frameskip-v1" ]; then
        # Migrate a pristine copy of the old factory configuration. Existing
        # RGB30 migrations and custom global or per-game settings take priority.
        if [ ! -e "$work/config/.rgb30-frameskip-v1" ] &&
           "$BB" sed 's/^frameskip_type = 0$/frameskip_type = 2/' \\
               "$runtime/config/drastic.cfg" | "$BB" cmp -s - "$drastic_config"; then
            "$BB" cp -p "$runtime/config/drastic.cfg" "$drastic_config.next"
            "$BB" mv "$drastic_config.next" "$drastic_config"
        fi
        : >"$work/config/.rk3566-frameskip-v1"
    fi
''', 1)
        # Keep the packaged runner and launcher protocol paired, including
        # when rebuilding from an older SYSTEM with a legacy runner.
        runner = root / "emulator/standalone/drastic/runner"
        handshake = b"PLUMOS_DRASTIC_PRESENTED\0" in runner.read_bytes()
        start = '    "$BB" rm -f /dev/shm/NDS_SHM /tmp/NDS_SHM\n    drastic_debug_level='
        stop = "    printf 'drastic_exit=rc-%s"
        supervisor = Path(__file__).with_name("drastic-startup.sh").read_text()
        if handshake and "    start_drastic_runner() {" not in source:
            if source.count(start) != 1 or source.count(stop) != 1:
                raise SystemExit(f"Unexpected DraStic startup in {path}")
            begin = source.index(start)
            end = source.index(stop, begin)
            launch = source[begin:end]
            def function(name, first, last):
                body = launch[launch.index(first):launch.index(last)]
                return f"    {name}() {{\n" + textwrap.indent(body, "    ") + "    }\n"
            functions = function("start_drastic_runner", "    drastic_debug_level=", "    runner_ready=0")
            functions += function("start_drastic_core", "    printf 'drastic_start=", "    # A signal")
            if functions.count('exec "$BB"') != 2:
                raise SystemExit(f"Unexpected DraStic loader commands in {path}")
            functions = functions.replace('exec "$BB"', 'exec "$@" "$BB"').replace("        set +e\n", "")
            source = source[:begin] + functions + supervisor + source[end:]
        if handshake != (source.count(supervisor) == 1) or (not handshake and start not in source):
            raise SystemExit(f"Mismatched DraStic launcher and runner in {path}")
    if addition not in source:
        if source.count(anchor) != 1:
            raise SystemExit(f"Menu binding anchor changed in {path}")
        source = source.replace(anchor, addition + anchor, 1)
    if source.count(addition) != 1:
        raise SystemExit(f"Duplicate menu binding in {path}")
    if args.check and source != original:
        raise SystemExit(f"Missing or outdated menu binding in {path}")
    if source != original:
        path.write_text(source)
        changed[relative] = hashlib.sha256(path.read_bytes()).hexdigest()

for checksum in (root / "components").glob("*/checksums.sha256"):
    source = checksum.read_text()
    lines = []
    for line in source.splitlines(keepends=True):
        digest, separator, relative = line.rstrip("\n").partition("  ")
        if separator and relative in changed:
            line = f"{changed[relative]}  {relative}\n"
        lines.append(line)
    updated = "".join(lines)
    if updated != source:
        checksum.write_text(updated)
