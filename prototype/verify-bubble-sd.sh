#!/bin/bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 PLUMOS.img" >&2
    exit 2
fi
prototype=$(cd "$(dirname "$0")" && pwd)
image=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
test -f "$image"
docker run --rm -i -e PLUMOS_VERIFY_MOUNT_SYSTEM --privileged --user 0 --platform linux/arm64 \
    --mount "type=bind,source=$prototype/verify-e5plus-components.sh,target=/verify-e5plus-components.sh,readonly" \
    --mount "type=bind,source=$image,target=/image,readonly" \
    plumos-rk3566-bubble-tools:ec81d42 bash -s <<'TEST'
set -euo pipefail
# Docker may expose loop-control without the nodes BusyBox needs in chroot.
for index in $(seq 0 31); do
    [ -b "/dev/loop$index" ] || mknod "/dev/loop$index" b 7 "$index"
done
work=$(mktemp -d)
root="$work/root"
loop=
cleanup() {
    for target in "$root/sysroot/usr/lib/systemd/systemd" "$root/sysroot" "$root/storage/user" "$root/storage" "$root/flash" "$root/proc" "$root/sys" "$root/dev" "$root" "$work/lower" "$work/rw"; do
        if mountpoint -q "$target"; then umount "$target"; fi
    done
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
}
trap cleanup EXIT

node() {
    local path=$1 part=$2 info
    info=$(cat "/sys/class/block/${loop##*/}p$part/dev")
    mknod "$path" b "${info%:*}" "${info#*:}"
}
prefix() { dd if="$work/card.img" bs=512 skip=34 count=32734 status=none | sha256sum; }
cp --sparse=always /image "$work/card.img"
expected=$(prefix)
sfdisk --json "$work/card.img" > "$work/before.json"
truncate -s 8G "$work/card.img"
loop=$(losetup --find --show --partscan "$work/card.img")
mkdir "$work/flash"
node "$work/p3" 3
mount -o ro "$work/p3" "$work/flash"
test -r "$work/flash/post-sysroot.sh"
test -x "$work/flash/plumos-splash/boot-splash"
test "$(stat -c %s "$work/flash/plumos-splash/boot-splash.xrgb")" = 1228800
python3 - "$work/flash" <<'PY'
import hashlib
from pathlib import Path
import struct
import sys
import zlib

