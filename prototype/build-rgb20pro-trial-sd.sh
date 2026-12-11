#!/bin/bash
# Keep the RN loader and kernel while testing the shared userspace on RGB20 Pro.
set -euo pipefail
if [ "$#" != 3 ]; then
    echo "Usage: $0 CAPTURED_RN_BOOT_DIRECTORY RK3566_SYSTEM OUTPUT.img" >&2
    exit 2
fi
absolute_file() { printf '%s/%s\n' "$(cd "$(dirname "$1")" && pwd)" "$(basename "$1")"; }
prototype=$(cd "$(dirname "$0")" && pwd)
rn=$(cd "$1" && pwd)
system=$(absolute_file "$2")
output=$(absolute_file "$3")
test -s "$system"
for file in "$output" "$output.partial" "$output.gz" "$output.gz.partial" "$output.sha256"; do
    test ! -e "$file"
done

docker run --rm -i --privileged --user 0 --platform linux/arm64 \
    -v "$rn:/rn:ro" -v "$system:/source-system:ro" -v "$prototype:/prototype:ro" \
    -v "$(dirname "$output"):/output" plumos-rk3566-bubble-tools:ec81d42 \
    bash -s -- "$(basename "$output")" <<'BUILD'
set -euo pipefail
name=$1
image=/output/$name
partial=$image.partial
work=$(mktemp -d)
loop=
cleanup() {
    for volume in flash storage user; do umount "$work/$volume" 2>/dev/null || :; done
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
    rm -rf "$work"
}
trap cleanup EXIT
apt-get update -qq
apt-get install -y -qq --no-install-recommends busybox-static cpio device-tree-compiler kmod

dtb=rk3566-powkiddy-rgb20-pro.dtb
modules=/rn/modules-6.11.4
(cd /rn && sha256sum -c SHA256SUMS)
(cd "$modules" && sha256sum -c SHA256SUMS)
test "$(fdtget -t s "/rn/$dtb" / model)" = 'Powkiddy RGB20 Pro'
test "$(fdtget -t s "/rn/$dtb" /aliases mmc1)" = /mmc@fe2b0000
test "$(stat -c %s /rn/boot-prefix.bin)" = 16777216
test "$(dd if=/rn/boot-prefix.bin bs=1 skip=32768 count=4 status=none)" = RKNS
test "$(od -An -tx1 -j 8388608 -N 4 /rn/boot-prefix.bin | tr -d ' \n')" = d00dfeed
for module in rocknix-singleadc-joypad libcomposite usb_f_fs rfkill cfg80211 8723ds; do
    test "$(modinfo -F vermagic "$modules/$module.ko")" = '6.11.4 SMP preempt mod_unload aarch64'
done

root=$work/root
payload=$root/usr/lib/plumos-353m
unsquashfs -quiet -no-progress -d "$root" /source-system
grep -qx 'plumOS-RK3566 native userspace' "$payload/native-system"
install -m755 /prototype/boot-system/{init,rgb20pro-start} "$payload/"
install -m755 /prototype/system/usr/lib/plumos-353m/start-adb "$payload/"
install -d "$payload/hardware/rgb20pro/6.11.4"
install -m644 "$modules/"*.ko "$payload/hardware/rgb20pro/6.11.4/"
for file in regulatory.db regulatory.db.p7s; do
    [ ! -s "$modules/$file" ] || install -Dm644 "$modules/$file" "$root/lib/firmware/$file"
done
for file in init rgb20pro-start start-adb; do chroot "$root" /bin/sh -n "/usr/lib/plumos-353m/$file"; done
chroot "$root" /usr/lib/plumos-353m/frontend/bin/plumos-controller-ui --help >/dev/null

mkdir -p "$work"/{flash,storage,user,initrd/plumos-bin}
install -m755 /usr/bin/busybox "$work/initrd/plumos-bin/busybox"
install -m755 /prototype/boot-system/rgb20pro-init "$work/initrd/plumos-init"
"$work/initrd/plumos-bin/busybox" sh -n "$work/initrd/plumos-init"
for command in mkdir mount mv rm sync umount; do
    ln -s busybox "$work/initrd/plumos-bin/$command"
