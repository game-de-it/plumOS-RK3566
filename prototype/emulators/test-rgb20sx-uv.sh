#!/bin/sh
# Exercise board isolation without loading a module.
set -eu
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
export PLUMOS_ROOT="$t" PLUMOS_RUNTIME_ROOT="$t" PATH="$t/bin:$PATH"
mkdir -p "$t/bin" "$t/config/system"
printf '%s\n' '#!/bin/sh' 'echo "$MODEL"' >"$t/bin/plumos-board-model"
printf '%s\n' '#!/bin/sh' 'echo 4.19.172' >"$t/bin/uname"
printf '%s\n' '#!/bin/sh' 'touch "$PLUMOS_ROOT/unexpected"' >"$t/bin/insmod"
chmod +x "$t/bin/"*
sed -e "s|^module=.*|module=$t/module|" -e "s|^active=.*|active=$t/active|" \
    -e "s|/proc/config.gz|$t/config.gz|;s|/flash/|$t/|" "$(dirname "$0")/rgb20sx-uv" >"$t/helper"
echo test >"$t/module"
echo unexpected | gzip >"$t/config.gz"
export MODEL='Powkiddy RGB20SX'
echo 'Powkiddy RGB30' >"$t/board-model"
if sh "$t/helper" L3; then exit 1; fi
echo "$MODEL" >"$t/board-model"
if MODEL='Powkiddy RGB30' sh "$t/helper" L3; then exit 1; fi
test "$(sh "$t/helper" status)" = 'OFF OFF'
for level in L1 L2 L3 OFF; do
    test "$(sh "$t/helper" "$level")" = "OFF $level"
    test "$(sh "$t/helper" status)" = "OFF $level"
    rm -f "$t/sx-uv-boot"
    if [ "$level" = OFF ]; then sh "$t/helper" boot
    elif sh "$t/helper" boot; then exit 1
    fi
done
test ! -e "$t/unexpected"
# A stock boot followed by a settings edit and FE restart must stay stock.
sh "$t/helper" L3 >/dev/null
sh "$t/helper" boot
rm "$t/sx-uv-boot"
touch "$t/RGB20SX-UV-OFF.TXT"
sh "$t/helper" boot
rm "$t/RGB20SX-UV-OFF.TXT" "$t/sx-uv-boot"
# An SX setting on a shared card must not apply to RGB30.
echo 'Powkiddy RGB30' >"$t/board-model"
if sh "$t/helper" boot; then exit 1; fi
echo "$MODEL" >"$t/board-model"
if MODEL='Powkiddy RGB30' sh "$t/helper" boot; then exit 1; fi
test ! -e "$t/unexpected"
# Simulate the known config, then a choice change while L3 is active.
hash=$(gzip -dc "$t/config.gz" | sha256sum | cut -d' ' -f1)
sed "s/b9b8c377dbeded70b404bd5460390660014d0b9bc2b03c0ba72491800f6794fd/$hash/" "$t/helper" >"$t/known"
sh "$t/known" boot
test -e "$t/unexpected"
echo 3 >"$t/active"
test "$(sh "$t/known" OFF)" = 'L3 OFF'
test "$(sh "$t/known" status)" = 'L3 OFF'
