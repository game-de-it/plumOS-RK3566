#!/bin/bash
# Build the A55 libretro core against the runtime's glibc.
set -euo pipefail
out=${1:?output directory}
mkdir "$out"
out=$(cd "$out" && pwd)
revision=c81388582cbb2e25e7f704514a7e7db377347072
here=$(cd "$(dirname "$0")" && pwd)
# Optional external optimization input. A clean checkout builds without it.
profile=${YABANJIN_PROFILE-$(git -C "$here" config --local --get plumos.yabanjinProfile 2>/dev/null || true)}
mounts=()
if [ -n "$profile" ]; then
    test -s "$profile" || { echo "Missing Yabanjin profile" >&2; exit 1; }
    profile=$(cd "$(dirname "$profile")" && pwd)/$(basename "$profile")
    mounts=(-v "$profile:/profile.tar.gz:ro")
fi
src=$(mktemp -d)
trap 'rm -rf "$src"' EXIT
if [ -n "${YABANJIN_GIT:-}" ]; then
    git -C "$YABANJIN_GIT" archive "$revision" | tar xf - -C "$src"
else
    git init -q "$src"
    git -C "$src" fetch --depth=1 https://github.com/PitiBatou/yabanjin.git "$revision"
    git -C "$src" archive "$revision" | tar xf - -C "$src"
    rm -rf "$src/.git"
fi
# The source archive has no .git directory. The packaged manifest records the revision.
cp "$here/yabanjin-cd-restore.h" "$here/yabanjin-history.h" "$src/yabause/src/"
# CCD reads use absolute IMG offsets. fad_end is unknown at this point.
python3 - "$src/yabause/src/cd-libretro.c" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
makefile = path.parent / 'libretro/Makefile'
makefile.write_bytes(makefile.read_bytes().replace(b'git rev-parse --short HEAD || echo unknown', b'echo unknown'))
data = path.read_bytes()
old = b'track->file_size = (track->fad_end+1-track->fad_start)*2352;'
if data.count(old) != 1:
    raise SystemExit("Review the upstream CCD reader")
path.write_bytes(data.replace(old, b'/* Reads use absolute IMG offsets. fad_end is not yet known here. */\r\n\t\t\ttrack->file_size = filestream_get_size(fp);'))
# Command 0x63 must update both the live pointer and the serialized selector.
def insert_after(filename, anchor, addition):
    source = path.parent / filename
    code = source.read_bytes()
    if code.count(anchor) != 1:
        raise SystemExit(f"Review Yabanjin CD state handling in {filename}")
    # Preserve the original source coordinates used by the pinned GCC profile.
    line = code[:code.index(anchor)+len(anchor)].count(b'\n') + 2
    source.write_bytes(code.replace(anchor, anchor + addition + f'\n#line {line}'.encode()))

insert_after('cs2buffer.c', b'Cs2Area->datatranspartition = Cs2Area->partition + gtdsdbufno;',
             b'\n   Cs2Area->datatranspartitionnum = (u8)gtdsdbufno;')
insert_after('cs2.c', b'// The transfer\'s partition was saved as a number only',
             b'\n   Cs2RestoreSelector();')
insert_after('cs2.c', b'#include "cs2_local.h"', b'\n#include "yabanjin-cd-restore.h"')
# The extra restore call changes this loader's control flow. Keep strict
# profile checking everywhere else, including the emulation loop.
loader = path.parent / 'cs2.c'
sig = b'int Cs2LoadState('
assert loader.read_bytes().count(sig) == 1
loader.write_bytes(loader.read_bytes().replace(sig, b'__attribute__((no_profile_instrument_function)) ' + sig))
drc = 'sh2_dynarec/sh2_dynarec.c'
ra = 'libretro/libretro.c'
insert_after(drc, b'r = sh2_recompile_block_body(addr);', b'\n  yh_record(addr);')
insert_after(drc, b'static int drc_compiling, drc_bogus;', b'\n#include "../yabanjin-history.h"')
insert_after('memory.c', b'invalidate_all_pages();', b'\n      extern int yh_pending; yh_pending=1;')
insert_after(ra, b'void retro_run(void)\n{', b'\n   extern void yh_tick(void); yh_tick();')
insert_after(ra, b'void retro_unload_game(void)\n{', b'\n   extern void yh_close(void); yh_close();')
# 0.8.0 always uses the SH-2 recompiler and no longer exposes sh2coretype.
insert_after(ra, b'crash_log_install();', b'\n   extern void yh_open(const char *); yh_open(info->path);')
# Only the entry points with changed control flow lack matching counters.
for file, signature in [(drc,b'int sh2_recompile_block(int addr)\n{'),
                        (ra,b'bool retro_load_game('), (ra,b'void retro_unload_game('),
                        (ra,b'void retro_run(')]:
    unit = path.parent / file
    data = unit.read_bytes()
    assert data.count(signature)==1
    unit.write_bytes(data.replace(signature,b'__attribute__((no_profile_instrument_function)) '+signature))
# Start at full redraw. The Core Options setting still takes precedence.
options = path.parent / 'libretro/libretro_core_options.h'
data = options.read_bytes()
start = data.index(b'"yabanjin_frameskip"')
end = data.index(b'"yabanjin_frameskip_threshold"', start)
i = data.rindex(b'"auto"', start, end)
options.write_bytes(data[:i] + b'"disabled"' + data[i + len(b'"auto"'):])
PY
# GCC keys each profile by the training build's absolute object path.
docker run --rm --network none --platform linux/arm64 -v "$src:/eval/train" \
    ${mounts[@]+"${mounts[@]}"} -v "$out:/out" \
    -w /eval/train/yabause/src/libretro plumos-rk3566-bubble-tools:ec81d42 bash -ec '
    mode=off
    if [ -f /profile.tar.gz ]; then
        mkdir -p pgo-profile/o
        tar xzf /profile.tar.gz -C pgo-profile/o
        mode=use
    fi
    make -j6 platform=arcs CC="gcc -Werror=missing-profile -Werror=coverage-mismatch" CC_AS=gcc AR=ar LTO=1 PGO="$mode"
    install -Dm644 yabanjin_libretro.so /out/cores/yabanjin_libretro.so
    install -Dm644 yabanjin_libretro.info /out/info/yabanjin_libretro.info
    install -Dm644 ../../COPYING /out/licenses/yabanjin-LICENSE
    install -Dm644 /eval/train/THIRD-PARTY-NOTICES.txt /out/licenses/yabanjin-NOTICES.txt
'
