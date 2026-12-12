#!/bin/bash
# Exercise the shared U-Boot script branches with mocked loads, without a board.
set -eo pipefail
cd "$(dirname "$0")/boot-system"
script=$(mktemp)
trap 'rm -f "$script"' EXIT
sed '/^# INSERT_MINI_BOOT$/r gkd-mini-plus-boot.cmd' gkd-mini-plus-select.cmd >"$script"
cat gkd-vendor-boot.cmd >>"$script"

simulate() (
    board=$1 devtype=mmc devnum=1 hdmi_detect=$2 fdtcontroladdr=0x100 model=$3
    kernel_addr_r=1 fdt_addr_r=2 ramdisk_addr_r=3
    setenv() { export "$1=$2"; }
    fdt() { if [ "$2" = value ]; then mini_model=$model; fi; }
    load() { echo "$4"; }
    booti() { echo Boot; exit 0; }
    . "$script"
)

for model in 'GameKiddy GKDmini PRO UBOOT' 'GameKiddy GKDmini PRO UBOOT-1'; do
    mini=$(simulate odroid-m1 '' "$model")
    grep -Fxq '/plumos-mini-plus/Image' <<<"$mini"
    grep -Fxq '/overlay-user/gkd-menu-key.dtbo' <<<"$mini"
    grep -Fxq Boot <<<"$mini"
    simulate odroid-m1 yes "$model" | grep -Fx '/plumos-gkd/hdmi.dtb'
    simulate odroid-m1 no "$model" | grep -Fx '/plumos-gkd/lcd.dtb'
    test -z "$(simulate other '' "$model")"
done
test -z "$(simulate odroid-m1 '' unknown)"
