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
gkd_mount=()
gkd_bundle=${PLUMOS_GKD_BOOT_BUNDLE:-}
gkd_prefix=${PLUMOS_GKD_BOOT_PREFIX:-}
rgb20pro_mount=()
rgb20pro=${PLUMOS_RGB20PRO_BOOT_DIRECTORY:-}
rn_prefix=${PLUMOS_RGB20PRO_RN_BOOT_PREFIX:-}
select_spl=${PLUMOS_RK3566_SD_SPL:-}
case "$rgb30_regulator" in
    auto)
        if [ "$#" -ne 5 ]; then
            echo "Auto mode requires the FIT from build-rk3566-uboot.sh as argument 5." >&2
            exit 2
        fi
        fit=$(absolute_file "$5")
        test -s "$fit"
        fit_mount=(-v "$fit:/uboot.itb:ro")
        if grep -aFq 'GKD Bubble: booting the vendor kernel and DTB' "$fit"; then
            echo 'Rebuild the JELOS FIT with the current build-rk3566-uboot.sh.' >&2
            exit 2
        fi
        ;;
    tcs452x|fan53555)
        test "$#" -eq 4
        ;;
    *) echo "Unknown RGB30 CPU regulator: $rgb30_regulator" >&2; exit 2 ;;
esac
if [ -n "$gkd_bundle$gkd_prefix" ]; then
    if [ -z "$gkd_bundle" ] || [ -z "$gkd_prefix" ]; then
        echo 'Set both PLUMOS_GKD_BOOT_BUNDLE and PLUMOS_GKD_BOOT_PREFIX to include GKD Bubble.' >&2
        exit 2
    fi
    test "$rgb30_regulator" = auto
    gkd_bundle=$(absolute_file "$gkd_bundle")
    gkd_prefix=$(absolute_file "$gkd_prefix")
    test -s "$gkd_bundle"
    test -s "$gkd_prefix"
    gkd_mount=(-v "$gkd_bundle:/gkd-boot.tar:ro" -v "$gkd_prefix:/gkd-prefix.bin:ro")
fi
if [ -n "$rgb20pro$rn_prefix$select_spl" ]; then
    if [ -z "$rgb20pro" ] || [ -z "$rn_prefix" ] || [ -z "$select_spl" ]; then
        echo 'Set the RGB20 Pro boot directory, RN boot prefix, and shared SD SPL together.' >&2
        exit 2
    fi
    if [ "$rgb30_regulator" != auto ] || ! grep -aFq 'plumOS: skipping RN extlinux in JELOS U-Boot' "$fit"; then
        echo 'RGB20 Pro requires the common FIT from the current build-rk3566-uboot.sh.' >&2
        exit 2
    fi
    rgb20pro=$(cd "$rgb20pro" && pwd)
    rn_prefix=$(absolute_file "$rn_prefix")
    select_spl=$(absolute_file "$select_spl")
    rgb20pro_mount=(
        -v "$rgb20pro/KERNEL:/rgb20pro-Image:ro"
        -v "$rgb20pro/rk3566-powkiddy-rgb20-pro.dtb:/rgb20pro.dtb:ro"
        -v "$rgb20pro/modules-6.11.4:/rgb20pro-modules:ro"
        -v "$rn_prefix:/rgb20pro-prefix.bin:ro"
        -v "$select_spl:/select-spl.bin:ro"
    )
    test -s "$rgb20pro/KERNEL"
    test -s "$rgb20pro/rk3566-powkiddy-rgb20-pro.dtb"
    test -s "$rgb20pro/modules-6.11.4/SHA256SUMS"
    test -s "$rn_prefix"
    test -s "$select_spl"
fi
e5_mount=()
if [ -n "${PLUMOS_E5PLUS_BOOT:-}" ]; then
    test -n "$select_spl" && test -n "$gkd_bundle" || {
        echo 'E5 Plus requires the shared GKD and RGB20 Pro SD inputs.' >&2
        exit 2
    }
    e5=$(cd "$PLUMOS_E5PLUS_BOOT" && pwd)
    for file in KERNEL rk3566-evb2-lp4x-v10-linux.dtb 8733bs.ko; do
        test -s "$e5/$file"
        e5_mount+=(-v "$e5/$file:/e5/$file:ro")
    done
    grep -aFq 'plumOS: E5 Plus SD boot' "$fit" || {
        echo 'Rebuild the shared JELOS FIT with E5 Plus support.' >&2
        exit 2
    }
