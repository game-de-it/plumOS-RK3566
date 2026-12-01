#!/bin/sh
set -eu

output=${1:?Output DTB is required}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# KNULLI's RK3566 BSP build uses this board tree on RG-ARC-S. It uses
# the Rockchip 4.19 bindings shared with the existing plumOS kernel.
revision=3e709e40909016fdf4394d56544ab86a3bd5603d
curl -fsSL --retry 3 "https://raw.githubusercontent.com/RetroGFX/rk356x-kernel/$revision/arch/arm64/boot/dts/rockchip/rk3566-rg-arc-linux.dts" -o "$work/arc.dts"
printf '%s  %s\n' 7df07f00bfd9befca9ea88b7439e08a711acb9ca35bb102f7c075edd1b9ade52 "$work/arc.dts" | sha256sum -c -
dtc -q -I dts -O dtb -o "$work/arc.dtb" "$work/arc.dts"

test "$(fdtget -t s "$work/arc.dtb" / model)" = 'Anbernic RG ARC'
test "$(fdtget -t s "$work/arc.dtb" /aliases mmc1)" = /dwmmc@fe2b0000
test "$(fdtget -t s "$work/arc.dtb" /aliases mmc2)" = /dwmmc@fe2c0000
test "$(fdtget -t s "$work/arc.dtb" /dwmmc@fe2b0000 status)" = okay
test "$(fdtget -t s "$work/arc.dtb" /dwmmc@fe2c0000 status)" = okay
test "$(fdtget -t s "$work/arc.dtb" /sdhci@fe310000 status)" = disabled
install -m 644 "$work/arc.dtb" "$output"
