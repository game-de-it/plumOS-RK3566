#!/bin/bash
# Build only the optional benchmark, never replace the retail Saturn profile.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "${1:?pass a dedicated build directory}"
out=$(cd "$1" && pwd)
revision=5729fa0eca35ebda42a36d1f48dbd29dd0fef9cb
if [ ! -e "$out/Ymir" ]; then
    git init -q "$out/Ymir"
    git -C "$out/Ymir" fetch --depth 1 https://github.com/ymir-emu/Ymir.git "$revision"
    git -C "$out/Ymir" checkout -q --detach FETCH_HEAD
fi
test "$(git -C "$out/Ymir" rev-parse HEAD)" = "$revision"
git -C "$out/Ymir" submodule update --init --recursive --depth 1
git -C "$out/Ymir" diff --quiet HEAD
curl -fsSL --retry 3 https://raw.githubusercontent.com/libretro/libretro-common/ae22debd425c33fe355ac2e51d9a140d7e8b3fa6/include/libretro.h -o "$out/libretro.h"
(cd "$out"; echo '469b0fbe2919ca9f5372b48a94ff8af51f70ee00c364798ec70670ecf6b7f9da  libretro.h' | shasum -a 256 -c -)
docker build --platform linux/arm64 -t plumos-ymir:trixie - <<'DOCKER'
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake ninja-build pkg-config git ca-certificates
DOCKER
docker run --rm --platform linux/arm64 --network none -v "$out:/bench" -v "$here:/src:ro" \
    plumos-ymir:trixie bash -ec '
cmake -S /src -B /bench -G Ninja -DCMAKE_BUILD_TYPE=Release -DYmir_ENABLE_IPO=OFF -DYmir_EXTRA_INLINING=ON -DYmir_DEV_BUILD=OFF
cmake --build /bench -j5
cd /bench
so=ymir_malisx2_libretro.so
nm -D "$so" | grep -w retro_run
max=$(readelf -V "$so" | sed -n "s/.*Name: GLIBC_\([0-9.]*\).*/\1/p" | sort -V | tail -1)
test -n "$max"
test "$(printf "%s\n" 2.36 "$max" | sort -V | tail -1)" = 2.36
sha256sum "$so"'
