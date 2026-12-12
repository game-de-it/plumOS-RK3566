#!/bin/bash
set -euo pipefail
if [ "$#" -ne 4 ]; then
    echo "Usage: $0 UBOOT_2024_10_TARBALL ROCKNIX_20241120_UBOOT_PATCH_DIRECTORY RN_BOOT_PREFIX OUTPUT.bin" >&2
    exit 2
fi

prototype=$(cd "$(dirname "$0")" && pwd)
absolute_file() { printf '%s/%s\n' "$(cd "$(dirname "$1")" && pwd)" "$(basename "$1")"; }
source=$(absolute_file "$1")
rocknix=$(cd "$2" && pwd)
prefix=$(absolute_file "$3")
output=$(absolute_file "$4")
test ! -e "$output"
image=plumos-rk3566-uboot-tools:ec81d42
if ! docker image inspect "$image" >/dev/null 2>&1; then
    docker build --platform linux/arm64 -t "$image" - < "$prototype/uboot-tools.Dockerfile"
fi

shared=1
if [ "${PLUMOS_MINI_PROBE:-0}" = 1 ]; then shared=0; fi
docker run --rm -i --platform linux/arm64 -v "$source:/source.tar.gz:ro" \
    -e PLUMOS_MINI_SHARED="${PLUMOS_MINI_SHARED:-$shared}" \
    -v "$prototype/patches/rk3566-mini-shared.patch:/mini-shared.patch:ro" \
    -e PLUMOS_MINI_PROBE="${PLUMOS_MINI_PROBE:-0}" \
    -v "$prototype/patches/rk3566-mini-probe.patch:/mini-probe.patch:ro" \
    -v "$rocknix:/rocknix:ro" -v "$prefix:/rn-prefix.bin:ro" \
    -v "$prototype/patches/rk3566-rn-spl-select-fit.patch:/select-fit.patch:ro" \
    -v "$(dirname "$output"):/output" "$image" bash -s -- "$(basename "$output")" <<'BUILD'
set -euo pipefail
printf '%s\n' \
    '6c99df5f9402d05b5a5cfc60f941f0a584d0d9355fce46261bef008487a0f6c4  /source.tar.gz' \
    '01e3eb732d477daab077ddb17c193298ef47f0fb59aff0a0c0692afe7662665a  /rn-prefix.bin' |
    sha256sum -c -
mkdir /tmp/uboot
cd /tmp/uboot
tar -xf /source.tar.gz --strip-components=1
(
    cd /rocknix
    sha256sum -c - <<'PATCHES'
6eff8cc26e5ce027edc976463d86e96de0240ba15fb0b849af55965ded7be7d6  0001-board-rockchip-Convert-Anbernic-RGxx3-to-OF_UPSTREAM.patch
a4031b4bd53c5e9aaab362f933a741bc942aad14822459745465d0bc0c1a2b7e  0002-board-rockchip-Add-vdd_cpu-reg-fixup-for-RGXX3-Serie.patch
75382d31bfb69588b0ba41f19bed2ab3514603aca5eba052e42921f4d7ae5cc3  0003-board-rockchip-Fix-panel-detection-logic-for-mainlin.patch
34c0273cb0051db7bab69770a3bad6df600455d5fb13df0644c2f258dffe6ab6  001-setup-boot-mode.patch
ca4f2bee14f947ea1bf53534b7c56f38a68a3ce9de74a127006bd5da4e59f4e7  003-fix-dtb-and-vs.patch
18b67bd3d2d9d035bd426bf88d706433614bd49bd56add25f2c22800a68cfcb9  004-rgb20pro.patch
PATCHES
) | tee /tmp/patch-list
while read -r file status; do
    patch -p1 < "/rocknix/${file%:}"
done < /tmp/patch-list
patch -p1 < /select-fit.patch
jelos_mib=8
case "$PLUMOS_MINI_SHARED:$PLUMOS_MINI_PROBE" in
    0:0) ;;
    0:1) patch -p1 < /mini-probe.patch ;;
    1:0) patch -F0 -p1 < /mini-shared.patch; jelos_mib=6 ;;
    *) echo "Invalid shared/probe combination" >&2; exit 2 ;;
esac

# The RN RKNS header identifies the original DDR program and its hash.
python3 - <<'PY'
import hashlib
from pathlib import Path
import struct

idb = Path('/rn-prefix.bin').read_bytes()[0x8000:0x100000]
assert idb[:4] == b'RKNS'
entry = 120
packed, = struct.unpack_from('<I', idb, entry)
offset = (packed & 0xffff) * 512
size = (packed >> 16) * 512
ddr = idb[offset:offset + size]
assert len(ddr) == size
assert hashlib.sha256(ddr).digest() == idb[entry + 24:entry + 56]
assert hashlib.sha256(ddr).hexdigest() == '8c9bf50c0d9220fecd13de06e0b69119c4e10efff83b061e3f09995995ffc8b6'
Path('/tmp/rn-ddr.bin').write_bytes(ddr)
PY

export SOURCE_DATE_EPOCH=1732045503
export CROSS_COMPILE=aarch64-linux-gnu-
make anbernic-rgxx3-rk3566_defconfig
grep -qx 'CONFIG_SPL_ADC=y' .config
grep -qx 'CONFIG_SYS_MMCSD_RAW_MODE_U_BOOT_SECTOR=0x4000' .config
make -j4 HOSTCC=gcc HOSTSTRIP=true NO_PYTHON=1 NO_SDL=1 ROCKCHIP_TPL=/tmp/rn-ddr.bin tools spl/u-boot-spl.bin
grep -aFq 'plumOS SPL: RGB20 Pro RN FIT at 4 MiB' spl/u-boot-spl.bin
grep -aFq "plumOS SPL: JELOS FIT at $jelos_mib MiB" spl/u-boot-spl.bin
test "$(fdtget -t s spl/u-boot-spl.dtb /saradc@fe720000 status)" = okay
tools/mkimage -n rk3568 -T rksd -d /tmp/rn-ddr.bin:spl/u-boot-spl.bin /tmp/idbloader.bin
test "$(stat -c %s /tmp/idbloader.bin)" -le $((0x100000 - 0x8000))
cmp -i 2048:34816 -n 59392 /tmp/idbloader.bin /rn-prefix.bin
install -m644 /tmp/idbloader.bin "/output/$1"
BUILD
