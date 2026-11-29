#!/bin/bash
set -euo pipefail

destination=${1:?Output directory is required}
mkdir "$destination"
destination=$(cd "$destination" && pwd)

docker run --rm -i --platform linux/arm64 -v "$destination:/out" \
    debian:bookworm-slim bash -s <<'BUILD'
set -euo pipefail
tag=nightly-20261128
revision=c727c2d13c973a8144cf5abfb553b060d0c90d01
artifact=ARMSX2-$tag-${revision:0:10}-Linux-arm64-SDL-handheld.tar.zst
sha256=9405590230f01139afca1f62481402554e193e81df348e1a2d41cddb1b23f73d
upstream=https://github.com/ARMSX2/ARMSX2
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
apt-get update -qq
apt-get install -y --no-install-recommends binutils ca-certificates curl \
    libcurl4 libdbus-1-3 libstdc++6 libudev1 zstd
curl -fsSL --retry 3 "$upstream/releases/download/$tag/$artifact" -o "$work/$artifact"
printf '%s  %s\n' "$sha256" "$work/$artifact" | sha256sum -c -
tar --zstd -xf "$work/$artifact" -C "$work"
bundle="$work/armsx2-linux-arm64-sdl-sha[${revision:0:10}]"
install -m755 "$bundle/armsx2-sdl" /out/
strip --strip-unneeded /out/armsx2-sdl
cp -a "$bundle/resources" /out/
install -d /out/licenses
curl -fsSL --retry 3 "https://raw.githubusercontent.com/ARMSX2/ARMSX2/$revision/COPYING.GPLv3" \
    -o /out/licenses/COPYING.GPLv3
printf '%s\n' "$revision" > /out/SOURCE_COMMIT
printf '%s\n' "$upstream/tree/$revision" \
    "$upstream/blob/$revision/.github/workflows/linux_build_sdl.yml" \
    "$upstream/releases/download/$tag/$artifact" "$sha256" > /out/licenses/SOURCE.txt
/out/armsx2-sdl --version
BUILD
