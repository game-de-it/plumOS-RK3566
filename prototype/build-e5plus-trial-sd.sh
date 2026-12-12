#!/bin/bash
# E5 Plus only. No physical device mounts, no access to the internal eMMC.
set -euo pipefail
if [ "$#" != 4 ]; then
    echo "Usage: $0 CAPTURED_E5P_BOOT_DIRECTORY RK3566_SYSTEM SPLASH_DIRECTORY OUTPUT.img" >&2
    exit 2
fi
prototype=$(cd "$(dirname "$0")" && pwd)
boot=$(cd "$1" && pwd)
system=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
splash=$(cd "$3" && pwd)
out=$(cd "$(dirname "$4")" && pwd)
name=$(basename "$4")
[[ "$name" = *.img && -s "$system" ]]
for f in "$4" "$4.gz" "$4.sha256"; do test ! -e "$f"; done
regulator=${PLUMOS_E5PLUS_CPU_REGULATOR:-stock}
variant=$(mktemp -d "$out/.e5plus.XXXXXXXX")
trap 'rm -rf "$variant"' EXIT
case "$regulator" in
    stock) ;;
    fan53555)
        docker run --rm --platform linux/arm64 --network none \
            -v "$boot:/e5:ro" -v "$prototype:/prototype:ro" -v "$variant:/variant" \
            -e PLUMOS_CPU_DTB_MODEL='GameMT E5 Plus' plumos-rk3566-uboot-tools:ec81d42 \
            sh /prototype/prepare-rgb30-cpu-dtb.sh /e5/rk3566-evb2-lp4x-v10-linux.dtb /variant/e5plus-fan53555.dtb
        ;;
    *) echo "Unsupported E5 Plus CPU regulator" >&2; exit 2 ;;
esac
docker run --rm -i -v "$variant:/variant:ro" --platform linux/arm64 --network none \
    -v "$boot:/e5:ro" -v "$system:/system:ro" -v "$prototype:/prototype:ro" \
    -v "$splash:/splash:ro" -v "$out:/out" plumos-rk3566-bubble-tools:ec81d42 \
    bash -s -- "$name" "$regulator" <<'BUILD'
set -euo pipefail
name=$1
work=$(mktemp -d)
cd "$work"
dtb=rk3566-evb2-lp4x-v10-linux.dtb
sha256sum -c - <<'SUMS'
2ff442ba224a53b009ca617c606e68c098e93b35c561ef580a50e17d5efba70d  /e5/KERNEL
2948f971855417351815df7499b4c7843060bd70a0d6bf1fd2df9d3d1c293e68  /e5/rk3566-evb2-lp4x-v10-linux.dtb
d19f445bd3bbd0e46052ae83a02df10330dbd69b805f8fd96d8d3870c361d953  /e5/boot-prefix.bin
SUMS
payload=usr/lib/plumos-353m
unsquashfs -cat /system "$payload/hardware/e5plus/4.19.219+/8733bs.ko" | cmp /e5/8733bs.ko -
# Repacking an older SYSTEM can retain unrotated binaries even after the
# frontend was rebuilt. Check the packaged files before making an E5P SD.
for item in bin/plumos-controller-ui bin/plumos-network-control bin/plumos-volume-keys \
    bin/retroarch bin/retroarch-vulkan picoarch/bin/picoarch lib/rgb10max3/libSDL2-2.0.so.0 \
    bin/plumos-standalone-launch bin/plumos-yabasanshiro-pirry-launch bin/plumos-pyxel-launch \
    emulator/standalone/drastic/runner emulator/standalone/ppsspp/bin/PPSSPPSDL \
    emulator/standalone/ppsspp-2.0/bin/PPSSPPSDL emulator/standalone/armsx2/armsx2-sdl \
    emulator/standalone/mupen64plus-gliden64/plumos-mupen64plus-gliden64-launch; do
    unsquashfs -cat /system "$payload/frontend/$item" >component
    grep -aqF 'GameMT E5 Plus' component || { echo "Missing E5 Plus support in $item" >&2; exit 1; }
