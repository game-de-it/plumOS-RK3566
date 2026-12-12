#!/bin/bash
# Restore the known working mini PLUS chain on a COPY of the common probe.
set -euo pipefail
[ "$#" = 3 ] || { echo "Usage: $0 COMMON_PROBE.img MINI_BOOT_PREFIX.bin OUT_DIRECTORY" >&2; exit 2; }
prototype=$(cd "$(dirname "$0")" && pwd)
test -f "$1" && test -f "$2"
mkdir -p "$3"
docker run --rm -i --privileged --platform linux/arm64 \
    -v "$(cd "$(dirname "$1")" && pwd)/$(basename "$1"):/base:ro" \
    -v "$(cd "$(dirname "$2")" && pwd)/$(basename "$2"):/prefix:ro" \
    -v "$prototype/boot-system/gkd-mini-plus-boot.cmd:/mini.cmd:ro" \
    -v "$(cd "$3" && pwd):/out" plumos-rk3566-bubble-tools:ec81d42 bash -s <<'BUILD'
set -euo pipefail
cd /out
name=plumOS-RK3566-mini-PLUS-native-probe.img
test ! -e "$name" && test ! -e "$name.partial"
echo '3f12b5751ed2abca8983478bb9d9c611d02eee2e30623bf685e4662df76b9070  /prefix' | sha256sum -c -
if ! command -v mkimage >/dev/null; then
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends u-boot-tools >/dev/null
fi
cp --sparse=always /base "$name.partial"
python3 - "$name.partial" <<'PY'
from pathlib import Path
import sys, struct
prefix = Path('/prefix').read_bytes()
with open(sys.argv[1], 'r+b') as out:
    head = out.read(len(prefix))
    assert head[512:520] == b'EFI PART'
    assert head[0x7ffe00:].startswith(b'plumOS:mini-plus-probe:v1\0')
    assert struct.unpack_from('<Q', head, 512+40)[0] == 34
    out.seek(34*512)
    out.write(prefix[34*512:])
    out.seek(0)
    assert out.read(len(prefix)) == head[:34*512] + prefix[34*512:]
PY
loop=$(losetup --find --show --partscan "$name.partial")
trap 'umount /mnt 2>/dev/null || :; losetup -d "$loop"' EXIT
dev=$(cat "/sys/class/block/${loop##*/}p3/dev")
mknod /tmp/flash b "${dev%:*}" "${dev#*:}"
mount /tmp/flash /mnt
cd /mnt
sha256sum SYSTEM > /tmp/sha
echo 'a4502186c02622b885e5a4a22605690ceeb87a93a434ee784e296a1bac8c4774  plumos-mini-plus/initrd.gz' | sha256sum -c -
test -s overlay-user/gkd-menu-key.dtbo
test ! -e extlinux/extlinux.conf
mv boot/extlinux/extlinux.conf boot/extlinux/extlinux.conf.disabled
cp /mini.cmd boot.cmd
mkimage -A arm -T script -C none -n 'plumOS GKD mini PLUS' -d boot.cmd boot.scr
cmp /mini.cmd boot.cmd
sha256sum -c /tmp/sha
cd /out
umount /mnt
fsck.vfat -n /tmp/flash
losetup -d "$loop"
trap - EXIT
cmp -i $((4227072 * 512)) /base "$name.partial"
sfdisk --verify "$name.partial"
mv "$name.partial" "$name"
sha256sum "$name" >"$name.sha256"
BUILD
