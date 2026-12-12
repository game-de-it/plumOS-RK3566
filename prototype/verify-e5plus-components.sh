#!/bin/sh
set -eu
component=$(mktemp)
trap 'rm -f "$component"' EXIT
# Repacking an older SYSTEM can retain unrotated binaries even after the
# frontend was rebuilt. Check the packaged files before making an E5P SD.
for item in bin/plumos-controller-ui bin/plumos-network-control bin/plumos-volume-keys \
    apps/nextcommander/bin/NextCommander apps/music-player/bin/plumos-music-player.bin bin/plumos-ggfe \
    bin/retroarch bin/retroarch-vulkan picoarch/bin/picoarch lib/rgb10max3/libSDL2-2.0.so.0 \
    bin/plumos-standalone-launch bin/plumos-yabasanshiro-pirry-launch bin/plumos-pyxel-launch \
    emulator/standalone/drastic/runner emulator/standalone/ppsspp/bin/PPSSPPSDL \
    emulator/standalone/ppsspp-2.0/bin/PPSSPPSDL emulator/standalone/armsx2/armsx2-sdl \
    emulator/standalone/mupen64plus-gliden64/plumos-mupen64plus-gliden64-launch; do
    unsquashfs -cat "$1" "usr/lib/plumos-353m/frontend/$item" >"$component"
    grep -aqF 'GameMT E5 Plus' "$component" || { echo "Missing E5 Plus support in $item" >&2; exit 1; }
done