fi
test "$(shasum -a 256 "$source" | cut -d ' ' -f 1)" = 281bf1c1faf7f4c9d044f59677075fbb9af99d2a8d01f873c23c13587668c73f
test -f "$system"
mini=${PLUMOS_GKD_MINI_PLUS_BOOT:-}
if [ -n "$mini" ]; then
    test -n "$gkd_bundle" && test -n "$select_spl" || {
        echo 'mini PLUS requires the shared SPL and GKD Bubble inputs.' >&2
        exit 2
    }
    mini=$(cd "$mini" && pwd)
    for file in mini-release-prefix.bin mini-boot-live.tar mini-runtime.tar initrd-wifi-adb.gz; do
        test -s "$mini/$file"
        gkd_mount+=(-v "$mini/$file:/mini/$file:ro")
    done
fi
if [ "${PLUMOS_MINI_PROBE:-0}" = 1 ]; then
    test -n "$mini" && grep -aFq 'plumOS:mini-plus-probe:v1' "$select_spl" || exit 2
    case "$name" in *mini-PLUS-probe.img) ;; *) echo 'Use a mini-PLUS-probe.img suffix for this diagnostic SD.' >&2; exit 2;; esac
elif [ -n "$select_spl" ] && grep -aFq 'plumOS:mini-plus-probe:v1' "$select_spl"; then
    echo 'Diagnostic SPL refused for a normal SD.' >&2
    exit 2
fi
if [ -n "$select_spl" ]; then
    if grep -aEq 'plumOS SPL: (mini PLUS|JELOS) FIT at 6 MiB' "$select_spl"; then
        test -n "$mini" || { echo 'Missing mini PLUS boot inputs' >&2; exit 2; }
    elif [ -n "$mini" ]; then
        echo 'The supplied SPL cannot select mini PLUS' >&2
        exit 2
    fi
fi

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
    ${gkd_mount[@]+"${gkd_mount[@]}"} \
    ${rgb20pro_mount[@]+"${rgb20pro_mount[@]}"} \
    ${e5_mount[@]+"${e5_mount[@]}"} \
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
if [ -f /gkd-boot.tar ]; then
    if ! command -v cpio >/dev/null; then
        apt-get update -qq
        apt-get install -y --no-install-recommends cpio
    fi
    if ! command -v mkimage >/dev/null; then
        apt-get update -qq
        apt-get install -y --no-install-recommends u-boot-tools
    fi
    bash /prototype/stage-gkd-bubble-boot.sh /gkd-boot.tar "$work/plumos-gkd"
fi
if [ -f /mini/mini-release-prefix.bin ]; then
    bash /prototype/stage-gkd-mini-plus-boot.sh /mini "$work/mini"
fi
system=/system
if [ -f /rgb20pro-Image ]; then
    printf '%s\n' \
        '9c0110ec74b31a1963e9b8fad30c3e6e580538d4c98aeedce16ca0cc586c082d  /rgb20pro-Image' \
        '76be97feadbf9a8b6d6fb27aee1db78c393842af00cefac6ed38eead320d93a9  /rgb20pro.dtb' \
        '01e3eb732d477daab077ddb17c193298ef47f0fb59aff0a0c0692afe7662665a  /rgb20pro-prefix.bin' |
        sha256sum -c -
    test "$(fdtget -t s /rgb20pro.dtb / compatible)" = 'powkiddy,rgb20-pro rockchip,rk3566'
    if ! command -v modinfo >/dev/null; then
        apt-get update -qq
        apt-get install -y -qq --no-install-recommends kmod
    fi
    system=$work/SYSTEM
    bash /prototype/stage-rgb20pro-system.sh /system /rgb20pro-modules "$system"
fi

