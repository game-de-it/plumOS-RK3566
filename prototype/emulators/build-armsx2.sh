#!/bin/bash
set -euo pipefail

destination=${1:?Output directory is required}
mkdir "$destination"
destination=$(cd "$destination" && pwd)
recipe=$(cd "$(dirname "$0")" && pwd)

docker run --rm -i --platform linux/arm64 -v "$destination:/out" \
    -v "$recipe/armsx2-handheld-font.patch:/handheld-font.patch:ro" \
    -v "$recipe/armsx2-rg-arc-panel.patch:/rg-arc-panel.patch:ro" \
    -v "$recipe/armsx2-sdl-signal-exit.patch:/sdl-signal-exit.patch:ro" \
    debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e bash -s <<'BUILD'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
revision=1d1c26d8a2a7db715c674a2831176b13a256f868
upstream=https://github.com/ARMSX2/ARMSX2
profile=platforms/android/pgo/armsx2.profdata
profile_sha256=c6ad983b23293b2daa8dd15636c3d749bdf8b51e7e599b2c7ec0b3d7c3836627
archive=https://codeload.github.com/ARMSX2/ARMSX2/tar.gz/$revision
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
prefix=$work/prefix
jobs=5

apt-get update -qq
apt-get install -y --no-install-recommends clang-19 llvm-19 lld-19 build-essential \
    cmake ninja-build pkg-config patch ca-certificates curl libasound2-dev libcurl4-openssl-dev \
    libdbus-1-dev libdrm-dev libegl-dev libevdev-dev libgbm-dev libudev-dev libfontconfig-dev \
    libjpeg-dev libpcap-dev libssl-dev libwebp-dev liblz4-dev zlib1g-dev libshaderc-dev \
    spirv-tools glslang-dev libfmt-dev

cd "$work"
fetch() {
    local name=$1 url=$2 digest=$3
    curl -fsSL --retry 3 "$url" -o "$name.tar.gz"
    printf '%s  %s\n' "$digest" "$name.tar.gz" | sha256sum --check
    mkdir "$name"
    tar --strip-components=1 -xf "$name.tar.gz" -C "$name"
}
fetch source "$archive" 970287e015ccc7684506d42e38297ffcdfca010d23d27797e399bca71f63aac3
patch -d source -p1 < /handheld-font.patch
patch -d source -p1 < /rg-arc-panel.patch
patch -d source -p1 < /sdl-signal-exit.patch
printf '%s  %s\n' "$profile_sha256" "source/$profile" | sha256sum --check
llvm-profdata-19 show "source/$profile"

build_dependency() {
    local name=$1 source=$2
    shift 2
    cmake -S "$source" -B "$name/out" -G Ninja -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_PREFIX_PATH="$prefix" -DCMAKE_INSTALL_PREFIX="$prefix" \
        -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON "$@"
    cmake --build "$name/out" -j "$jobs"
    cmake --install "$name/out"
}
github=https://codeload.github.com
fetch png "$github/pnggroup/libpng/tar.gz/refs/tags/v1.6.51" b1872484c1c5c70acc79cbb15fb366df954fa8d5dacbe7f729d858902d17933c
build_dependency png png -DPNG_SHARED=OFF -DPNG_STATIC=ON -DPNG_TESTS=OFF -DPNG_TOOLS=OFF
fetch zstd "$github/facebook/zstd/tar.gz/refs/tags/v1.5.7" 37d7284556b20954e56e1ca85b80226768902e2edabd3b649e9e72c0c9012ee3
build_dependency zstd zstd/build/cmake -DZSTD_BUILD_SHARED=OFF -DZSTD_BUILD_STATIC=ON \
    -DZSTD_BUILD_PROGRAMS=OFF -DZSTD_BUILD_TESTS=OFF
fetch sdl https://libsdl.org/release/SDL3-3.2.26.tar.gz dad488474a51a0b01d547cd2834893d6299328d2e30f479a3564088b5476bae2
build_dependency sdl sdl -DSDL_STATIC=ON -DSDL_SHARED=OFF -DSDL_VIDEO=OFF -DSDL_POWER=OFF \
    -DSDL_SENSOR=OFF -DSDL_DIALOG=OFF -DSDL_TRAY=OFF -DSDL_TEST_LIBRARY=OFF \
    -DSDL_TESTS=OFF -DSDL_UNIX_CONSOLE_BUILD=ON
