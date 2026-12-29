#!/bin/bash
# Produce the complete component, including its private ABI and checksums.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
target=${1:?expected new music package directory}
base=plumos-rk3566-bubble-tools:ec81d42
if ! docker image inspect "$base" >/dev/null 2>&1; then
    git -C "${2:?expected upstream source tree}" show ec81d42c0c2c39e7a32973bfe4df9b3027512a5d:docker/bubble-tools/Dockerfile |
        docker build --platform linux/arm64 -t "$base" -
fi
image=plumos-rk3566-music:5.1.9
docker build --platform linux/arm64 -t "$image" - <"$src/Dockerfile"
mkdir "$target"
target=$(cd "$target" && pwd)
docker run --rm --platform linux/arm64 -v "$src:/src:ro" -v "$target:/out" "$image" bash /src/package.sh
