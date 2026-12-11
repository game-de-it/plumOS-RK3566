#!/bin/bash
set -euo pipefail

if [ "$#" -lt 2 ] || [ "$#" -gt 3 ] || {
    [ "$#" -eq 3 ] && [ "$3" != --retroarch-only ] && [ "$3" != --flycast-only ]
}; then
    echo "Usage: $0 PREPARED_BUBBLE_SOURCE NEW_OUTPUT_DIRECTORY [--retroarch-only|--flycast-only]" >&2
    exit 2
fi
source=$(cd "$1" && pwd)
mkdir "$2"
output=$(cd "$2" && pwd)
prototype=$(cd "$(dirname "$0")/.." && pwd)
image=plumos-rk3566-bubble-tools:ec81d42

docker run --rm -i --platform linux/arm64 \
    -v "$source:/base:ro" -v "$output:/out" \
    -v "$prototype/patches:/patches:ro" "$image" bash -s -- "${3:-}" <<'BUILD'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends libvulkan-dev
work=$(mktemp -d)
checkout() {
    local url=$1 revision=$2 target=$3
    git init --quiet "$target"
    git -C "$target" fetch --depth=1 "$url" "$revision"
    git -C "$target" checkout --quiet --detach FETCH_HEAD
    test "$(git -C "$target" rev-parse HEAD)" = "$revision"
}

build_retroarch() (
    checkout https://github.com/libretro/RetroArch.git \
        69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576 "$work/retroarch"
    cd "$work/retroarch"
    cp /base/display/rk3566-kms-panel.h gfx/drivers_context/
    cp -R /base/display/plumos-rga gfx/drivers_context/
    for patch in /base/patches/retroarch/*.patch; do git apply "$patch"; done
    ./configure --prefix=/usr \
        --disable-x11 --disable-wayland --disable-opengl --disable-opengl1 \
        --disable-opengl_core --enable-opengles --enable-egl --enable-kms \
        --enable-plain_drm --enable-rgui --enable-xmb --enable-ozone --enable-freetype \
        --disable-sdl --disable-sdl2 --enable-alsa --enable-udev \
        --disable-pulse --disable-jack --disable-oss --enable-vulkan --enable-vulkan_display \
        --disable-ffmpeg --disable-networking
    grep -qx 'HAVE_VULKAN = 1' config.mk
    grep -qx 'HAVE_VULKAN_DISPLAY = 1' config.mk
    make -j4
    install -m755 retroarch /out/retroarch-vulkan
    strip /out/retroarch-vulkan
)

build_flycast() (
    # Use the same Flycast revision as the GLES core so the renderer can be compared.
    checkout https://github.com/libretro/flycast.git \
        2ff10303554f9ab310bd4a71252d4b2519a6b523 "$work/flycast"
    cd "$work/flycast"
    git apply /patches/rk3566-flycast-vulkan-clip-depth.patch
    make -j4 platform=odroidc4 HAVE_VULKAN=1 CC_AS=cc
    install -m644 flycast_libretro.so /out/flycast_malisx2_libretro.so
    strip --strip-unneeded /out/flycast_malisx2_libretro.so
)

if [ "${1:-}" = --retroarch-only ]; then
    build_retroarch > /out/retroarch-build.log 2>&1 &
    wait "$!" || {
        tail -n 30 /out/retroarch-build.log >&2
        exit 1
    }
    (cd /out && sha256sum retroarch-vulkan > SHA256SUMS)
    exit 0
fi

if [ "${1:-}" = --flycast-only ]; then
    build_flycast > /out/flycast-build.log 2>&1 || {
        tail -n 30 /out/flycast-build.log >&2
        exit 1
    }
    (cd /out && sha256sum flycast_malisx2_libretro.so > SHA256SUMS)
    exit 0
fi

build_retroarch > /out/retroarch-build.log 2>&1 &
retroarch_job=$!
build_flycast > /out/flycast-build.log 2>&1 &
flycast_job=$!
result=0
wait "$retroarch_job" || result=1
wait "$flycast_job" || result=1
if [ "$result" -ne 0 ]; then
    tail -n 30 /out/{retroarch,flycast}-build.log >&2
    exit "$result"
fi
(cd /out && sha256sum retroarch-vulkan flycast_malisx2_libretro.so > SHA256SUMS)
BUILD