done
cc -static -Os -s -Wall -Wextra -Werror /prototype/boot-splash.c -o boot-splash
mkdir -p flash/{extlinux,plumos-splash} storage
bash /prototype/seed/install-storage.sh "$work"
truncate -s 32M storage.fs
mkfs.ext4 -q -F -L STORAGE -U 886d8592-40ad-4e4c-b9c4-fad8076d367a \
    -O '^metadata_csum_seed,^orphan_file' -d storage storage.fs
e2fsck -fn storage.fs
cp /e5/KERNEL "/e5/$dtb" /prototype/boot-system/mount-storage.sh /prototype/seed/post-sysroot.sh flash/
cp boot-splash /splash/boot-splash.xrgb /prototype/boot-splash.sh flash/plumos-splash/
# Keep the E5P kernel arguments except for the common provisioning UUIDs.
sed -e 's/boot=UUID=1303-3016/boot=UUID=2211-3302/' \
    -e 's/disk=UUID=758c61fb-64c1-4ea6-9f67-9a7d54ee3d3e/disk=UUID=886d8592-40ad-4e4c-b9c4-fad8076d367a/' \
    /e5/extlinux.conf >flash/extlinux/extlinux.conf
grep -Fxq "  FDT /$dtb" flash/extlinux/extlinux.conf
case "$2" in
    stock) ;;
    fan53555)
        cp /variant/e5plus-fan53555.dtb flash/
        sed -i "s|^  FDT /$dtb$|  FDT /e5plus-fan53555.dtb|" flash/extlinux/extlinux.conf
        grep -Fxq '  FDT /e5plus-fan53555.dtb' flash/extlinux/extlinux.conf
        ;;
    *) exit 2 ;;
esac
grep -Fxq '  LINUX /KERNEL' flash/extlinux/extlinux.conf
grep -q 'boot=UUID=2211-3302 disk=UUID=886d8592-40ad-4e4c-b9c4-fad8076d367a .*fbcon=rotate:1' flash/extlinux/extlinux.conf
for f in KERNEL SYSTEM; do
    source=flash/KERNEL
    if [ "$f" = SYSTEM ]; then source=/system; fi
    echo "$(md5sum "$source" | cut -d' ' -f1)  target/$f" >"flash/$f.md5"
done
truncate -s 2G boot.fs
mkfs.vfat -F 32 -i 22113302 -n PLUMOSBOOT -h 32768 boot.fs
mcopy -i boot.fs -s flash/* ::/
mcopy -i boot.fs /system ::/SYSTEM
fsck.vfat -n boot.fs
truncate -s $((4294656 * 512)) sd
sfdisk sd <<'GPT'
label: gpt
unit: sectors

start=16384, size=8192, type=linux, name="uboot"
start=24576, size=8192, type=linux, name="trust"
start=32768, size=4194304, type=uefi, name="boot"
start=4227072, size=65536, type=linux, name="storage", uuid=b9ce4be6-d47b-4fc7-a099-ddf3bef5a7e7
GPT
dd if=/e5/boot-prefix.bin of=sd bs=512 skip=34 seek=34 conv=notrunc status=none
dd if=boot.fs of=sd bs=1M seek=16 conv=sparse,notrunc status=none
dd if=storage.fs of=sd bs=1M seek=2064 conv=notrunc status=none
sfdisk --verify sd
cmp -i 17408 -n 16759808 /e5/boot-prefix.bin sd
cmp -i 0:2164260864 -n 33554432 storage.fs sd
for f in KERNEL "$dtb" extlinux/extlinux.conf SYSTEM; do
    source=flash/$f
    if [ "$f" = SYSTEM ]; then source=/system; fi
    mcopy -i sd@@16777216 "::/$f" - | cmp "$source" -
done
if [ "$2" = fan53555 ]; then
    mcopy -i sd@@16777216 ::/e5plus-fan53555.dtb - | cmp flash/e5plus-fan53555.dtb -
fi
gzip -n -1 -c sd >sd.gz
gzip -dc sd.gz | cmp sd -
cp sd.gz "/out/$name.gz"
cp --sparse=always sd "/out/$name"
cd /out
sha256sum "$name" "$name.gz" >"$name.sha256"
BUILD
