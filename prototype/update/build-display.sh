#!/bin/bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
out=$(cd "$1" && pwd)
docker run --rm --network none --platform linux/arm64 -v "$src:/src:ro" -v "$out:/out" \
  plumos-rk3566-bubble-tools:ec81d42 sh -ec '
  cc -Wall -Wextra -Werror -static -Os -s /src/progress.c $(pkg-config --cflags --static --libs libdrm) -o /out/plumos-update-display'
