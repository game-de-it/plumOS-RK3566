#!/bin/bash
# Prepare the pinned frontend sources for the common RK3566 runtime.
set -euo pipefail

prototype=$(cd "$(dirname "$0")" && pwd)
source=$1
patch -d "$source" -p1 < "$prototype/patches/rg353m-start-menu.patch"
patch -d "$source" -p1 < "$prototype/patches/rg353m-start-helpers.patch"
patch -d "$source" -p1 < "$prototype/patches/rg353m-audio.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-rgb10max3-panel.patch"
patch -d "$source" -p1 < "$prototype/patches/rg353m-power-overlay-drm.patch"
patch -d "$source" -p1 < "$prototype/patches/rg353m-power-overlay-input.patch"
patch -d "$source" -p1 < "$prototype/patches/rg353m-brightness-keys.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-volume-input.patch"
python3 "$prototype/emulators/enable-frontend-builtins.py" "$source/src/frontend"
python3 "$prototype/brand-rk3566-frontend.py" "$source"
patch -d "$source" -p1 < "$prototype/patches/rk3566-square-layout.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-gallery-layout.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-settings-footer-fit.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-fe-scroll.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-fe-core-labels.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-n64-standalone-cpu.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-psp-eboot-title.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-fe-background-artwork.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-fe-scan-io.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-core-menu-marquee.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-performance-launch.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-rgb20pro-fe-scale.patch"
patch -d "$source" -p1 < "$prototype/patches/rgb20pro-undervolt.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-dual-audio.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-backup.patch"
cp "$prototype/plumos_top_visibility.h" "$source/src/frontend/"
patch -d "$source" -p1 < "$prototype/patches/rk3566-top-visibility.patch"
patch -d "$source" -p1 < "$prototype/patches/rk3566-online-update.patch"