cc -static -Os -s -Wall -Wextra -Werror /prototype/boot-splash.c -o "$work/boot-splash"
sh /prototype/prepare-rg-arc-dtb.sh "$work/rk3566-rg-arc-linux.dtb"
unsquashfs -cat "$system" usr/lib/plumos-353m/native-system
unsquashfs -cat "$system" usr/lib/plumos-353m/frontend-source
unsquashfs -cat "$system" usr/lib/plumos-353m/start-frontend >/dev/null
unsquashfs -cat "$system" usr/lib/plumos-353m/adbd >/dev/null
for component in retroarch libretro-cores picoarch standalone pyxel portmaster freej2me-plus \
    nextcommander music-player muse; do
    unsquashfs -cat "$system" "usr/lib/plumos-353m/frontend/components/$component/manifest.json" >/dev/null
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
    cp "$system" SYSTEM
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
    if [ -f /e5/KERNEL ]; then
        sha256sum -c - <<'SUMS'
2ff442ba224a53b009ca617c606e68c098e93b35c561ef580a50e17d5efba70d  /e5/KERNEL
2948f971855417351815df7499b4c7843060bd70a0d6bf1fd2df9d3d1c293e68  /e5/rk3566-evb2-lp4x-v10-linux.dtb
SUMS
        payload=usr/lib/plumos-353m
        unsquashfs -cat "$system" "$payload/hardware/e5plus/4.19.219+/8733bs.ko" | cmp /e5/8733bs.ko -
        unsquashfs -cat "$system" "$payload/frontend/bin/plumos-standalone-launch" >"$work/launcher"
        grep -Fq '.plumos-e5plus-ui' "$work/launcher"
        sh /prototype/verify-e5plus-components.sh "$system"
        mkdir plumos-e5plus
        cp /e5/KERNEL plumos-e5plus/KERNEL
        cp /e5/rk3566-evb2-lp4x-v10-linux.dtb plumos-e5plus/rk3566-e5plus-linux.dtb
        PLUMOS_CPU_DTB_MODEL='GameMT E5 Plus' sh /prototype/prepare-rgb30-cpu-dtb.sh \
            plumos-e5plus/rk3566-e5plus-linux.dtb "$work/e5plus-fan53555.dtb"
        cp "$work/e5plus-fan53555.dtb" /prototype/boot-system/e5plus-extlinux.conf plumos-e5plus/
        mv plumos-e5plus/e5plus-extlinux.conf plumos-e5plus/extlinux.conf
    fi
    if [ -f /rgb20pro-Image ]; then
        mkdir plumos-rgb20pro
        cp /rgb20pro-Image plumos-rgb20pro/Image
        cp /rgb20pro.dtb plumos-rgb20pro/rk3566-powkiddy-rgb20-pro.dtb
        cp /prototype/boot-system/rgb20pro-extlinux.conf plumos-rgb20pro/extlinux.conf
        cmp /rgb20pro-Image plumos-rgb20pro/Image
        cmp /rgb20pro.dtb plumos-rgb20pro/rk3566-powkiddy-rgb20-pro.dtb
    fi
    if [ -d "$work/plumos-gkd" ] || [ -d plumos-rgb20pro ]; then
        awk 'toupper($1) ~ /^(LINUX|KERNEL)$/ && $2 == "/KERNEL" { found=1 } END { exit !found }' \
            extlinux/extlinux.conf
    fi
    if [ -d plumos-rgb20pro ]; then
        mkdir plumos-jelos
        mv extlinux plumos-jelos/
        install -Dm644 plumos-rgb20pro/extlinux.conf boot/extlinux/extlinux.conf
    elif [ -d "$work/plumos-gkd" ]; then
        mkdir -p boot
        mv extlinux boot/
    fi
    if [ -d "$work/plumos-gkd" ]; then
        cp -R "$work/plumos-gkd" .
        for asset in Image initrd.gz lcd.dtb hdmi.dtb; do
            cmp "$work/plumos-gkd/$asset" "plumos-gkd/$asset"
        done
        # The vendor GKD firmware looks for this script in the root prefix.
        script=/prototype/boot-system/gkd-vendor-boot.cmd
        script_name="plumOS GKD Bubble"
        if [ -d "$work/mini/assets" ]; then
            cp -R "$work/mini/assets/." .
            sed '/^# INSERT_MINI_BOOT$/r /prototype/boot-system/gkd-mini-plus-boot.cmd' \
                /prototype/boot-system/gkd-mini-plus-select.cmd > "$work/combined.cmd"
            cat "$script" >> "$work/combined.cmd"
            script=$work/combined.cmd
            script_name="plumOS GKD"
            grep -Fq '/plumos-mini-plus/Image' "$script"
        fi
        mkimage -A arm -T script -C none -n "$script_name" -d "$script" boot.scr
    fi
    cmp "$system" SYSTEM
    # Replacing the FAT file can leave original SYSTEM bytes in unused clusters.
    free_kib=$(df -Pk . | awk 'NR==2 {print $4}')
    dd if=/dev/zero of=free-space.tmp bs=1024 count="$((free_kib - 64))" status=none
    rm free-space.tmp
)