flash = Path(sys.argv[1])
with Path('/image').open('rb') as image:
    image.seek(24576 * 512)
    resource = image.read(4 * 1024 * 1024)
    if (flash / 'plumos-gkd').is_dir():
        image.seek(0x100000)
        vendor_fit = image.read(0x1c0200)
        assert hashlib.sha256(vendor_fit).hexdigest() == (
            '36548e5b89d331c2282afc226f54dd0d48e7eb797badc2f9fdac0b43b9078b92'
        )
        image.seek(0x800000)
        assert image.read(4) == bytes.fromhex('d00dfeed')
        assert (flash / 'boot/extlinux/extlinux.conf').is_file()
        assert not (flash / 'extlinux/extlinux.conf').exists()
        script = (flash / 'boot.scr').read_bytes()
        magic, _, _, size, _, _, crc = struct.unpack_from('>7I', script)
        payload = script[64:]
        assert magic == 0x27051956 and size == len(payload)
        assert zlib.crc32(payload) == crc
        for name in ('Image', 'initrd.gz', 'lcd.dtb', 'hdmi.dtb'):
            assert (flash / 'plumos-gkd' / name).stat().st_size > 0
        print('GKD Bubble FIT, boot script and boot files verified.')
    rgb20pro = flash / 'plumos-rgb20pro'
    if rgb20pro.is_dir():
        image.seek(0x8000)
        idblock = image.read(0x100000 - 0x8000)
        assert idblock.startswith(b'RKNS')
        assert b'plumOS SPL: RGB20 Pro RN FIT at 4 MiB\n\0' in idblock
        shared = b'plumOS SPL: JELOS FIT at 6 MiB\n\0' in idblock
        assert shared != (b'plumOS SPL: JELOS FIT at 8 MiB\n\0' in idblock)
        assert hashlib.sha256(idblock[2048:2048 + 59392]).hexdigest() == (
            '8c9bf50c0d9220fecd13de06e0b69119c4e10efff83b061e3f09995995ffc8b6'
        )
        image.seek(0x400000)
        rn_fit = image.read(4 * 1024 * 1024)
        mini = flash / 'plumos-mini-plus'
        probe = b'plumOS SPL: mini PLUS FIT at 6 MiB' in idblock
        assert not (shared and probe)
        assert mini.is_dir() == (shared or probe)
        if mini.is_dir():
            fit = rn_fit[0x200000:]
            if shared:
                assert b'plumOS:mini-plus-probe:v1' not in idblock + fit
                assert fit.startswith(bytes.fromhex('d00dfeed'))
            else:
                assert hashlib.sha256(fit[:0x1c0400]).hexdigest() == '696f5dd6e3b2f2f2246702c2d76414467c71a0bfebed060d5910a446e4fa13b7'
                marker = b'plumOS:mini-plus-probe:v1'
                if marker in idblock:
                    assert fit[-512:] == marker.ljust(512, b'\0')
                    print('Diagnostic selector active: mini PLUS only until replaced.')
                    fit = fit[:-512]
                assert not any(fit[0x1c0400:])
            rn_fit = rn_fit[:0x200000] + bytes(0x200000)
            assert b'"GameKiddy GKDmini PRO UBOOT"' in payload
            assert b'"GameKiddy GKDmini PRO UBOOT-1"' in payload
            assert b'/plumos-mini-plus/Image' in payload and b'/plumos-gkd/Image' in payload
            assert hashlib.sha256((mini / 'Image').read_bytes()).hexdigest() == 'c18890e0bc6c439095f5a0f97d0d643ee3019cad94eaed8a459c3dc015f48653'
            assert hashlib.sha256((mini / 'initrd.gz').read_bytes()).hexdigest() == 'a4502186c02622b885e5a4a22605690ceeb87a93a434ee784e296a1bac8c4774'
            vendor = flash / 'dtbs/4.19.193-51-rockchip-gb2c01b3d79f2/rockchip'
            assert hashlib.sha256((vendor / 'rk3566-gkdmini-pro.dtb').read_bytes()).hexdigest() == '8e864607d2188d98fdcbc4f3ee961628585c7f7d5c2b10d77a45fee795407781'
            for overlay in ('rk3568-fiq-debugger-uart2m0', 'rk3568-disable-npu'):
                assert (vendor / 'overlay' / (overlay + '.dtbo')).stat().st_size > 0
            for overlay in ('mini-plus-sd1-sdr104', 'gkd-menu-key'):
                assert (flash / 'overlay-user' / (overlay + '.dtbo')).stat().st_size > 0
        assert hashlib.sha256(rn_fit).hexdigest() == (
            'c25d325305b91c87c507321bbce5c53b6585fa5d7ae2f6bd18a32fc8eb6d35ed'
        )
        image.seek(0x800000)
        slot = image.read(4 * 1024 * 1024)
        if shared:
            image.seek(1024)
            p1 = image.read(128)
            assert struct.unpack_from('<QQ', p1, 32) == (12288, 24575)
            assert p1[56:].decode('utf-16le').rstrip('\0') == 'uboot'
            assert hashlib.sha256(slot[:0x200000]).hexdigest() == (
                'c9f8b396cc6298cfc263b15407b887aace44515d8a2c214e72c4de8fcbae1983'
            )
            assert not any(slot[0x200000:])
            print('No forced selector. JELOS at 6 MiB and mini PLUS at 8 MiB verified.')
        else:
            fit = slot
        assert struct.unpack_from('>I', fit, 4)[0] % 512 == 0
        assert b'plumOS: skipping RN extlinux in JELOS U-Boot' in fit
        assert b'boot_prefixes=/ /plumos-jelos/ /boot/\0' in fit
        assert not (flash / 'extlinux/extlinux.conf').exists()
        assert (flash / 'boot/extlinux/extlinux.conf').read_bytes() == (rgb20pro / 'extlinux.conf').read_bytes()
        assert '  LINUX /KERNEL' in (flash / 'plumos-jelos/extlinux/extlinux.conf').read_text().splitlines()
        config = (rgb20pro / 'extlinux.conf').read_text().splitlines()
        assert '  LINUX /plumos-rgb20pro/Image' in config
        assert '  FDT /plumos-rgb20pro/rk3566-powkiddy-rgb20-pro.dtb' in config
        assert any(line.startswith(
            '  APPEND boot=UUID=2211-3302 disk=UUID=886d8592-40ad-4e4c-b9c4-fad8076d367a '
        ) for line in config)
        assert hashlib.sha256((rgb20pro / 'Image').read_bytes()).hexdigest() == (
            '9c0110ec74b31a1963e9b8fad30c3e6e580538d4c98aeedce16ca0cc586c082d'
        )
        assert hashlib.sha256((rgb20pro / 'rk3566-powkiddy-rgb20-pro.dtb').read_bytes()).hexdigest() == (
            '76be97feadbf9a8b6d6fb27aee1db78c393842af00cefac6ed38eead320d93a9'
        )
        print('RN DDR, selected FITs, separate extlinux paths, kernels and DTBs verified.')
