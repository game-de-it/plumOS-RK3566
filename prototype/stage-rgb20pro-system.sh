#!/bin/bash
# Prepare the native RK3566 SYSTEM for the RN kernel's built-in initramfs.
set -euo pipefail
if [ "$#" != 3 ]; then
    echo "Usage: $0 RK3566_SYSTEM RN_MODULE_DIRECTORY OUTPUT_SYSTEM" >&2
    exit 2
fi
prototype=$(cd "$(dirname "$0")" && pwd)
source_system=$1
modules=$(cd "$2" && pwd)
output=$3
test ! -e "$output"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
root=$work/root
payload=$root/usr/lib/plumos-353m

(cd "$modules" && sha256sum -c SHA256SUMS)
(cd "$modules" && printf '%s\n' 'd962dc6321e7fbe022495dd35a56e20265096f8a3a549c301563312dce76bfea  mali_kbase.ko' | sha256sum -c -)
for module in rocknix-singleadc-joypad libcomposite usb_f_fs rfkill cfg80211 8723ds mali_kbase; do
    test "$(modinfo -F vermagic "$modules/$module.ko")" = '6.11.4 SMP preempt mod_unload aarch64'
done

unsquashfs -quiet -no-progress -d "$root" "$source_system"
grep -qx 'plumOS-RK3566 native userspace' "$payload/native-system"
install -m755 "$prototype/boot-system/"{init,rgb20pro-start} "$payload/"
install -m755 "$prototype/system/usr/lib/plumos-353m/start-adb" "$payload/"
install -m755 "$prototype/emulators/plumos-rk3566-audio-route" "$payload/frontend/bin/"
# Keep the normalized launcher and verify both plugin hashes before repacking.
audio="$payload/frontend/bin/plumos-audio-output"
test -x "$audio"
for abi in alsa-lib alsa-lib-armhf; do
    digest=$(sha256sum "$payload/frontend/lib/$abi/libasound_module_pcm_plumos_hotplug.so")
    grep -Fq "'${digest%% *}'" "$audio"
done
install -d "$payload/hardware/rgb20pro/6.11.4"
install -m644 "$modules/"*.ko "$payload/hardware/rgb20pro/6.11.4/"
for file in regulatory.db regulatory.db.p7s; do
    [ ! -s "$modules/$file" ] || install -Dm644 "$modules/$file" "$root/lib/firmware/6.11.4/$file"
done

# RN's built-in /init checks the matching module directory, then passes
# control to this exact path after mounting /flash, /storage and /sysroot.
module_tree=$root/usr/lib/kernel-overlays/base/lib/modules
mkdir -p "$module_tree"
# Older repacks followed an existing directory link and nested a second link.
link=../../../../plumos-353m/hardware/rgb20pro/6.11.4
nested=$payload/hardware/rgb20pro/6.11.4/6.11.4
if [ -L "$nested" ] && [ "$(readlink "$nested")" = "$link" ]; then
    rm "$nested"
fi
ln -sfnT "$link" "$module_tree/6.11.4"
test ! -L "$nested"
test -d "$module_tree/6.11.4"
test "$(readlink "$root/usr/lib/systemd/systemd")" = ../plumos-353m/init
test -x "$root/usr/lib/systemd/systemd"

for file in init rgb20pro-start start-adb; do chroot "$root" /bin/sh -n "/usr/lib/plumos-353m/$file"; done
chroot "$root" /usr/lib/plumos-353m/frontend/bin/plumos-controller-ui --help >/dev/null
mksquashfs "$root" "$output" -noappend -all-root -comp lzo -b 524288 -no-xattrs -no-progress
