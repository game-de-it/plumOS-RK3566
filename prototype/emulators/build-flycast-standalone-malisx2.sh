#!/bin/bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi
mkdir "$1"
output=$(cd "$1" && pwd)
image=plumos-rk3566-bubble-tools:ec81d42
prototype=$(cd "$(dirname "$0")/.." && pwd)

docker run --rm -i --platform linux/arm64 \
    -v "$output:/out" -v "$prototype/patches:/patches:ro" \
    -v "$prototype/emulators/flycast-malisx2:/presets:ro" "$image" bash -s <<'BUILD'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends libsdl2-dev libcurl4-openssl-dev libzip-dev

revision=12a7f18b81c0c7dc2e52c29b6615c7fe0d496ee5
source=$(mktemp -d)
git init --quiet "$source"
git -C "$source" remote add origin https://github.com/flyinghead/flycast.git
git -C "$source" fetch --depth=1 origin "$revision"
git -C "$source" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$source" rev-parse HEAD)" = "$revision"
cd "$source"
git -c submodule.core/deps/freetype.url=https://github.com/freetype/freetype.git \
    submodule update --init --depth 1 --recursive --jobs 6 \
    core/deps/asio core/deps/DreamPicoPort-API core/deps/freetype \
    core/deps/glslang core/deps/libchdr core/deps/libjuice core/deps/rcheevos \
    core/deps/tinygettext core/deps/Vulkan-Headers core/deps/VulkanMemoryAllocator \
    core/deps/websocketpp core/deps/xbyak

git apply /patches/rk3566-flycast-standalone-audio.patch
git apply /patches/rk3566-flycast-standalone-aica-active-channels.patch
git apply /patches/rk3566-flycast-standalone-spirv-cache.patch
git apply /patches/rk3566-flycast-standalone-pipeline-seed.patch
printf '%s  %s\n' 965c1aa3f4cf816282dbfda4c2d0466a8fe70c3b48bc9386be7c06cb922ead8a \
    /presets/rg353m-spirv-seed.cache | sha256sum -c
printf '%s  %s\n' 3a41e21730069964c548fb9c5cd3b48ef81e12e88a4317667c1fb621b6e7e8f7 \
    /presets/rg353m-malisx2-pipeline.cache | sha256sum -c
python3 - <<'PY_SEED'
from pathlib import Path

for filename, declaration, include in (
    ("rg353m-spirv-seed.cache", "PlumosSpirvSeed", "plumos-spirv-seed.inc"),
    ("rg353m-malisx2-pipeline.cache", "PlumosPipelineSeed", "plumos-pipeline-seed.inc"),
):
    blob = Path("/presets", filename).read_bytes()
    rows = []
    for offset in range(0, len(blob), 16):
        rows.append("    " + ", ".join(f"0x{byte:02x}" for byte in blob[offset:offset + 16]) + ",")
    Path("core/rend/vulkan", include).write_text(
        f"static constexpr unsigned char {declaration}[] = {{\n" + "\n".join(rows) + "\n};\n"
    )
PY_SEED


cmake -S "$source" -B /tmp/flycast -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DUSE_VULKAN=ON -DUSE_OPENGL=OFF -DUSE_HOST_SDL=ON -DUSE_LUA=OFF -DUSE_BREAKPAD=OFF \
    -DUSE_ALSA=OFF -DUSE_PULSEAUDIO=OFF -DUSE_LIBAO=OFF \
    -DCMAKE_C_FLAGS=-mcpu=cortex-a55 -DCMAKE_CXX_FLAGS=-mcpu=cortex-a55
cmake --build /tmp/flycast --parallel 6

install -m755 /tmp/flycast/flycast /out/flycast
strip /out/flycast
install -Dm644 /usr/lib/aarch64-linux-gnu/libzip.so.4 /out/lib/libzip.so.4
install -Dm644 /usr/share/doc/libzip4/copyright /out/licenses/libzip-copyright
install -m644 LICENSE /out/licenses/Flycast-LICENSE
install -Dm644 /presets/rg353m-crazy-taxi-jp.cfg /out/presets/rg353m-crazy-taxi-jp.cfg
(cd /out && sha256sum flycast lib/libzip.so.4 presets/rg353m-crazy-taxi-jp.cfg > SHA256SUMS)
BUILD