assert resource[:4] == b'RSCE'
count = struct.unpack_from('<I', resource, 12)[0]
selected = []
e5_entries = []
for index in range(1, count + 1):
    tag, name, digest, hash_size, offset, size = struct.unpack_from('<4s220s32sIII', resource, index * 512)
    if name.rstrip(b'\0') == b'rk3566-rg-arc-linux#_saradc_ch1=183.dtb':
        data = resource[offset * 512:offset * 512 + size]
        assert tag == b'ENTR' and hash_size == 20 and hashlib.sha1(data).digest() == digest[:hash_size]
        selected.append(data)
    if name.rstrip(b'\0') == b'rk3566-e5plus-linux#plumos.dtb':
        data = resource[offset * 512:offset * 512 + size]
        assert tag == b'ENTR' and hash_size == 20 and hashlib.sha1(data).digest() == digest[:hash_size]
        e5_entries.append(data)
e5 = flash / 'plumos-e5plus'
if e5.is_dir() or e5_entries:
    assert rgb20pro.is_dir() and (flash / 'plumos-gkd').is_dir()
    assert e5_entries == [(e5 / 'rk3566-e5plus-linux.dtb').read_bytes()]
    assert hashlib.sha256(e5_entries[0]).hexdigest() == '2948f971855417351815df7499b4c7843060bd70a0d6bf1fd2df9d3d1c293e68'
    assert hashlib.sha256((e5 / 'KERNEL').read_bytes()).hexdigest() == '2ff442ba224a53b009ca617c606e68c098e93b35c561ef580a50e17d5efba70d'
    assert b'fan53555@40' in (e5 / 'e5plus-fan53555.dtb').read_bytes()
    for marker in (b'plumOS: E5 Plus SD boot', b'/plumos-e5plus/extlinux.conf', b'e5plus-fan53555.dtb', b'TB2816'):
        assert marker in fit, marker
    config = (e5 / 'extlinux.conf').read_text().splitlines()
    assert '  LINUX /plumos-e5plus/KERNEL' in config and '  FDTDIR /plumos-e5plus/' in config
    assert 'plumos.boot=e5plus-common' in config[-1].split()
    assert 'fbcon=rotate:1' in config[-1].split()
    print('E5 Plus resource, kernel, shared FIT and extlinux verified.')
assert selected == [(flash / 'rk3566-rg-arc-linux.dtb').read_bytes()]
print('RG-ARC resource entry, DTB and SHA-1 verified.')
PY
if [ "${PLUMOS_VERIFY_MOUNT_SYSTEM:-0}" = 1 ]; then
    # Keep an independent SquashFS copy across simulated SD detach/reattach.
    mkdir "$root" "$work/lower" "$work/rw"
    cp "$work/flash/SYSTEM" "$work/SYSTEM"
    mount -o ro,loop "$work/SYSTEM" "$work/lower"
    mount -t tmpfs -o size=64m tmpfs "$work/rw"
    mkdir "$work/rw/upper" "$work/rw/work"
    mount -t overlay overlay -o lowerdir="$work/lower",upperdir="$work/rw/upper",workdir="$work/rw/work" "$root"
else
    unsquashfs -no-progress -d "$root" "$work/flash/SYSTEM"
fi
if [ -d "$work/flash/plumos-rgb20pro" ]; then
    payload=$root/usr/lib/plumos-353m
    modules=$root/usr/lib/kernel-overlays/base/lib/modules
    test -d "$modules/4.19.172"
    test "$(readlink -f "$modules/6.11.4")" = "$payload/hardware/rgb20pro/6.11.4"
    grep -Fq '. "$payload/rgb20pro-start"' "$payload/init"
    for module in rocknix-singleadc-joypad libcomposite usb_f_fs rfkill cfg80211 8723ds mali_kbase; do
        grep -aFq 'vermagic=6.11.4 SMP preempt mod_unload aarch64' "$modules/6.11.4/$module.ko"
    done
fi
if [ -d "$work/flash/plumos-e5plus" ]; then
    sh /verify-e5plus-components.sh "$work/flash/SYSTEM"
    test "$(readlink -f "$modules/4.19.219+")" = "$payload/hardware/e5plus/4.19.219+"
    echo "ee822a18b01f492351ced40be52117d0ce7d62e5a30d7cb9ce81cbd53b88c8f9  $modules/4.19.219+/8733bs.ko" | sha256sum -c -
