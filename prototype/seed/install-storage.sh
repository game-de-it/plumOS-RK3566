#!/bin/bash
# Shared by the common image and board bring-up images in Docker.
set -euo pipefail
work=$1
base="$work/storage/plumos-rk3566"
mkdir -p "$base/system" "$base/provision"
install -m 755 /prototype/boot-system/boot-system "$base/system/"
install -m 755 /prototype/seed/{provision-storage,start-storage} "$work/boot-splash" /usr/sbin/sfdisk "$base/provision/"
mkdir "$base/provision/lib"
for library in libfdisk.so.1 libsmartcols.so.1 libtinfo.so.6 libreadline.so.8 libuuid.so.1 libblkid.so.1; do
    cp -L "/lib/aarch64-linux-gnu/$library" "$base/provision/lib/$library"
done
mkdir "$base/provision/licenses"
for package in fdisk libfdisk1 libsmartcols1 libtinfo6 libreadline8 libuuid1 libblkid1; do
    cp -L "/usr/share/doc/$package/copyright" "$base/provision/licenses/$package.copyright"
done
install -m 644 /splash/provision-{start,error}.xrgb "$base/provision/"
printf '%s\n' 'plumOS-RK3566 storage v1' > "$base/provision/seed"
