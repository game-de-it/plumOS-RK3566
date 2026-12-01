#!/bin/bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 OUTPUT_DIRECTORY" >&2
    exit 2
fi
mkdir -p "$1"
destination=$(cd "$1" && pwd)
docker run --rm -i --platform linux/arm64 -v "$destination:/out" \
    plumos-rk3566-bubble-tools:ec81d42 bash -s <<'BUILD'
set -euo pipefail
revision=df26244eb0c3991df319d4276ab80e8c0bf91f64
work=$(mktemp -d)
git init -q "$work"
git -C "$work" fetch -q --depth=1 https://github.com/JustEnoughLinuxOS/linux-rga.git "$revision"
git -C "$work" checkout -q --detach FETCH_HEAD
test "$(git -C "$work" rev-parse HEAD)" = "$revision"
# Use the JELOS RGA2 API with the libc and C++ ABI shipped by plumOS.
sed -i '/^current_time=/c\current_time=$commit_time' "$work/genversion.sh"
sed -i '/replace_string/s/\[//; /replace_string/s/\]//' "$work/meson.build"
meson setup "$work/build" "$work" --buildtype=release -Dlibdrm=true
meson compile -C "$work/build"
for symbol in c_RkRgaInit c_RkRgaDeInit c_RkRgaBlit; do
    nm -D "$work/build/librga.so.2.1.0" | grep -E " [TW] $symbol\$"
done
install -m644 "$work/build/librga.so.2.1.0" /out/librga.so.2
BUILD
