#!/bin/bash
set -euo pipefail

destination=${1:?Output directory is required}
mkdir -p "$(dirname "$destination")"
mkdir "$destination"
destination=$(cd "$destination" && pwd)
source_dir=$(cd "$(dirname "$0")" && pwd)

docker run --rm -i --platform linux/arm64 -v "$destination:/out" \
    -v "$source_dir/plumos-mupen64plus-gliden64-launch:/launcher:ro" \
    plumos-rk3566-runtime-tools:ec81d42 bash -s <<'BUILD'
set -euo pipefail
work=$(mktemp -d)
cd "$work"
mkdir -p /out/licenses
flags='-O3 -march=armv8-a+crc -mtune=cortex-a55'
export CFLAGS="$flags" CXXFLAGS="$flags"
while read -r component url revision; do
    git init -q "$component"
    git -C "$component" fetch --depth 1 "$url" "$revision"
    git -C "$component" checkout -q --detach FETCH_HEAD
    test "$(git -C "$component" rev-parse HEAD)" = "$revision"
    printf '%s %s %s\n' "$component" "$revision" "$url" >> /out/licenses/SOURCE.txt
    case "$component" in
        GLideN64)
            git -C "$component" submodule update --init --depth 1
            cmake -S "$component/src" -B gliden64 -G Ninja -DCMAKE_BUILD_TYPE=Release \
                -DEGL=ON -DMESA=ON -DNOHQ=ON -DCRC_ARMV8=ON -DNEON_OPT=ON \
                -DMUPENPLUSAPI=ON -DCMAKE_CXX_FLAGS="$flags"
            cmake --build gliden64 -j8
            install -m755 gliden64/plugin/Release/mupen64plus-video-GLideN64.so /out/
            install -m644 "$component/ini/GLideN64.custom.ini" /out/
            cp -a "$component/LICENSE" /out/licenses/GLideN64.txt
            ;;
        *)
            make -C "$component/projects/unix" -j8 APIDIR="$work/mupen64plus-core/src/api" \
                USE_GLES=1 VULKAN=0 NEW_DYNAREC=1 ACCURATE_FPU=1 V=0 NETPLAY=0 \
                NO_SPEEX=1 OPTFLAGS="$flags" all
            cp -a "$component/LICENSES" "/out/licenses/$component.txt"
            case "$component" in
                mupen64plus-core)
                    install -m755 "$component/projects/unix/libmupen64plus.so.2.0.0" /out/
                    install -m644 "$component"/data/* /out/
                    ;;
                mupen64plus-ui-console)
                    install -m755 "$component/projects/unix/mupen64plus" /out/
                    ;;
                mupen64plus-input-sdl)
                    install -m755 "$component/projects/unix/$component.so" /out/
                    install -m644 "$component/data/InputAutoCfg.ini" /out/
                    ;;
                *)
                    install -m755 "$component/projects/unix/$component.so" /out/
                    ;;
            esac
            ;;
    esac
done <<'SOURCES'
mupen64plus-core https://github.com/mupen64plus/mupen64plus-core.git daae68e2cc871cef4ac76e162c173894d052a28d
mupen64plus-rsp-hle https://github.com/mupen64plus/mupen64plus-rsp-hle.git 4cdc3051efbae9cd615f5fea37c62e5ab15a1ded
mupen64plus-audio-sdl https://github.com/mupen64plus/mupen64plus-audio-sdl.git 9fbc24c809021aabe2368d347e8192ec0f6cea6f
mupen64plus-input-sdl https://github.com/mupen64plus/mupen64plus-input-sdl.git 842c39e89749aa3a8d02202b2afddd20b29cdfdb
mupen64plus-ui-console https://github.com/mupen64plus/mupen64plus-ui-console.git c8ac4862a019d7885b24927d9b4db5dd3e42a528
GLideN64 https://github.com/gonetz/GLideN64.git a04081ad6a966a9413bea63a55f502e0dc98bb18
SOURCES
strip --strip-unneeded /out/mupen64plus /out/*.so*
install -m755 /launcher /out/plumos-mupen64plus-gliden64-launch
BUILD
