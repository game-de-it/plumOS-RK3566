#!/bin/bash
set -euo pipefail

frontend=$1
if [ -f "$frontend/emulator/standalone/ppsspp/vulkan/malisx2_icd.json" ] ||
   [ -x "$frontend/bin/retroarch-vulkan" ]; then
    source=$(cd "$(dirname "$0")" && pwd)
    install -d "$frontend/frontend/lib"
    cc -O2 -fPIC -Wall -Wextra -Werror -shared -Wl,-z,relro,-z,now \
        $(pkg-config --cflags libdrm) "$source/malisx2-legacy-kms.c" \
        $(pkg-config --libs libdrm) -ldl -o "$frontend/frontend/lib/libplumos-malisx2-legacy-kms.so"
fi
