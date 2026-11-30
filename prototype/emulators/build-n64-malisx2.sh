#!/bin/bash
set -euo pipefail

destination=${1:?Output directory is required}
mkdir "$destination"
destination=$(cd "$destination" && pwd)
recipe=$(cd "$(dirname "$0")" && pwd)
image=plumos-rk3566-bubble-tools:ec81d42

docker run --rm -i --platform linux/arm64 -v "$destination:/out" \
    -v "$recipe/rk3566-n64-malisx2.patch:/n64.patch:ro" "$image" bash -s <<'BUILD'
set -euo pipefail
revision=98c1b0d877542b01314b3b04272282ba223b65b3
source=$(mktemp -d)
git init --quiet "$source"
git -C "$source" fetch --depth=1 https://github.com/libretro/mupen64plus-libretro-nx.git "$revision"
git -C "$source" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$source" rev-parse HEAD)" = "$revision"
cd "$source"
git apply /n64.patch
make -j6 platform=arm64_cortex_a53_gles2 HAVE_LTCG=0 HAVE_PARALLEL_RDP=1 \
    HAVE_PARALLEL_RSP=1 CORE_NAME=mupen64plus-malisx2
install -m644 mupen64plus_next_libretro.so /out/mupen64plus_next_malisx2_libretro.so
strip --strip-unneeded /out/mupen64plus_next_malisx2_libretro.so
for notice in LICENSE mupen64plus-video-paraLLEl/parallel-rdp/LICENSE \
    mupen64plus-rsp-paraLLEl/LICENSE mupen64plus-rsp-paraLLEl/LICENSE.MIT \
    mupen64plus-rsp-paraLLEl/LICENSE.LESSER mupen64plus-rsp-paraLLEl/lightning/COPYING \
    mupen64plus-rsp-paraLLEl/lightning/COPYING.LESSER; do
    printf '\n%s\n\n' "$notice"
    cat "$notice"
done >/out/Mupen64Plus-Next-MaliSX2-LICENSE
printf '%s\n' "$revision" >/out/SOURCE_COMMIT
(cd /out && sha256sum mupen64plus_next_malisx2_libretro.so Mupen64Plus-Next-MaliSX2-LICENSE > SHA256SUMS)
BUILD
