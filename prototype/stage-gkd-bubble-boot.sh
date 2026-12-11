#!/bin/bash
set -euo pipefail
bundle=$1
output=$2
prototype=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
vendor=dtbs/4.19.193-51-rockchip-gb2c01b3d79f2/rockchip

extract() {
    local member=$1 digest=$2 target=$3
    tar -xOf "$bundle" "$member" >"$target"
    printf '%s  %s\n' "$digest" "$target" | sha256sum -c -
}

mkdir -p "$output" "$work/initrd"
extract Image a6674c54976bf1bea36891bdb7f7a17c6f895437973adbda78fa7556570bfaab "$output/Image"
extract "$vendor/rk3566-gkd-geek-bbg.dtb" 72be2b2295fd55ea71dd057248b875b082d1db57d8f706de319a6aea94683ec2 "$work/lcd.dtb"
extract "$vendor/rk3566-gkd-geek-bbg-hdmi.dtb" fc063d74d4c30bdcb9614381ef5e53b16f572344888656ab205da94c5d787b40 "$work/hdmi.dtb"
extract "$vendor/overlay/rk3568-fiq-debugger-uart2m0.dtbo" 3bc14efc86f7c89628b07f8f9dea30b15f96c0653fdc7c2f7d90ab6823755754 "$work/fiq.dtbo"
extract "$vendor/overlay/rk3568-disable-npu.dtbo" ad4566498a89ca15f9aab3b4dc3652be29a4c409db64eaef113ae888092ed09b "$work/npu.dtbo"
extract initramfs-rk3566-gkd-transport-v2.cpio.gz beccebed5747c5d7fe5c18f4dd29637eef0e018d7417d3a919f1b240ef959c36 "$work/vendor-initrd.gz"
dtc -q -@ -I dts -O dtb -o "$work/input.dtbo" "$prototype/gkd-bubble-input-overlay.dts"
for connector in lcd hdmi; do
    fdtoverlay -i "$work/$connector.dtb" -o "$output/$connector.dtb" \
        "$work/fiq.dtbo" "$work/npu.dtbo" "$work/input.dtbo"
    dtb=$output/$connector.dtb
    test "$(fdtget -t s "$dtb" / model)" = 'GameKiddy GKD Geek'
    test "$(fdtget -t s "$dtb" /dmc compatible)" = 'rockchip,rk3568-dmc'
    test "$(fdtget -t s "$dtb" /dmc status)" = disabled
    fdtput -t s "$dtb" /dmc status okay
    test "$(fdtget -t s "$dtb" /dmc status)" = okay
done

(
    cd "$work/initrd"
    gzip -dc "$work/vendor-initrd.gz" | cpio -id --quiet
    install -m755 "$prototype/boot-system/gkd-common-init" init
    for applet in mkdir mount mv rm sync umount; do
        ln -sf busybox "bin/$applet"
    done
    sh -n init
    find . -print | LC_ALL=C sort | cpio --quiet -o -H newc | gzip -n
) >"$output/initrd.gz"
gzip -t "$output/initrd.gz"
