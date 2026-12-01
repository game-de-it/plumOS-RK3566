#!/bin/bash
set -euo pipefail

if [ "$#" -lt 4 ] || [ "$#" -gt 5 ]; then
    echo "Usage: $0 STOCK_JELOS_IMG BUILT_SYSTEM BOOT_SPLASH_DIRECTORY OUTPUT.img [UBOOT.itb]" >&2
    exit 2
fi

prototype=$(cd "$(dirname "$0")" && pwd)
absolute_file() { printf '%s/%s\n' "$(cd "$(dirname "$1")" && pwd)" "$(basename "$1")"; }
source=$(absolute_file "$1")
system=$(absolute_file "$2")
splash=$(cd "$3" && pwd)
output=$(absolute_file "$4")
out_dir=$(dirname "$output")
name=$(basename "$output")
image=plumos-rk3566-bubble-tools:ec81d42
rgb30_regulator=${PLUMOS_RGB30_CPU_REGULATOR:-auto}
fit_mount=()
case "$rgb30_regulator" in
    auto)
        if [ "$#" -ne 5 ]; then
            echo "Auto mode requires the FIT from build-rk3566-uboot.sh as argument 5." >&2
            exit 2
        fi
        fit=$(absolute_file "$5")
        test -s "$fit"
        fit_mount=(-v "$fit:/uboot.itb:ro")
        ;;
    tcs452x|fan53555)
        test "$#" -eq 4
        ;;
    *) echo "Unknown RGB30 CPU regulator: $rgb30_regulator" >&2; exit 2 ;;
esac
test "$(shasum -a 256 "$source" | cut -d ' ' -f 1)" = 281bf1c1faf7f4c9d044f59677075fbb9af99d2a8d01f873c23c13587668c73f
test -f "$system"
for frame in boot-splash provision-start provision-error; do
    if [ ! -s "$splash/$frame.xrgb" ]; then
        echo "Missing boot or storage setup frame: $splash/$frame.xrgb" >&2
        exit 1
    fi
done
for file in "$output" "$output.partial" "$output.gz" "$output.gz.partial"; do test ! -e "$file"; done

docker run --rm -i --privileged --user 0 --platform linux/arm64 \
    -v "$source:/stock:ro" -v "$system:/system:ro" -v "$splash:/splash:ro" \
    ${fit_mount[@]+"${fit_mount[@]}"} \
    -v "$prototype:/prototype:ro" -v "$out_dir:/output" "$image" bash -s -- "$name" "$rgb30_regulator" <<'BUILD'
set -euo pipefail
image=/output/$1
rgb30_regulator=$2
partial=$image.partial
work=$(mktemp -d)
loop=
mkdir "$work/flash" "$work/storage"
cleanup() {
    umount "$work/storage" 2>/dev/null || :
    umount "$work/flash" 2>/dev/null || :
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
}
trap cleanup EXIT

if ! command -v dtc >/dev/null; then
    apt-get update
    apt-get install -y --no-install-recommends device-tree-compiler
fi

cc -static -Os -s -Wall -Wextra -Werror /prototype/boot-splash.c -o "$work/boot-splash"
sh /prototype/prepare-rg-arc-dtb.sh "$work/rk3566-rg-arc-linux.dtb"
unsquashfs -cat /system usr/lib/plumos-353m/native-system
unsquashfs -cat /system usr/lib/plumos-353m/frontend-source
unsquashfs -cat /system usr/lib/plumos-353m/start-frontend >/dev/null
unsquashfs -cat /system usr/lib/plumos-353m/adbd >/dev/null
for component in retroarch libretro-cores picoarch standalone pyxel portmaster freej2me-plus \
    nextcommander music-player; do
    unsquashfs -cat /system "usr/lib/plumos-353m/frontend/components/$component/manifest.json" >/dev/null
done
cp --sparse=always /stock "$partial"
loop=$(losetup --find --show --partscan "$partial")
for number in 3 4; do
    device=$(cat "/sys/class/block/${loop##*/}p$number/dev")
    mknod "$work/p$number" b "${device%:*}" "${device#*:}"
done
test "$(blkid -s UUID -o value "$work/p3")" = 2211-3302
test "$(blkid -s UUID -o value "$work/p4")" = 886d8592-40ad-4e4c-b9c4-fad8076d367a
mount "$work/p3" "$work/flash"
mount "$work/p4" "$work/storage"
(
    cd "$work/flash"
    sha256sum KERNEL KERNEL.md5 extlinux/extlinux.conf rk3566-*.dtb > "$work/boot.sha256"
    cp /system SYSTEM
    printf '%s  target/SYSTEM\n' "$(md5sum SYSTEM | cut -d ' ' -f 1)" > SYSTEM.md5
    cp /prototype/boot-system/mount-storage.sh .
    mkdir plumos-splash
    cp "$work/boot-splash" /splash/boot-splash.xrgb /prototype/boot-splash.sh plumos-splash/
    cp /prototype/seed/post-sysroot.sh .
    cmp "$work/boot-splash" plumos-splash/boot-splash
    cmp /splash/boot-splash.xrgb plumos-splash/boot-splash.xrgb
    sha256sum -c "$work/boot.sha256"
    if [ "$rgb30_regulator" = auto ]; then
        /prototype/prepare-rgb30-cpu-dtb.sh rk3566-rgb30-linux.dtb rk3566-rgb30r2-linux.dtb
    elif [ "$rgb30_regulator" = fan53555 ]; then
        mkdir plumos-board
        cp rk3566-rgb30-linux.dtb plumos-board/rk3566-rgb30-tcs452x.dtb
        /prototype/prepare-rgb30-cpu-dtb.sh plumos-board/rk3566-rgb30-tcs452x.dtb rk3566-rgb30-linux.dtb
        sed 's|  rk3566-rgb30-linux.dtb$|  plumos-board/rk3566-rgb30-tcs452x.dtb|' "$work/boot.sha256" | sha256sum -c -
    fi
    install -m 644 "$work/rk3566-rg-arc-linux.dtb" .
    cmp /system SYSTEM
    # Replacing the FAT file can leave original SYSTEM bytes in unused clusters.
    free_kib=$(df -Pk . | awk 'NR==2 {print $4}')
    dd if=/dev/zero of=free-space.tmp bs=1024 count="$((free_kib - 64))" status=none
    rm free-space.tmp
)

