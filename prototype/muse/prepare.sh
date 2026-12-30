#!/bin/bash
# Build from a clean, pinned archive. Never copy a device's data directory.
set -euo pipefail
cd "$(dirname "$0")"
dest=${1:?new absolute staging directory}
[[ "$dest" = /* && ! -e "$dest" ]]
. ./build-image.sh
if ! docker image inspect "$MUSE_BUILD_IMAGE" >/dev/null 2>&1; then
    git -C "${2:?upstream checkout}" show ec81d42c0c2c39e7a32973bfe4df9b3027512a5d:docker/bubble-tools/Dockerfile |
        docker build --platform linux/arm64 -t "$MUSE_BUILD_IMAGE" -
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sdk=${MUSE_SDK_CHECKOUT:-}
if [ -z "$sdk" ]; then
    sdk=$tmp/sdk
    git init -q "$sdk"
    git -C "$sdk" fetch --quiet --depth=1 https://github.com/meta/muse-gadget-sdk.git "$(cat SDK_REVISION)"
    git -C "$sdk" checkout -q --detach FETCH_HEAD
fi
python3 -B test_locales.py
sh package.sh "$sdk" "$dest"
# No developer installer or pip-generated host command in the system bundle.
rm -f "$dest/app/install.py"
rm -rf "$dest/lib/bin"
cp SDK_REVISION "$dest/app/"
docker run --rm --network=none --platform linux/arm64 \
    -v "$PWD:/src:ro" -v "$dest:/muse:ro" -w /muse/app \
    -e PLUMOS_ROOT=/tmp/frontend -e PLUMOS_MUSE_DATA=/tmp/data \
    -e PYTHONPATH=/muse/app:/muse/lib "$MUSE_BUILD_IMAGE" python3 -BP /src/test_app.py