fi
umount "$work/flash"
mkdir -p "$root/flash" "$root/storage" "$root/dev" "$root/proc" "$root/sys" "$root/sysroot"
mount --bind /dev "$root/dev"
mount --bind /proc "$root/proc"
mount --bind /sys "$root/sys"

mount_card() {
    local part
    for part in 3 4 5; do
        if [ -e "/sys/class/block/${loop##*/}p$part/dev" ]; then
            rm -f "${loop}p$part"
            node "${loop}p$part" "$part"
        fi
    done
    mount -o ro "${loop}p3" "$root/flash"
    mount "${loop}p4" "$root/storage"
}
detach_card() {
    umount "$root/storage"
    umount "$root/flash"
    losetup -d "$loop"
    loop=
}
provision() { chroot "$root" /bin/sh /storage/plumos-rk3566/provision/provision-storage "$loop"; }

mount_card
test ! -e "$root/storage/.please_resize_me"
test ! -e "$root/storage/.config/system.d"
test ! -e "$root/storage/plumos-rk3566/init"
test -L "$root/usr/lib/systemd/systemd"
test "$(readlink "$root/usr/lib/systemd/systemd")" = ../plumos-353m/init
test -x "$root/usr/lib/plumos-353m/init"
test -r "$root/usr/lib/plumos-353m/native-system"
test ! -e "$root/usr/bin/systemctl"
test ! -e "$root/usr/bin/emulationstation"
test ! -e "/sys/class/block/${loop##*/}p5"
result=0
provision || result=$?
test "$result" = 75
detach_card
loop=$(losetup --find --show --partscan "$work/card.img")
mount_card
test -b "${loop}p5"
test "$(cat "/sys/class/block/${loop##*/}p4/size")" = 8388608
# A recognized foreign filesystem must survive a provisioning attempt.
mkfs.ext4 -q -F "${loop}p5"
if provision; then exit 1; fi
test "$(blkid -p -s TYPE -o value "${loop}p5")" = ext4
wipefs -a "${loop}p5"
provision
test -d "$root/storage/user/Roms" -a -d "$root/storage/user/BIOS" -a -d "$root/storage/user/Images"
printf '%s\n' retained > "$root/storage/user/Roms/provision-test.txt"
umount "$root/storage/user"
provision
grep -qx retained "$root/storage/user/Roms/provision-test.txt"
umount "$root/storage/user"

# Verify that the shipped SYSTEM can be used as recovery independently of p4's selected update.
cp "$root/flash/SYSTEM" "$root/storage/plumos-rk3566/system/SYSTEM.partial"
digest=$(sha256sum "$root/flash/SYSTEM" | cut -d ' ' -f 1)
chroot "$root" /bin/sh -s -- "$digest" <<'UPDATE'
set -eu
state=/storage/plumos-rk3566/system
disk=mock
mount_part() { test "$1" = mock && test "$2" = /storage; }
check_update() { return 1; }

"$state/boot-system" publish "$1"
"$state/boot-system" trial "$1"
mount -o ro,loop /flash/SYSTEM /sysroot
. /flash/mount-storage.sh
check_update
test "$(cat /dev/plumos-system-active)" = "$1"
test "$(cat "$state/pending")" = "$1"
test ! -e "$state/next"
test -x /sysroot/usr/lib/plumos-353m/adbd
test -x /sysroot/usr/lib/plumos-353m/start-frontend
test -x /sysroot/usr/lib/plumos-353m/init
test -r /sysroot/usr/lib/plumos-353m/native-system
umount /sysroot
rm /dev/plumos-system-active

# An incomplete trial returns to the shipped native runtime.
mount -o ro,loop /flash/SYSTEM /sysroot
. /flash/mount-storage.sh
test ! -e /dev/plumos-system-active
test -r /sysroot/usr/lib/plumos-353m/native-system
test "$(readlink /sysroot/usr/lib/systemd/systemd)" = ../plumos-353m/init
umount /sysroot
"$state/boot-system" factory
test ! -e "$state/pending"
test ! -e "$state/default"

UPDATE
detach_card
test "$(prefix)" = "$expected"
sfdisk --verify "$work/card.img"
sfdisk --json "$work/card.img" > "$work/after.json"
python3 - "$work" <<'PY'
import json
from pathlib import Path
import sys

work = Path(sys.argv[1])
before, after = [json.loads((work / f'{name}.json').read_text())['partitiontable'] for name in ('before', 'after')]
assert before['id'] == after['id']
assert before['partitions'][:3] == after['partitions'][:3]
assert after['partitions'][3] == {**before['partitions'][3], 'size': 8388608}
assert after['partitions'][4]['start'] == 12615680
PY
echo 'First boot, reboot continuation, existing user data, SYSTEM update and native init recovery verified.'
TEST
