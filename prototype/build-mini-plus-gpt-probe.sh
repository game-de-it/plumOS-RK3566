#!/bin/bash
# r7: isolate GPT lookup from fixed-sector loading without rebuilding the FITs.
set -euo pipefail
[ "$#" = 2 ] || { echo "Usage: $0 shared-r5.img output-directory" >&2; exit 2; }
base=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
test -f "$base"
mkdir -p "$2"
out=$(cd "$2" && pwd)
prototype=$(cd "$(dirname "$0")" && pwd)
name=plumOS-RK3566-common-GKD-r7.img
for suffix in '' .partial .sha256; do test ! -e "$out/$name$suffix"; done
docker run --rm -i --platform linux/arm64 \
    -v "$base:/base.img:ro" -v "$out:/out" \
    -v "$prototype/seed/provision-storage:/seed:ro" \
    plumos-rk3566-bubble-tools:ec81d42 bash -s -- "$name" <<'BUILD'
set -euo pipefail
cd /out
img=$1.partial
echo '6cb8320ce7383959def78545a3e99a16fece9c475d2c3525326a9082b70e531e  /base.img' | sha256sum -c -
cp --sparse=always /base.img "$img"
sfdisk -d "$img" > /tmp/original
sed -E '/name="uboot"$/s/start= *16384, size= *8192,/start=12288, size=12288,/' /tmp/original > /tmp/new
sfdisk --wipe never --wipe-partitions never "$img" < /tmp/new
sfdisk --verify "$img"
sfdisk -d "$img" > /tmp/actual
sed -E 's/ +/ /g;s/= /=/g' /tmp/new > /tmp/expected
sed -E 's/ +/ /g;s/= /=/g' /tmp/actual | diff -u /tmp/expected -
grep -q 'start=12288, size=12288, .*name="uboot"' /tmp/expected

# Edit only the offline seed ext4 partition, without mounting host devices.
file=/plumos-rk3566/provision/provision-storage
dd if="$img" of=/tmp/seed.ext4 bs=1M skip=2064 count=32 status=none
debugfs -R "cat $file" /tmp/seed.ext4 | cmp - /seed
sed "s/'16384:8192'/'12288:12288'/" /seed > /tmp/provision
grep -q "'12288:12288'" /tmp/provision
chmod 755 /tmp/provision
debugfs -w -f - /tmp/seed.ext4 <<PATCH
rm $file
write /tmp/provision $file
PATCH
debugfs -R "cat $file" /tmp/seed.ext4 | cmp - /tmp/provision
debugfs -R "stat $file" /tmp/seed.ext4 | grep 'Mode:  *0755'
e2fsck -fn /tmp/seed.ext4
dd if=/tmp/seed.ext4 of="$img" bs=1M seek=2064 conv=notrunc status=none
# All raw boot payloads and the entire FAT volume must match r5.
cmp -i 17408 -n $((2064*1024*1024-17408)) /base.img "$img"
dd if="$img" bs=1M skip=2064 count=32 status=none | cmp - /tmp/seed.ext4
test "$(stat -c %s "$img")" = "$(stat -c %s /base.img)"
mv "$img" "$1"
sha256sum "$1" > "$1.sha256"
BUILD
