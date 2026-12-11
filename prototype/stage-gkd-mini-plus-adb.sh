#!/bin/bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
    echo "Usage: $0 MINI_PLUS_INITRD STOCK_USB_MODULES OUTPUT_INITRD" >&2
    exit 2
fi

absolute_file() { printf '%s/%s\n' "$(cd "$(dirname "$1")" && pwd)" "$(basename "$1")"; }
input=$(absolute_file "$1")
modules=$(cd "$2" && pwd)
output=$(absolute_file "$3")
test ! -e "$output" && test ! -e "$output.partial"
work=$(mktemp -d)
trap 'rm -rf "$work"; rm -f "$output.partial"' EXIT

cd "$work"
gzip -dc "$input" | cpio -id --quiet
grep -Fq 'GameKiddy GKDmini PRO' init
test ! -e mini-usb
mkdir mini-usb

# These modules come from the GKD mini PLUS stock SYSTEM. The Bubble kernel
# reports the same release string but uses a different module ABI.
while read -r digest module; do
    printf '%s  %s\n' "$digest" "$modules/$module" | sha256sum -c -
    install -m 644 "$modules/$module" "mini-usb/$module"
    printf '%s\n' "$module" >> mini-usb/load-order.txt
done <<'MODULES'
5a1c482cf9576675b272a915786b9437cec3129fbd6c8b8fdd3f000490be5e83 udc-core.ko
2ce80fcf865795f6f64c37558b39745bcb7c1994a5883160ae509366f08bee80 dwc3.ko
cb8da0bfc163e076d566c6281937efc296b3eb3dab7d226a0ddc47777a1ad1e7 dwc3-of-simple.ko
c7f76f589e54e379c486e721603ac726c9c4f6afa306820fe74f917903305e00 libcomposite.ko
f023a051570fedf14a9f27b7b9a38838ce4c58f7a3674e5bf296b5063cd6771d usb_f_fs.ko
MODULES

python3 - <<'PY'
from pathlib import Path

init = Path('init')
source = init.read_text()
anchor = 'for fs in /dev /proc /sys /flash /storage; do\n'
assert source.count(anchor) == 1
load = '''while IFS= read -r module; do
    "$bb" insmod "/mini-usb/$module" ||
        echo "plumOS GKD mini PLUS: unable to load $module" >&2
done </mini-usb/load-order.txt

'''
init.write_text(source.replace(anchor, load + anchor))
PY
sh -n init
find . -print | LC_ALL=C sort | cpio --quiet -o -H newc | gzip -n > "$output.partial"
gzip -t "$output.partial"
mv "$output.partial" "$output"
