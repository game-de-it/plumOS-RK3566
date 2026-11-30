#!/bin/bash
set -euo pipefail

output=${1:?Output directory is required}
mkdir "$output"
output=$(cd "$output" && pwd)
image=plumos-rk3566-bubble-tools:ec81d42

docker run --rm -i --platform linux/arm64 -v "$output:/out" "$image" bash -s <<'BUILD'
set -euo pipefail
revision=7baf0f5ceb592682c945d2212eb76faf8d6dd681
source=$(mktemp -d)
git init --quiet "$source"
git -C "$source" fetch --depth=1 https://github.com/libretro/parallel-n64.git "$revision"
git -C "$source" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$source" rev-parse HEAD)" = "$revision"
cd "$source"

# Keep the new core's per-core configuration and state separate from the bundled core.
sed -i 's/info->library_name = "ParaLLEl N64";/info->library_name = "ParaLLEl N64 (GLideN64)";/' libretro/libretro.c
make -j8 platform=unix GLES=1 GLES3=1 HAVE_PARALLEL=1 HAVE_PARALLEL_RSP=1 \
    CPUFLAGS="-march=armv8-a+crc -mtune=cortex-a55" >/out/build.log 2>&1 || {
    tail -n 40 /out/build.log >&2
    exit 1
}
install -m644 parallel_n64_libretro.so /out/parallel_n64_malisx2_libretro.so
strip --strip-unneeded /out/parallel_n64_malisx2_libretro.so
for notice in mupen64plus-core/LICENSES mupen64plus-rsp-hle/LICENSES \
    mupen64plus-rsp-cxd4/COPYING mupen64plus-rsp-paraLLEl/LICENSE \
    mupen64plus-rsp-paraLLEl/LICENSE.MIT mupen64plus-rsp-paraLLEl/LICENSE.LESSER \
    mupen64plus-rsp-paraLLEl/lightning/COPYING mupen64plus-rsp-paraLLEl/lightning/COPYING.LESSER \
    mupen64plus-video-gln64/src/COPYING \
    mupen64plus-video-paraLLEl/parallel-rdp/LICENSE; do
    printf '\n%s\n\n' "$notice"
    cat "$notice"
done >/out/ParaLLEl-N64-Vulkan-LICENSE
printf '%s\n' "$revision" >/out/SOURCE_COMMIT
(cd /out && sha256sum parallel_n64_malisx2_libretro.so ParaLLEl-N64-Vulkan-LICENSE > SHA256SUMS)
BUILD