done
(
    cd "$work/initrd"
    find . -print | LC_ALL=C sort | cpio --quiet -o -H newc | gzip -n
) > "$work/plumos-rgb20pro-initrd.gz"
gzip -t "$work/plumos-rgb20pro-initrd.gz"

# Retain the RN TF1 partition numbers, starts, labels and bootable attribute.
# The local trial uses fixed-size storage and user partitions.
truncate -s $(( (4751360 + 262144 + 2048) * 512 )) "$partial"
sfdisk "$partial" <<'GPT'
label: gpt
unit: sectors

start=32768, size=4194304, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, name="system", attrs="LegacyBIOSBootable"
start=4227072, size=524288, type=0FC63DAF-8483-4772-8E79-3D69D8477DE4, name="storage"
start=4751360, size=262144, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, name="userdata"
GPT
# Leave the regenerated GPT and protective MBR in place.
dd if=/rn/boot-prefix.bin of="$partial" bs=512 skip=34 seek=34 count=32734 conv=notrunc status=none
loop=$(losetup --find --show --partscan "$partial")
for part in 1 2 3; do
    dev=$(cat "/sys/class/block/${loop##*/}p$part/dev")
    mknod "$work/p$part" b "${dev%:*}" "${dev#*:}"
done
mkfs.vfat -n PLUMOS-RN -F 32 "$work/p1"
mkfs.ext4 -q -F -L STORAGE -O '^metadata_csum_seed,^orphan_file' "$work/p2"
mkfs.vfat -n PLUMOS -F 32 "$work/p3"
mount "$work/p1" "$work/flash"
mount "$work/p2" "$work/storage"
mount "$work/p3" "$work/user"

flash=$work/flash
mkdir "$flash/extlinux"
cp /rn/KERNEL "/rn/$dtb" "$flash/"
cp "$work/plumos-rgb20pro-initrd.gz" "$flash/"
cp /prototype/boot-system/mount-storage.sh "$flash/"
printf '%s\n' 'plumOS-RK3566 RGB20 Pro' > "$flash/plumos-rgb20pro-handoff"
python3 - "$flash/extlinux/extlinux.conf" <<'PY'
from pathlib import Path
import sys

source = Path("/rn/extlinux.conf").read_text()
assert source.count("  LINUX /KERNEL\n") == 1
assert source.count("  FDTDIR /\n") == 1
assert source.count("  APPEND ") == 1
assert "rdinit=" not in source
text = source.replace("  LINUX /KERNEL\n",
                      "  LINUX /KERNEL\n  INITRD /plumos-rgb20pro-initrd.gz\n")
text = text.replace(" systemd.debug_shell=ttyS2", "").rstrip() + " rdinit=/plumos-init\n"
Path(sys.argv[1]).write_text(text)
PY
mksquashfs "$root" "$flash/SYSTEM" -noappend -all-root -comp lzo -b 524288 -no-xattrs -no-progress
(
    cd "$flash"
    for f in KERNEL SYSTEM; do printf '%s  target/%s\n' "$(md5sum "$f" | cut -d ' ' -f 1)" "$f" > "$f.md5"; done
)
mkdir -p "$work/storage/plumos-rk3566/provision" "$work/user"/{Roms,BIOS,Images}
install -m755 /prototype/seed/rgb20pro-start-storage "$work/storage/plumos-rk3566/provision/start-storage"
sync

cmp /rn/KERNEL "$flash/KERNEL"
cmp "/rn/$dtb" "$flash/$dtb"
cmp -i 17408 -n 16759808 /rn/boot-prefix.bin "$partial"
for label in user storage flash; do umount "$work/$label"; done
e2fsck -fn "$work/p2"
fsck.vfat -n "$work/p1"
fsck.vfat -n "$work/p3"
losetup -d "$loop"
loop=
sfdisk --verify "$partial"
mv "$partial" "$image"
gzip -n -1 -c "$image" > "$image.gz.partial"
gzip -t "$image.gz.partial"
mv "$image.gz.partial" "$image.gz"
(cd /output && sha256sum "$name" "$name.gz" > "$name.sha256")
BUILD
