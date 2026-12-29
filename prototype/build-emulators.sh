#!/bin/bash
set -euo pipefail

if [ "$#" -ne 4 ]; then
    echo "Usage: $0 BUBBLE_GIT V90S_GIT JELOS_SYSTEM NEW_BUILD_DIRECTORY" >&2
    exit 2
fi
prototype=$(cd "$(dirname "$0")" && pwd)
bubble_git=$(cd "$1" && pwd)
v90s_git=$(cd "$2" && pwd)
stock=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
mkdir "$4"
work=$(cd "$4" && pwd)

"$prototype/emulators/prepare-bubble-source.sh" "$bubble_git" "$work/bubble"
mkdir "$work/v90s"
v90s_revision=bc49dafe782173f35ab557035fa96ba81564038d
git -C "$v90s_git" archive "$v90s_revision" docker | tar -xf - -C "$work/v90s"

cd "$work/bubble"
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(cat source-date-epoch)
export PLUMOS_BUBBLE_TOOLS_IMAGE=plumos-rk3566-bubble-tools:ec81d42
export PLUMOS_BUBBLE_DOCKER_IMAGE=plumos-rk3566-bubble-core-tools:ec81d42
export PLUMOS_BUBBLE_PICOARCH_TOOLS_IMAGE=plumos-rk3566-picoarch-tools:bc49dafe
if ! docker image inspect "$PLUMOS_BUBBLE_PICOARCH_TOOLS_IMAGE" >/dev/null 2>&1; then
    docker build --platform linux/arm64 -t "$PLUMOS_BUBBLE_PICOARCH_TOOLS_IMAGE" \
        -f "$work/v90s/docker/plumos-v90s-toolchain/Dockerfile" "$work/v90s"
fi
./scripts/build-bubble-retroarch.sh
./scripts/build-libretro-core-catalog-bubble.sh --filter "${PLUMOS_BUBBLE_CATALOG_FILTER:-all}"
./scripts/build-picoarch-bubble.sh
./scripts/build-pyxel-bubble.sh
./scripts/build-portmaster-bubble.sh
"$prototype/emulators/build-freej2me.sh" "$work/bubble"
"$prototype/emulators/stage-jelos-gpu.sh" "$stock" "$work/bubble/build/rg353m-jelos-gpu"
PLUMOS_BUBBLE_INCLUDE_CAPTURED_VENDOR_GPU=1 ./scripts/build-standalone-bubble.sh
"$prototype/emulators/assemble-runtime.sh" "$work/bubble" "$work/runtime"
"$prototype/emulators/build-ppsspp-2.0.sh" "$work/ppsspp-2.0"
mv "$work/ppsspp-2.0/runtime" "$work/runtime/emulator/standalone/ppsspp-2.0"
bash "$prototype/emulators/build-yabasanshiro-pirry.sh" "$work/runtime/emulator/standalone/yabasanshiro-pirry"
bash "$prototype/emulators/build-mame2010.sh" "$work/mame2010"
install -m644 "$work/mame2010/mame2010_libretro.so" "$work/runtime/cores/"
install -m644 "$work/mame2010/MAME2010-LICENSE" "$work/runtime/licenses/"
"$prototype/emulators/build-flycast2021.sh" "$work/flycast2021"
install -m644 "$work/flycast2021/flycast2021_libretro.so" "$work/runtime/cores/"
install -m644 "$work/flycast2021/Flycast2021-LICENSE" "$work/runtime/licenses/"
if [ "${PLUMOS_ENABLE_ARMSX2:-0}" = 1 ]; then
    bash "$prototype/emulators/build-armsx2.sh" "$work/runtime/emulator/standalone/armsx2"
fi
if [ "${PLUMOS_ENABLE_FLYCAST_MALISX2:-0}" = 1 ]; then
    bash "$prototype/emulators/build-flycast-malisx2.sh" "$work/bubble" "$work/vulkan"
    install -m644 "$work/vulkan/flycast_malisx2_libretro.so" "$work/runtime/cores/"
else
    bash "$prototype/emulators/build-flycast-malisx2.sh" "$work/bubble" "$work/vulkan" --retroarch-only
fi
install -m755 "$work/vulkan/retroarch-vulkan" "$work/runtime/bin/"
bash "$prototype/emulators/build-yabanjin.sh" "$work/yabanjin"
cp -R "$work/yabanjin/." "$work/runtime/"
python3 "$prototype/emulators/core-updates.py" stage "$work/runtime"
bash "$prototype/emulators/build-swanstation-malisx2.sh" "$work/swanstation"
install -m644 "$work/swanstation/swanstation_malisx2_libretro.so" "$work/runtime/cores/"
install -m644 "$work/swanstation/SwanStation-MaliSX2-LICENSE" "$work/runtime/licenses/"
bash "$prototype/emulators/build-n64-malisx2.sh" "$work/n64-malisx2"
install -m644 "$work/n64-malisx2/mupen64plus_next_malisx2_libretro.so" "$work/runtime/cores/"
install -m644 "$work/n64-malisx2/Mupen64Plus-Next-MaliSX2-LICENSE" "$work/runtime/licenses/"
bash "$prototype/emulators/build-parallel-n64-vulkan.sh" "$work/parallel-n64-vulkan"
install -m644 "$work/parallel-n64-vulkan/parallel_n64_malisx2_libretro.so" "$work/runtime/cores/"
install -m644 "$work/parallel-n64-vulkan/ParaLLEl-N64-Vulkan-LICENSE" "$work/runtime/licenses/"
bash "$prototype/emulators/build-ares-n64.sh" "$work/ares-n64"
install -m644 "$work/ares-n64/ares_n64_libretro.so" "$work/runtime/cores/"
install -m644 "$work/ares-n64/ares-N64-LICENSE" "$work/runtime/licenses/"
bash "$prototype/emulators/build-mupen64plus-gliden64.sh" \
    "$work/runtime/emulator/standalone/mupen64plus-gliden64"
display="$prototype/emulators/display"
private_display="$work/runtime/lib/rgb10max3"
"$display/build-rgb10max3-sdl.sh" "$work/bubble/build/downloads/SDL2-2.32.0.tar.gz" \
    "$work/bubble/display/plumos-rga" "$private_display/libSDL2-2.0.so.0"
bash "$display/build-panel-rga.sh" "$private_display"
install -m644 "$prototype/../docs/licenses/linux-rga-Apache-2.0.txt" "$work/runtime/licenses/"
(
    cd "$work/runtime"
    shasum -a 256 lib/rgb10max3/{libSDL2-2.0.so.0,librga.so.2} licenses/linux-rga-Apache-2.0.txt \
        >> components/pyxel/checksums.sha256
)
