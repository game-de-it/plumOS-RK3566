#!/bin/sh
# Build only the plumOS app, never package a paired device directory.
set -eu
cd "$(dirname "$0")"
: "$1" "$2"  # local SDK checkout and new output directory, absolute paths
sdk=$(cat SDK_REVISION)
test "$(git -C "$1" rev-parse HEAD)" = "$sdk"
mkdir "$2"
mkdir "$2/app" "$2/lib"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
. ./build-image.sh
if [ -n "${MUSE_FFMPEG_PREFIX:-}" ]; then
    ff=$MUSE_FFMPEG_PREFIX
else
    ff="$tmp/ff"
    docker run --rm --platform linux/arm64 -v "$PWD:/src:ro" -v "$tmp:/out" "$MUSE_BUILD_IMAGE" sh /src/build-ffmpeg.sh
fi
sh build.sh "$ff" "$2/app"
docker run --rm --platform linux/arm64 -v "$2/lib:/out" "$MUSE_BUILD_IMAGE" \
  python3 -m pip install --disable-pip-version-check --no-compile --only-binary=:all: \
    --target=/out pyOpenSSL==26.5.1 typing_extensions==4.15.0 cryptography==51.0.1 websockets==17.4 certifi==2026.11.20 cffi==2.1.1 pycparser==3.12
git -C "$1" archive "$sdk:linux/src" musegadget > "$tmp/sdk.tar"
tar xf "$tmp/sdk.tar" -C "$2/lib"
