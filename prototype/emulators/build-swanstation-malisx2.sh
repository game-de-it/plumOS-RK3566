#!/bin/bash
set -euo pipefail

output=${1:?Output directory is required}
mkdir "$output"
output=$(cd "$output" && pwd)

docker run --rm -i --platform linux/arm64 -v "$output:/out" \
    plumos-rk3566-runtime-tools:ec81d42 bash -s <<'BUILD'
set -euo pipefail

source_url=https://github.com/libretro/swanstation.git
revision=631f0fb31b809e0f889d7c551fe695788e39c1d3
source=$(mktemp -d)
git init --quiet "$source"
git -C "$source" fetch --depth=1 "$source_url" "$revision"
git -C "$source" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$source" rev-parse HEAD)" = "$revision"

cmake -S "$source" -B /tmp/swanstation-build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_LIBRETRO_CORE=ON
cmake --build /tmp/swanstation-build --target swanstation_libretro --parallel 8 >/out/build.log 2>&1 || {
    tail -n 40 /out/build.log >&2
    exit 1
}
install -m644 /tmp/swanstation-build/swanstation_libretro.so /out/swanstation_malisx2_libretro.so
strip --strip-unneeded /out/swanstation_malisx2_libretro.so
{
    printf 'SwanStation source: %s\nRevision: %s\n' "$source_url" "$revision"
    for notice in LICENSE dep/openbios/LICENSE.txt dep/libchdr/LICENSE.txt dep/libchdr/deps/lzma-25.01/LICENSE dep/xxhash/LICENSE; do
        printf '\n%s\n\n' "$notice"
        cat "$source/$notice"
    done
} >/out/SwanStation-MaliSX2-LICENSE
(cd /out && sha256sum swanstation_malisx2_libretro.so SwanStation-MaliSX2-LICENSE > SHA256SUMS)
BUILD
