#!/bin/bash
# Run in the SD builder. Only copy the pinned components from the donor archives.
set -euo pipefail
prototype=$(cd "$(dirname "$0")" && pwd)
source_dir=$1
work=$2
cd "$source_dir"
mkdir -p "$work/assets/plumos-mini-plus"
vendor=dtbs/4.19.193-51-rockchip-gb2c01b3d79f2/rockchip
extract() {
    tar -xOf "$1" "$2" > "$4"
    printf '%s  %s\n' "$3" "$4" | sha256sum -c -
}
extract mini-runtime.tar flash/Image-usb-sleep c18890e0bc6c439095f5a0f97d0d643ee3019cad94eaed8a459c3dc015f48653 "$work/assets/plumos-mini-plus/Image"
extract mini-boot-live.tar "$vendor/rk3566-gkdmini-pro.dtb" 8e864607d2188d98fdcbc4f3ee961628585c7f7d5c2b10d77a45fee795407781 "$work/lcd.dtb"
extract mini-boot-live.tar "$vendor/overlay/rk3568-fiq-debugger-uart2m0.dtbo" 3bc14efc86f7c89628b07f8f9dea30b15f96c0653fdc7c2f7d90ab6823755754 "$work/fiq.dtbo"
extract mini-boot-live.tar "$vendor/overlay/rk3568-disable-npu.dtbo" ad4566498a89ca15f9aab3b4dc3652be29a4c409db64eaef113ae888092ed09b "$work/npu.dtbo"
extract mini-boot-live.tar overlay-user/mini-plus-sd1-sdr104.dtbo 675bca0f0c8a91db7333010bedac1471222b3dd8ed5d0ef029cb74ec05dcf776 "$work/sd1.dtbo"
# The stored mini PLUS DTB is encoded and decoded by the vendor boot flow.
mkdir -p "$work/assets/$vendor/overlay" "$work/assets/overlay-user"
cp "$work/lcd.dtb" "$work/assets/$vendor/rk3566-gkdmini-pro.dtb"
cp "$work/fiq.dtbo" "$work/assets/$vendor/overlay/rk3568-fiq-debugger-uart2m0.dtbo"
cp "$work/npu.dtbo" "$work/assets/$vendor/overlay/rk3568-disable-npu.dtbo"
cp "$work/sd1.dtbo" "$work/assets/overlay-user/mini-plus-sd1-sdr104.dtbo"
dtc -q -@ -I dts -O dtb -o "$work/assets/overlay-user/gkd-menu-key.dtbo" "$prototype/gkd-bubble-input-overlay.dts"
echo 'a4502186c02622b885e5a4a22605690ceeb87a93a434ee784e296a1bac8c4774  initrd-wifi-adb.gz' | sha256sum -c -
cp initrd-wifi-adb.gz "$work/assets/plumos-mini-plus/initrd.gz"
dd if=mini-release-prefix.bin of="$work/mini.itb" bs=512 skip=16384 count=3586 status=none
python3 "$prototype/normalize-rk3566-legacy-fit.py" "$work/mini.itb"
echo "696f5dd6e3b2f2f2246702c2d76414467c71a0bfebed060d5910a446e4fa13b7  $work/mini.itb" | sha256sum -c -
