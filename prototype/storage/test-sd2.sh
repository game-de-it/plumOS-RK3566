#!/bin/bash
# Run in a disposable Linux container with CAP_SYS_ADMIN and loop devices.
# Pass a staged RK3566 frontend. Only new image files are formatted.
set -euo pipefail
test -e /.dockerenv
tmp=$(mktemp -d)
export PLUMOS_ROOT=$tmp/root PLUMOS_BUSYBOX=/usr/bin/busybox
export PLUMOS_USERDATA_ROOT=$tmp/user PLUMOS_RUNTIME_ROOT=$tmp/run
export PLUMOS_SD2_MOUNTPOINT=/run/media/sd2
test ! -e "$PLUMOS_SD2_MOUNTPOINT"
export PLUMOS_SDCARD_ROOT=$PLUMOS_SD2_MOUNTPOINT
export PLUMOS_SD2_MOUNT_HELPER=$tmp/root/bin/plumos-mount-sd2
export PLUMOS_FAT_CHECKER=/usr/sbin/fsck.vfat
mkdir -p "$tmp/root" "$tmp/user" "$PLUMOS_SD2_MOUNTPOINT"
ln -s "$1/bin" "$tmp/root/bin"
helper=$tmp/root/bin/plumos-mount-sd2
dev=
cleanup() {
    "$helper" stop >/dev/null || :
    if [ -n "$dev" ]; then losetup -d "$dev"; fi
}
trap cleanup EXIT
for format in vfat exfat unsupported; do
    file=$tmp/$format
    truncate -s 96M "$file"
    case "$format" in
        vfat) mkfs.vfat -F32 "$file" ;;
        exfat) mkfs.exfat "$file" ;;
    esac
    dev=$(losetup --find --show "$file")
    export PLUMOS_SD2_DEVICE=$dev
    if [ "$format" = unsupported ]; then
        if "$helper" start; then exit 1; fi
        ! mountpoint -q "$PLUMOS_SD2_MOUNTPOINT" || exit 1
        break
    fi
    "$helper" start
    grep -q "^$dev $PLUMOS_SD2_MOUNTPOINT $format rw," /proc/mounts
    grep -qx "uuid=$(blkid -p -s UUID -o value "$dev")" "$tmp/user/config/system/sd2-identity.conf"
    mkdir "$PLUMOS_SD2_MOUNTPOINT/Roms" "$PLUMOS_SD2_MOUNTPOINT/BIOS"
    echo ok >"$PLUMOS_SD2_MOUNTPOINT/Roms/日本語"
    echo bios >"$PLUMOS_SD2_MOUNTPOINT/BIOS/sample"
    "$helper" stop
    PLUMOS_SD2_ACCESS=ro "$helper" start
    for path in "$PLUMOS_SD2_MOUNTPOINT" "$tmp/user/Roms" "$tmp/user/BIOS"; do
        grep -q "^$dev $path $format ro," /proc/mounts
    done
    test "$(cat "$tmp/user/Roms/日本語")" = ok
    test "$(cat "$tmp/user/BIOS/sample")" = bios
    PLUMOS_SDCARD_ROOT=$PLUMOS_SD2_MOUNTPOINT "$tmp/root/bin/plumos-storage-health-core" check | grep result-clean
    "$tmp/root/bin/plumos-sd2-repair" | grep result-clean
    grep -q "^$dev $PLUMOS_SD2_MOUNTPOINT $format rw," /proc/mounts
    test "$(cat "$tmp/user/Roms/日本語")" = ok
    "$helper" stop
    losetup -d "$dev"
    dev=
done