base="$work/storage/plumos-rk3566"
mkdir -p "$base/system" "$base/provision"
install -m 755 /prototype/boot-system/boot-system "$base/system/"
install -m 755 /prototype/seed/{provision-storage,start-storage} "$work/boot-splash" /usr/sbin/sfdisk "$base/provision/"
mkdir "$base/provision/lib"
for library in libfdisk.so.1 libsmartcols.so.1 libtinfo.so.6 libreadline.so.8 libuuid.so.1 libblkid.so.1; do
    cp -L "/lib/aarch64-linux-gnu/$library" "$base/provision/lib/$library"
done
mkdir "$base/provision/licenses"
for package in fdisk libfdisk1 libsmartcols1 libtinfo6 libreadline8 libuuid1 libblkid1; do
    cp -L "/usr/share/doc/$package/copyright" "$base/provision/licenses/$package.copyright"
done
install -m 644 /splash/provision-{start,error}.xrgb "$base/provision/"
printf '%s\n' 'plumOS-RK3566 storage v1' > "$base/provision/seed"
# JELOS's first-boot resize would otherwise claim all of the SD for p4.
test -f "$work/storage/.please_resize_me"
rm "$work/storage/.please_resize_me"
sync
umount "$work/storage"
umount "$work/flash"
e2fsck -fn "$work/p4"
fsck.vfat -n "$work/p3"
losetup -d "$loop"
loop=

python3 - "$partial" "$rgb30_regulator" "$work" <<'PY'
from pathlib import Path
import struct
import subprocess
import sys

sector = 512
boot_end = 16 * 1024 * 1024
with open('/stock', 'rb') as original, Path(sys.argv[1]).open('r+b') as candidate:
    original.seek(sector)
    header = original.read(sector)
    entries, _, entry_size = struct.unpack_from('<QII', header, 72)
    original.seek(entries * sector)
    uboot_partition = original.read(entry_size)
    resource_partition = original.read(entry_size)
    resource_first, resource_last = struct.unpack_from('<QQ', resource_partition, 32)
    assert (resource_first, resource_last) == (24576, 32767)
    assert resource_partition[56:].decode('utf-16le').rstrip('\0') == 'resource'
    resource_offset = resource_first * sector
    resource_size = (resource_last - resource_first + 1) * sector
    if sys.argv[2] == 'auto':
        fit = Path('/uboot.itb').read_bytes()
        first, last = struct.unpack_from('<QQ', uboot_partition, 32)
        assert (first, last) == (16384, 24575)
        assert uboot_partition[56:].decode('utf-16le').rstrip('\0') == 'uboot'
        assert fit.startswith(bytes.fromhex('d00dfeed'))
        assert b'rk3566-rgb30r2-linux.dtb\0' in fit
        offset, length = first * sector, (last - first + 1) * sector
        assert 0 < len(fit) <= length
        candidate.seek(offset)
        replacement = fit.ljust(length, b'\0')
        candidate.write(replacement)
        candidate.seek(0)
        original.seek(0)
        assert original.read(offset) == candidate.read(offset)
        assert candidate.read(length) == replacement
        original.seek(offset + length)
        assert original.read(boot_end - offset - length) == candidate.read(boot_end - offset - length)
    else:
        assert original.read(boot_end) == candidate.read(boot_end)

    stock_resource = Path(sys.argv[3]) / 'resource.stock'
    prepared_resource = Path(sys.argv[3]) / 'resource.arc'
    original.seek(resource_offset)
    stock_resource.write_bytes(original.read(resource_size))
    subprocess.run([sys.executable, '/prototype/append-rk3566-resource-dtb.py', str(stock_resource),
                    str(Path(sys.argv[3]) / 'rk3566-rg-arc-linux.dtb'),
                    'rk3566-rg-arc-linux#_saradc_ch1=183.dtb', str(prepared_resource)], check=True)
    candidate.seek(resource_offset)
    resource = prepared_resource.read_bytes()
    assert len(resource) == resource_size
    candidate.write(resource)
    candidate.seek(resource_offset)
    assert candidate.read(resource_size) == resource

    backup = struct.unpack_from('<Q', header, 32)[0]
    for file in (original, candidate):
        file.seek((backup - 32) * sector)
    assert original.read() == candidate.read()
PY
sfdisk --verify "$partial"
mv -T "$partial" "$image"
gzip -n -1 -c "$image" > "$image.gz.partial"
gzip -t "$image.gz.partial"
mv -T "$image.gz.partial" "$image.gz"
(cd /output && sha256sum "$1" "$1.gz" > "$1.sha256")
BUILD
