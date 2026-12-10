#!/bin/bash
set -euo pipefail

destination=${1:?Output directory is required}
mkdir "$destination"
destination=$(cd "$destination" && pwd)
recipe=$(cd "$(dirname "$0")" && pwd)
headers=$(mktemp -d)
trap 'rm -rf "$headers"' EXIT
"$recipe/display/fetch-rga-headers.sh" "$headers/rga"

docker run --rm -i --platform linux/arm64 -v "$destination:/out" -v "$recipe:/recipe:ro" \
    -v "$headers/rga:/rga-headers:ro" \
    plumos-rk3566-bubble-tools:ec81d42 bash -s <<'BUILD'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
revision=30ac244e064748164c2ea4a135a597761aa1ab63
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
jobs=$(nproc)
prefix=$work/prefix

apt-get update -qq
apt-get install -y --no-install-recommends libasound2-dev libdrm-dev libgbm-dev \
    libegl-dev libgles-dev libudev-dev libfontconfig1-dev libfreetype-dev \
    libharfbuzz-dev libfribidi-dev libcurl4-openssl-dev

git init -q ppsspp
git -C ppsspp remote add origin https://github.com/hrydgard/ppsspp.git
git -C ppsspp fetch --depth 1 origin refs/tags/v2.0:refs/tags/v2.0
git -C ppsspp checkout -q --detach v2.0
test "$(git -C ppsspp rev-parse HEAD)" = "$revision"
git -C ppsspp submodule update --init --recursive --depth 1 --jobs "$jobs" -- \
    assets/debugger ext/OpenXR-SDK ext/SPIRV-Cross ext/aemu_postoffice ext/armips ext/cpu_features \
    ext/discord-rpc ext/freetype ext/glslang ext/libchdr ext/lua ext/miniupnp ext/nanosvg \
    ext/rapidjson ext/rcheevos ext/zstd
git -C ppsspp apply /recipe/rk3566-ppsspp-2.0.patch

fetch() {
    local name=$1 url=$2 checksum=$3
    curl -fsSL --retry 3 "$url" -o "$name.tar.gz"
    printf '%s  %s.tar.gz\n' "$checksum" "$name" | sha256sum -c
    mkdir "$name"
    tar -xf "$name.tar.gz" --strip-components=1 -C "$name"
}
build_dependency() {
    local name=$1
    shift
    cmake -S "$name" -B "$name-build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX="$prefix" -DCMAKE_PREFIX_PATH="$prefix" \
        -DCMAKE_POSITION_INDEPENDENT_CODE=ON "$@"
    cmake --build "$name-build" -j "$jobs"
    cmake --install "$name-build"
}

fetch sdl https://github.com/libsdl-org/SDL/releases/download/release-3.4.22/SDL3-3.4.22.tar.gz \
    60311d7eb782ba4db8dcf29c01c25e04071973a464a31dd96016dcdbe3ec9427
sdl_kms=sdl/src/video/kmsdrm
cp /recipe/display/rk3566-kms-panel.h "$sdl_kms/"
mkdir "$sdl_kms/plumos-rga"
cp /rga-headers/{RgaApi.h,drmrga.h,rga.h} "$sdl_kms/plumos-rga/"
patch -d sdl -p1 </recipe/display/sdl3-ppsspp-rk3566-kms.patch
build_dependency sdl -DSDL_UNIX_CONSOLE_BUILD=ON -DSDL_SHARED=OFF -DSDL_STATIC=ON \
    -DSDL_TESTS=OFF -DSDL_TEST_LIBRARY=OFF -DSDL_X11=OFF -DSDL_WAYLAND=OFF \
    -DSDL_KMSDRM=ON -DSDL_OPENGLES=ON -DSDL_OPENGL=OFF -DSDL_VULKAN=ON \
    -DSDL_ALSA=ON -DSDL_PULSEAUDIO=OFF -DSDL_PIPEWIRE=OFF
fetch sdl_ttf https://codeload.github.com/libsdl-org/SDL_ttf/tar.gz/refs/tags/release-3.2.2 \
    ff6b81d3dc39d843cc3ead6dedd68043a79513d266792ea89445547ef4e9b073
build_dependency sdl_ttf -DBUILD_SHARED_LIBS=OFF -DSDLTTF_VENDORED=OFF -DSDLTTF_SAMPLES=OFF

flags='-O3 -mcpu=cortex-a55 -fomit-frame-pointer'
cmake -S ppsspp -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$prefix" \
    -DCMAKE_C_FLAGS="$flags" -DCMAKE_CXX_FLAGS="$flags" -DUSING_EGL=ON -DUSING_FBDEV=ON \
    -DUSING_GLES2=ON -DVULKAN=ON -DUSE_VULKAN_DISPLAY_KHR=ON -DPPSSPP_NO_X11=ON \
    -DUSING_X11_VULKAN=OFF -DUSE_WAYLAND_WSI=OFF -DUSE_SYSTEM_FFMPEG=OFF \
    -DUSE_SYSTEM_LIBPNG=OFF -DHEADLESS=OFF -DUNITTEST=OFF -DATLAS_TOOL=OFF \
    -DUSE_DISCORD=OFF -DUSE_MINIUPNPC=OFF
cmake --build build --target PPSSPPSDL -j "$jobs"
runtime=/out/runtime
install -d "$runtime/bin" "$runtime/licenses"
strip --strip-unneeded -o "$runtime/bin/PPSSPPSDL" build/PPSSPPSDL
chmod 755 "$runtime/bin/PPSSPPSDL"
cp -a build/assets "$runtime/"
ln -s ../assets "$runtime/bin/assets"
install -m755 /recipe/plumos-ppsspp-2.0-launch "$runtime/launch"
install -m644 ppsspp/LICENSE.TXT "$runtime/licenses/PPSSPP.txt"
install -m644 ppsspp/ext/ffmpeg/COPYING.LGPLv2.1 "$runtime/licenses/FFmpeg.txt"
install -m644 sdl/LICENSE.txt "$runtime/licenses/SDL3.txt"
install -m644 sdl_ttf/LICENSE.txt "$runtime/licenses/SDL3_ttf.txt"
for dependency in \
    libfontconfig.so.1:libfontconfig1 libharfbuzz.so.0:libharfbuzz0b \
    libfreetype.so.6:libfreetype6 libfribidi.so.0:libfribidi0 \
    libexpat.so.1:libexpat1 libgraphite2.so.3:libgraphite2-3 \
    libglib-2.0.so.0:libglib2.0-0 libpng16.so.16:libpng16-16 \
    libbrotlidec.so.1:libbrotli1 libbrotlicommon.so.1:libbrotli1 \
    libpcre2-8.so.0:libpcre2-8-0; do
    soname=${dependency%:*}
    package=${dependency#*:}
    install -Dm644 "/lib/aarch64-linux-gnu/$soname" "$runtime/lib/$soname"
    install -m644 "/usr/share/doc/$package/copyright" "$runtime/licenses/$package.txt"
done
printf '%s\n' "$revision" >"$runtime/SOURCE_COMMIT"
(cd "$runtime" && sha256sum bin/PPSSPPSDL launch lib/* >SHA256SUMS)
BUILD
