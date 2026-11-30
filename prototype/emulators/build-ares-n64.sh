#!/bin/bash
set -euo pipefail

output=${1:?Output directory is required}
mkdir "$output"
output=$(cd "$output" && pwd)
image=plumos-rk3566-bubble-tools:ec81d42

docker run --rm -i --platform linux/arm64 -v "$output:/out" "$image" bash -s <<'BUILD'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends python3-venv
python3 -m venv /tmp/cmake-env
/tmp/cmake-env/bin/pip -q install cmake==3.31.10

revision=920026ea1117bea52b0f6d616ebe28f9d79d7260
source=$(mktemp -d)
git init --quiet "$source"
git -C "$source" fetch --depth=1 https://github.com/altiereslima/Ares-n64-Libretro.git "$revision"
git -C "$source" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$source" rev-parse HEAD)" = "$revision"

cmake=/tmp/cmake-env/bin/cmake
"$cmake" -S "$source" -B /tmp/ares-build -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DARES_BUILD_LIBRETRO_N64=ON -DARES_BUILD_LOCAL=OFF -DARES_CORES=n64 \
    -DARES_ENABLE_CHD=OFF -DARES_UNITY_CORES=ON -DENABLE_IPO=OFF
"$cmake" --build /tmp/ares-build --target ares-n64-libretro --parallel 8 >/out/build.log 2>&1 || {
    tail -n 40 /out/build.log >&2
    exit 1
}
install -m644 /tmp/ares-build/libretro/ares_n64_libretro.so /out/
strip --strip-unneeded /out/ares_n64_libretro.so
for notice in LICENSE ares/n64/vulkan/parallel-rdp/LICENSE thirdparty/sljit/LICENSE; do
    printf '\n%s\n\n' "$notice"
    cat "$source/$notice"
done >/out/ares-N64-LICENSE
printf '%s\n' "$revision" >/out/SOURCE_COMMIT
(cd /out && sha256sum ares_n64_libretro.so ares-N64-LICENSE > SHA256SUMS)
BUILD
