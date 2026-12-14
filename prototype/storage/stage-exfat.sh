#!/bin/bash
# Only ship the ARM64 checker and its notice. Keep both in runtime update roots.
set -euo pipefail
dest=$1
mkdir -p "$dest/bin" "$dest/licenses"
dest=$(cd "$dest" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
curl -fsSL --retry 3 https://deb.debian.org/debian/pool/main/e/exfatprogs/exfatprogs_1.2.0-1+deb12u1_arm64.deb -o tools.deb
echo 'a92744fd81cffee2208aaa057a9875297d5ac271dffeee54c8a2097e8e0cf94e  tools.deb' | shasum -a 256 -c -
docker run --rm --platform linux/arm64 --network none -v "$PWD/tools.deb:/tools.deb:ro" -v "$dest:/dst" \
    plumos-rk3566-bubble-tools:ec81d42 bash -ec '
    dpkg-deb -x /tools.deb /tmp/tools
    install -m755 /tmp/tools/usr/sbin/fsck.exfat /dst/bin/fsck.exfat
    install -m644 /tmp/tools/usr/share/doc/exfatprogs/copyright /dst/licenses/exfatprogs.copyright'
