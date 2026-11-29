#!/bin/bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi
mkdir "$1"
output=$(cd "$1" && pwd)
prototype=$(cd "$(dirname "$0")/.." && pwd)
image=plumos-rk3566-bubble-tools:ec81d42

docker run --rm -i --platform linux/arm64 \
    -v "$output:/out" -v "$prototype/patches:/patches:ro" "$image" bash -s <<'BUILD'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends libvulkan-dev

revision=603814c9f73b773c455d9a497f389d2f93a257fd
rocknix=cefc14339a4ae18c02bb69888f27835e50664b60
patch_url="https://raw.githubusercontent.com/ROCKNIX/distribution/$rocknix/projects/ROCKNIX/packages/emulators/libretro/flycast2021-lr/patches"

source=$(mktemp -d)
cd "$source"
git init --quiet
git fetch --depth=1 https://github.com/metallic77/flycast.git "$revision"
git checkout --quiet --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$revision"

apply_rocknix_patch() {
    local path=$1 digest=$2
    curl -fsSL --retry 3 "$patch_url/$path" -o rocknix.patch
    printf '%s  rocknix.patch\n' "$digest" | sha256sum --check
    sed 's/@DEVICE@/RK3566/g' rocknix.patch | git apply --whitespace=nowarn
    rm rocknix.patch
}
apply_rocknix_patch 01-fix-gcc14.patch c8a480c2007174d6b59613b83d42b08e969397dce8b6b44e8a3d4d716ad27070
apply_rocknix_patch 02-fix-postprocess-render.patch db0bda5440bc9e84364335f79b5ac54823bcbfbe251faed7b6a7ba8f75f96987
apply_rocknix_patch aarch64/000-platform.patch 30a57e10d69ab5df54743bd3b5a9e5ec355af6a25a9b16673ffa380e5ce0e999
git apply /patches/rk3566-flycast2021-vulkan-clip-depth.patch
git apply /patches/rk3566-flycast2021-vulkan-frame-swap.patch
sed -i 's/define CORE_OPTION_NAME "reicast"/define CORE_OPTION_NAME "flycast2021"/' core/libretro/libretro_core_option_defines.h
grep -q 'define CORE_OPTION_NAME "flycast2021"' core/libretro/libretro_core_option_defines.h
# Give RetroArch a separate core name for options and save states.
sed -i 's/info->library_name = "Flycast";/info->library_name = "Flycast 2021";/' core/libretro/libretro.cpp
grep -q 'info->library_name = "Flycast 2021";' core/libretro/libretro.cpp
sed -i 's/\-O[23]/-Ofast/' Makefile

export CFLAGS="-mcpu=cortex-a55+crc+crypto+fp+simd+rcpc"
export LDFLAGS="-fuse-ld=gold"
make -j6 platform=RK3566 ARCH=aarch64 FORCE_GLES=1 HAVE_VULKAN=1 \
    HAVE_OPENMP=0 HAVE_LTCG=0 GIT_VERSION="${revision:0:7}" CC_AS="cc -c -fPIC"

install -m644 flycast_libretro.so /out/flycast2021_libretro.so
strip --strip-unneeded /out/flycast2021_libretro.so
install -Dm644 LICENSE /out/Flycast2021-LICENSE
(cd /out && sha256sum flycast2021_libretro.so Flycast2021-LICENSE > SHA256SUMS)
BUILD