fetch plutovg "$github/sammycage/plutovg/tar.gz/refs/tags/v1.3.2" 7bd4e79ce18b1d47517e7e91fbb7cf19d4f01942804a519bc7c0bf32b6325dd5
build_dependency plutovg plutovg -DPLUTOVG_BUILD_EXAMPLES=OFF
fetch plutosvg "$github/sammycage/plutosvg/tar.gz/refs/tags/v0.0.7" 78561b571ac224030cdc450ca2986b4de915c2ba7616004a6d71a379bffd15f3
build_dependency plutosvg plutosvg -DPLUTOSVG_ENABLE_FREETYPE=ON -DPLUTOSVG_BUILD_EXAMPLES=OFF

# Debian ships the shader compiler and its static dependencies as separate archives.
lib=/usr/lib/aarch64-linux-gnu
shaderc=$prefix/lib/libshaderc_combined.a
{
    printf 'CREATE %s\n' "$shaderc"
    for name in shaderc_combined SPIRV glslang MachineIndependent GenericCodeGen \
        OGLCompiler OSDependent HLSL SPIRV-Tools-opt SPIRV-Tools; do
        printf 'ADDLIB %s/lib%s.a\n' "$lib" "$name"
    done
    printf 'SAVE\nEND\n'
} | ar -M

pgo="-fprofile-use=$work/source/$profile"
cmake -S source -B build -G Ninja \
    -DARMSX2_VERSION="${revision:0:10}" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=ON -DCMAKE_PREFIX_PATH="$prefix" \
    -DCMAKE_C_COMPILER=clang-19 -DCMAKE_CXX_COMPILER=clang++-19 \
    -DCMAKE_C_FLAGS="$pgo" -DCMAKE_CXX_FLAGS="$pgo" \
    -DCMAKE_EXE_LINKER_FLAGS="-fuse-ld=lld -Wl,--thinlto-jobs=2 $pgo" \
    -DCMAKE_MODULE_LINKER_FLAGS="-fuse-ld=lld $pgo" -DSHADERC_LIBRARY="$shaderc" \
    -DENABLE_QT_UI=OFF -DENABLE_SDL_FRONTEND=ON -DENABLE_GSRUNNER=OFF \
    -DENABLE_TESTS=OFF -DENABLE_RECOMPILER_TEST_HOOKS=OFF -DENABLE_SETCAP=OFF \
    -DUSE_BACKTRACE=OFF -DX11_API=OFF -DWAYLAND_API=OFF -DDISABLE_ADVANCE_SIMD=TRUE \
    -DOVERRIDE_HOST_PAGE_SIZE=4096 -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON
cmake --build build -j "$jobs" --target pcsx2-sdl

llvm-strip-19 --strip-unneeded -o /out/armsx2-sdl build/bin/armsx2-sdl
chmod 755 /out/armsx2-sdl
cp -a source/bin/resources /out/
install -Dm644 "$lib/libpcap.so.0.8" /out/lib/libpcap.so.0.8
install -Dm644 source/COPYING.GPLv3 /out/licenses/COPYING.GPLv3
for package in libpcap0.8 libshaderc-dev glslang-dev spirv-tools; do
    install -m644 "/usr/share/doc/$package/copyright" "/out/licenses/$package.txt"
done
install -m644 png/LICENSE /out/licenses/libpng.txt
install -m644 zstd/LICENSE /out/licenses/zstd.txt
install -m644 sdl/LICENSE.txt /out/licenses/SDL3.txt
install -m644 plutovg/LICENSE /out/licenses/plutovg.txt
install -m644 plutosvg/LICENSE /out/licenses/plutosvg.txt
printf '%s\n' "$revision" > /out/SOURCE_COMMIT
printf '%s\n' "$upstream/tree/$revision" "$archive" \
    "$upstream/blob/$revision/$profile" "PGO profile SHA-256 $profile_sha256" \
    > /out/licenses/SOURCE.txt
LD_LIBRARY_PATH=/out/lib /out/armsx2-sdl --version
BUILD
