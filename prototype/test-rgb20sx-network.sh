#!/bin/sh
# Run the actual board probe and network wrapper on synthetic bus fixtures.
set -eu
src=$(dirname "$0")/system/usr/lib/plumos-353m/frontend/bin
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export PLUMOS_ROOT=$work PLUMOS_RUNTIME_ROOT=$work/run
mkdir -p "$work/bin" "$work/config/system" "$work/sys/bus/sdio/devices/1" \
    "$work/sys/bus/i2c/devices/0-0040" "$work/sys/class/net" "$work/run"
for f in plumos-board-model plumos-network-control; do
    sed -e "s|/proc/device-tree/model|$work/model|g" -e "s|/sys/|$work/sys/|g" \
        "$src/$f" >"$work/bin/$f"
done
cd "$work"
echo '{"wifi_enabled":true}' >config/system/settings.json
for tool in flock plumos-network-control-bubble; do
    printf '#!/bin/sh\nexit 0\n' >"bin/$tool"
done
cat >bin/insmod <<'END'
#!/bin/sh
echo "${0##*/}" >>calls
mkdir -p "$PLUMOS_ROOT/sys/class/net/wlan0"
END
cp bin/insmod bin/modprobe
chmod +x bin/*
export PATH="$work/bin:$PATH"
check() {
    printf '%s\000' "$1" >model
    echo "$2" >sys/bus/i2c/devices/0-0040/name
    echo "sdio:c07v024Cd$3" >sys/bus/sdio/devices/1/modalias
    test "$(plumos-board-model)" = "$4"
    rm -f calls
    plumos-network-control --boot
    test "$(cat calls)" = "$5"
    rmdir sys/class/net/wlan0
}
rgb='Powkiddy RGB30'
check "$rgb" missing C821 "$rgb" modprobe
check "$rgb" fan53555 C821 "$rgb" modprobe
check "$rgb" missing D723 "$rgb" modprobe
check "$rgb" fan53555 D724 "$rgb" modprobe
check 'Powkiddy RGB10 Max 3' fan53555 D723 'Powkiddy RGB10 Max 3' insmod
check "$rgb" fan53555 D723 'Powkiddy RGB20SX' insmod
# Same SDIO ID must only select the E5 Plus module on its matching BSP.
printf '#!/bin/sh\necho 4.19.219+\n' >bin/uname
chmod +x bin/uname
check 'GameMT E5 Plus' missing B733 'GameMT E5 Plus' insmod
check "$rgb" fan53555 B733 "$rgb" modprobe
rm calls
echo '{"wifi_enabled":false}' >config/system/settings.json
plumos-network-control --boot
test ! -e calls
rm sys/bus/sdio/devices/1/modalias
test "$(plumos-board-model)" = "$rgb"
echo 'RGB20SX board and Wi-Fi checks passed'