bash /prototype/seed/install-storage.sh "$work"
# Keep the factory mini PLUS slot at 8 MiB, but direct GPT readers to JELOS.
shared_gpt=0
if [ -f /select-spl.bin ] && grep -aFq 'plumOS SPL: JELOS FIT at 6 MiB' /select-spl.bin; then
    shared_gpt=1
    provision="$work/storage/plumos-rk3566/provision/provision-storage"
    sed -i "s/'16384:8192'/'12288:12288'/" "$provision"
    grep -Fq "'12288:12288'" "$provision"
fi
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
import hashlib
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
    if Path('/e5/KERNEL').is_file():
        # No ADC suffix: only the guarded E5 branch may select this entry.
        combined = prepared_resource.with_name('resource.e5')
        subprocess.run([sys.executable, '/prototype/append-rk3566-resource-dtb.py',
                        str(prepared_resource), '/e5/rk3566-evb2-lp4x-v10-linux.dtb',
                        'rk3566-e5plus-linux#plumos.dtb', str(combined)], check=True)
        prepared_resource = combined
    candidate.seek(resource_offset)
    resource = prepared_resource.read_bytes()
    assert len(resource) == resource_size
    candidate.write(resource)
    candidate.seek(resource_offset)
    assert candidate.read(resource_size) == resource

    vendor_prefix = Path('/gkd-prefix.bin')
    if vendor_prefix.is_file():
        # Bubble uses a separate slot at 1 MiB, before either GPT layout.
        offset = 0x100000
        size = 0x1c0200
        with vendor_prefix.open('rb') as source:
            assert source.seek(0, 2) == boot_end
            source.seek(offset)
            vendor_fit = source.read(size)
        assert vendor_fit.startswith(bytes.fromhex('d00dfeed'))
        assert hashlib.sha256(vendor_fit).hexdigest() == (
            '36548e5b89d331c2282afc226f54dd0d48e7eb797badc2f9fdac0b43b9078b92'
        )
        first = struct.unpack_from('<Q', uboot_partition, 32)[0]
        assert offset + size <= first * sector
        candidate.seek(offset)
        assert candidate.read(size) == bytes(size)
        candidate.seek(offset)
        candidate.write(vendor_fit)
        candidate.seek(offset)
        assert candidate.read(size) == vendor_fit

    if Path('/select-spl.bin').is_file():
        # Validate the stock GPT first. Shared images move p1 after staging all FITs.
        rn = Path('/rgb20pro-prefix.bin').read_bytes()
        assert len(rn) == boot_end
        rn_fit = rn[0x800000:0xc00000]
        assert rn_fit.startswith(bytes.fromhex('d00dfeed'))
        assert b'bootcmd=bootflow scan -lb\0' in rn_fit
        assert b'rk3566-powkiddy-rgb20-pro.dtb\0' in rn_fit
        assert struct.unpack_from('<Q', uboot_partition, 32)[0] * sector == 0x800000
        candidate.seek(0x400000)
        assert not any(candidate.read(len(rn_fit)))
        candidate.seek(0x400000)
        candidate.write(rn_fit)
        candidate.seek(0x400000)
        assert candidate.read(len(rn_fit)) == rn_fit

        spl = Path('/select-spl.bin').read_bytes()
        shared = b'plumOS SPL: JELOS FIT at 6 MiB\n\0' in spl
        mini = Path(sys.argv[3]) / 'mini/mini.itb'
        if shared:
            assert mini.exists() and b'plumOS:mini-plus-probe:v1' not in spl
            assert b'plumOS SPL: JELOS FIT at 8 MiB' not in spl
        if mini.exists():
            # RN occupies only the first half of its 4 MiB range.
            assert not any(rn_fit[0x200000:])
            payload = mini.read_bytes()
            assert len(payload) == 0x1c0400
            if shared:
                # Preserve the legacy header and the entire r4 primary slot.
                native = Path('/mini/mini-release-prefix.bin').read_bytes()[0x800000:0xa00000]
                assert hashlib.sha256(native).hexdigest() == (
                    'c9f8b396cc6298cfc263b15407b887aace44515d8a2c214e72c4de8fcbae1983'
                )
                assert native[8:len(payload)] == payload[8:]
                assert len(fit) <= 0x200000 and b'plumOS: skipping RN extlinux in JELOS U-Boot' in fit
                candidate.seek(0x800000)
                candidate.write(native)
                candidate.seek(0x800000)
                assert candidate.read(0x400000) == native + bytes(0x200000)
                payload = fit.ljust(0x200000, b'\0')
            candidate.seek(0x600000)
            candidate.write(payload)
            candidate.seek(0x600000)
            assert candidate.read(len(payload)) == payload

        marker = b'plumOS:mini-plus-probe:v1'
        if marker in spl:
            assert mini.exists() and len(payload) <= 0x200000 - sector
            candidate.seek(0x3fff * sector)
            assert candidate.read(sector) == bytes(sector)
            candidate.seek(0x3fff * sector)
            candidate.write(marker.ljust(sector, b'\0'))
        assert spl.startswith(b'RKNS') and len(spl) <= 0x100000 - 0x8000
        assert b'plumOS SPL: RGB20 Pro RN FIT at 4 MiB\n\0' in spl
        assert shared or b'plumOS SPL: JELOS FIT at 8 MiB\n\0' in spl
        assert spl[2048:2048 + 59392] == rn[34816:34816 + 59392]
        idblock = spl.ljust(0x100000 - 0x8000, b'\0')
        candidate.seek(0x8000)
        candidate.write(idblock)
        candidate.seek(0x8000)
        assert candidate.read(len(idblock)) == idblock
        candidate.seek(0)
        original.seek(0)
        assert candidate.read(0x8000) == original.read(0x8000)

    backup = struct.unpack_from('<Q', header, 32)[0]
    for file in (original, candidate):
        file.seek((backup - 32) * sector)
    assert original.read() == candidate.read()
