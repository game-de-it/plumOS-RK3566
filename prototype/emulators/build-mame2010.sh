#!/bin/bash
set -euo pipefail

destination=${1:?Output directory is required}
mkdir "$destination"
destination=$(cd "$destination" && pwd)
docker run --rm -i --platform linux/arm64 -v "$destination:/out" \
    plumos-rk3566-bubble-tools:ec81d42 bash -s <<'BUILD'
set -euo pipefail
revision=16a9093cf0fded4895c035e7fb01e88f38eaf08d
git init -q /tmp/mame2010
cd /tmp/mame2010
git fetch --depth 1 https://github.com/libretro/mame2010-libretro.git "$revision"
git checkout -q --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$revision"
# The pinned port still calls the old libretro-common path API.
sed -i "s/path_default_slash()/PATH_DEFAULT_SLASH()/g" src/osd/retro/retromain.c
# The hiscore logger needs the filename string rather than its astring object.
sed -i '/attempting to load hiscore data/s/, fname);/, astring_c(fname));/' src/emu/hiscore.c
make -j8 platform=unix PTR64=1 FORCE_DRC_C_BACKEND=1 ARCHOPTS=-mcpu=cortex-a55
strip --strip-unneeded -o /out/mame2010_libretro.so mame2010_libretro.so
install -m644 docs/license.txt /out/MAME2010-LICENSE
BUILD
