#!/bin/bash
# Use the known-good RN loaders with the existing common SD layout and SYSTEM.
set -euo pipefail
if [ "$#" -ne 3 ]; then
    echo "Usage: $0 COMMON_IMG RN_BOOT_PREFIX OUTPUT.img" >&2
    exit 2
fi

absolute_file() { printf '%s/%s\n' "$(cd "$(dirname "$1")" && pwd)" "$(basename "$1")"; }
base=$(absolute_file "$1")
rn=$(absolute_file "$2")
output=$(absolute_file "$3")
test -s "$base"
test -s "$rn"
for file in "$output" "$output.partial" "$output.gz" "$output.gz.partial" "$output.sha256"; do
    test ! -e "$file"
done

docker run --rm -i --privileged --user 0 --platform linux/arm64 \
    -v "$base:/common.img:ro" -v "$rn:/rn-prefix.bin:ro" \
    -v "$(dirname "$output"):/output" plumos-rk3566-bubble-tools:ec81d42 \
    bash -s -- "$(basename "$output")" <<'BUILD'
set -euo pipefail
name=$1
cd /output
partial=$name.partial
work=$(mktemp -d)
loop=
cleanup() {
    umount "$work/flash" 2>/dev/null || :
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
    rm -rf "$work"
}
trap cleanup EXIT
mkdir "$work/flash"

printf '%s\n' \
    '553768ce3ed5455a3c1cf7be85c0b1a4a4fbdf009d673748721e231a52d8f305  /common.img' \
    '01e3eb732d477daab077ddb17c193298ef47f0fb59aff0a0c0692afe7662665a  /rn-prefix.bin' |
    sha256sum -c -
cp --sparse=always /common.img "$partial"

python3 - "$partial" <<'PY'
from pathlib import Path
import struct
import sys
import uuid

prefix = Path('/rn-prefix.bin').read_bytes()
assert len(prefix) == 16 * 1024 * 1024
assert prefix[0x8000:0x8004] == b'RKNS'
assert not any(prefix[0x100000:0x800000])
fit = prefix[0x800000:0xc00000]
assert fit[:4] == bytes.fromhex('d00dfeed')
assert b'U-Boot 2024.10 ' in fit
assert b'bootcmd=bootflow scan -lb\0' in fit
assert b'rk3566-powkiddy-rgb20-pro.dtb\0' in fit

with Path(sys.argv[1]).open('r+b') as disk:
    primary_gpt = disk.read(34 * 512)
    assert primary_gpt[512:520] == b'EFI PART'
    entries, _, size = struct.unpack_from('<QII', primary_gpt, 512 + 72)
    p3 = entries * 512 + 2 * size
    # RN's bootflow sees an EFI System partition as bootable.
    assert uuid.UUID(bytes_le=primary_gpt[p3:p3 + 16]) == uuid.UUID('c12a7328-f81f-11d2-ba4b-00a0c93ec93b')
    assert struct.unpack_from('<QQ', primary_gpt, p3 + 32) == (32768, 4227071)
    for start, end in ((0x8000, 0x100000), (0x800000, 0xc00000)):
        disk.seek(start)
        disk.write(prefix[start:end])
        disk.seek(start)
        assert disk.read(end - start) == prefix[start:end]
print('RN DDR, SPL and U-Boot FIT match the booted reference.')
PY

loop=$(losetup --find --show --partscan "$partial")
dev=$(cat "/sys/class/block/${loop##*/}p3/dev")
mknod "$work/p3" b "${dev%:*}" "${dev#*:}"
mount -t vfat "$work/p3" "$work/flash"
(
    cd "$work/flash"
    find . -type f -print0 | sort -z | xargs -0 sha256sum > "$work/common-files.sha256"
    test ! -e extlinux/extlinux.conf
    install -Dm644 plumos-rgb20pro/extlinux.conf extlinux/extlinux.conf
    grep -Fxq '  LINUX /plumos-rgb20pro/Image' extlinux/extlinux.conf
    grep -Fxq '  FDT /plumos-rgb20pro/rk3566-powkiddy-rgb20-pro.dtb' extlinux/extlinux.conf
    grep -Fq 'boot=UUID=2211-3302 disk=UUID=886d8592-40ad-4e4c-b9c4-fad8076d367a' extlinux/extlinux.conf
)
umount "$work/flash"
fsck.vfat -n "$work/p3"
mount -t vfat -o ro "$work/p3" "$work/flash"
(
    cd "$work/flash"
    cmp plumos-rgb20pro/extlinux.conf extlinux/extlinux.conf
    sha256sum -c "$work/common-files.sha256"
)
umount "$work/flash"
losetup -d "$loop"
loop=

# Only the RN loader blocks and FAT boot configuration may differ.
cmp -n $((0x8000)) /common.img "$partial"
cmp -i $((0x100000)) -n $((0x700000)) /common.img "$partial"
cmp -i $((0xc00000)) -n $((0x400000)) /common.img "$partial"
cmp -i $((4227072 * 512)) /common.img "$partial"
sfdisk --verify "$partial"
mv "$partial" "$name"
gzip -n -1 -c "$name" > "$name.gz.partial"
gzip -t "$name.gz.partial"
mv "$name.gz.partial" "$name.gz"
sha256sum "$name" "$name.gz" > "$name.sha256"
BUILD
