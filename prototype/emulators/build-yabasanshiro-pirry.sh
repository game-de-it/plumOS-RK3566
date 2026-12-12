#!/bin/bash
set -euo pipefail

destination=${1:?Output directory is required}
mkdir -p "$(dirname "$destination")"
mkdir "$destination"
destination=$(cd "$destination" && pwd)
image=plumos-rk3566-bubble-tools:ec81d42
patch_dir=$(cd "$(dirname "$0")" && pwd)

docker run --rm -i --platform linux/arm64 -v "$destination:/out" \
    -v "$patch_dir:/patches:ro" "$image" bash -s <<'BUILD'
set -euo pipefail
revision=b50948b36ebe3f89e938a4bc05e2e9ff27a11565
patches=https://raw.githubusercontent.com/ROCKNIX/distribution/e1ccfe503e722df800d8d5cc47280d4f9916739b/projects/ROCKNIX/packages/emulators/standalone/yabasanshiro-pirry-sa/patches
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq libboost-dev libopenal-dev libsdl2-dev libgles-dev libegl-dev \
    libgbm-dev libdrm-dev libpng-dev libcurl4-openssl-dev libudev-dev libasound2-dev \
    cmake pkg-config libzstd-dev

work=$(mktemp -d)
cd "$work"
git init -q source
git -C source fetch --depth 1 https://github.com/pirrypirrypirry/yabasanshiro-pirry.git "$revision"
git -C source checkout -q --detach FETCH_HEAD
test "$(git -C source rev-parse HEAD)" = "$revision"
git -C source submodule update --init --depth 1
for patch in 02-yabasanshiroSA-use-system-libpng.patch 05-cmake-fixes.patch; do
    curl -fsSL "$patches/$patch" -o "$patch"
done
sha256sum -c <<'SUMS'
d9712f2c00d7425740c9592119ab6a25b5b2af28a174e224a0b188a5fe65cbab  02-yabasanshiroSA-use-system-libpng.patch
ba890ced50467ef79506c0b5d8aaaddce802733934e9834fe687f04ca032cfeb  05-cmake-fixes.patch
SUMS
git -C source apply "$work/02-yabasanshiroSA-use-system-libpng.patch"
# The pinned revision already changed the SDL audio source around this hunk.
git -C source apply --exclude=yabause/src/sndsdl.c "$work/05-cmake-fixes.patch"
git -C source apply /patches/yabasanshiro-pirry-vdp1-readback.patch
git -C source apply /patches/yabasanshiro-pirry-rotation-readback.patch
# The pinned SCU source uses CRLF.
sed -i 's/\r$//' source/yabause/src/scu.c
git -C source apply /patches/pirry-rotation-dma.patch
git -C source apply /patches/yabasanshiro-pirry-sprite-color-window.patch
git -C source apply /patches/yabasanshiro-pirry-fit-drawable.patch
git -C source apply /patches/pirry-orange-focus.patch
git -C source apply /patches/pirry-sh2-input-capture.patch
git -C source -c core.whitespace=cr-at-eol apply /patches/pirry-cdda-track-type.patch
sed -i 's/#GIT_SHALLOW 1/GIT_SHALLOW 1/' source/yabause/src/retro_arena/CMakeLists.txt

flags='-O3 -mcpu=cortex-a55 -fno-strict-aliasing -D_GNU_SOURCE'
lib=/usr/lib/aarch64-linux-gnu
cmake -S source/yabause -B build -DCMAKE_BUILD_TYPE=Release -DYAB_PORTS=retro_arena \
    -DYAB_WANT_DYNAREC_DEVMIYAX=ON -DYAB_WANT_VULKAN=OFF -DUSE_EGL=ON -DUSE_OPENGL=OFF \
    -DCMAKE_SKIP_RPATH=ON \
    -DCMAKE_C_FLAGS="$flags" -DCMAKE_CXX_FLAGS="$flags" \
    -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-multiple-definition \
    -DLIBPNG_LIB_DIR="$lib" -Dpng_STATIC_LIBRARIES="$lib/libpng16.so"
cmake --build build -j8
strip -o /out/yabasanshiro-pirry build/src/retro_arena/yabasanshiro
install -m644 source/yabause/COPYING.txt /out/
printf '%s\n' "$revision" >/out/SOURCE_COMMIT
BUILD
