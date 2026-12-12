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
    -e "s|/proc/config.gz|$t/config.gz|" "$(dirname "$0")/rgb20sx-uv" >"$t/helper"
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
    if [ "$level" = OFF ]; then sh "$t/helper" start
    elif sh "$t/helper" start; then exit 1
    fi
done
test ! -e "$t/unexpected"