PY
if [ "$shared_gpt" = 1 ]; then
    # Extend p1 backwards by 2 MiB. Preserve all GUIDs, p2-p4 and raw payloads.
    sfdisk -d "$partial" > "$work/stock.gpt"
    sed -E '/name="uboot"$/s/start= *16384, size= *8192,/start=12288, size=12288,/' \
        "$work/stock.gpt" > "$work/shared.gpt"
    grep -q 'start=12288, size=12288, .*name="uboot"' "$work/shared.gpt"
    dd if="$partial" bs=512 skip=34 count=32734 status=none | sha256sum > "$work/boot-region.sha256"
    sfdisk --wipe never --wipe-partitions never "$partial" < "$work/shared.gpt"
    sed -E 's/ +/ /g;s/= /=/g' "$work/shared.gpt" > "$work/expected.gpt"
    sfdisk -d "$partial" | sed -E 's/ +/ /g;s/= /=/g' | diff -u "$work/expected.gpt" -
    dd if="$partial" bs=512 skip=34 count=32734 status=none | sha256sum -c "$work/boot-region.sha256"
fi
sfdisk --verify "$partial"
mv -T "$partial" "$image"
gzip -n -1 -c "$image" > "$image.gz.partial"
gzip -t "$image.gz.partial"
mv -T "$image.gz.partial" "$image.gz"
(cd /output && sha256sum "$1" "$1.gz" > "$1.sha256")
BUILD
