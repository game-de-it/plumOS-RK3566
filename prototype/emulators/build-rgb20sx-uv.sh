#!/bin/bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
sources=${PLUMOS_JELOS_SOURCES:-$here/../../output/jelos-20240206-sources}
src=$(cd "$sources" && pwd)
dest=$(cd "$(dirname "$1")" && pwd)
name=$(basename "$1")
docker run --rm --platform linux/arm64 -v "$src:/sources:ro" -v "$here:/module:ro" -v "$dest:/out" \
  --entrypoint bash plumos-rk3566-uboot-tools:ec81d42 -ec '
set -eu
ln -sf /usr/bin/python3 /usr/local/bin/python
mkdir -p /tmp/{kernel,build,uv}
cd /sources
tarball=rk356x-kernel-c741d56477939654bb4056be240f93d1ad1ae91e.tar.gz
config=distribution/projects/Rockchip/devices/RK3566/linux/linux.aarch64.conf
echo "5756ba522bb3847a6d1c249d12a8e8118bfb8479e841f47c5a9e83f8532f7a6f  $tarball" | sha256sum -c -
echo "efa2becf88f10a2ddc163e84a6dbed0423d99276bd0f66e7cd4c08c15eade44e  $config" | sha256sum -c -
tar xzf "$tarball" --strip-components=1 -C /tmp/kernel
cp "$config" /tmp/build/.config
cd /tmp/kernel
make ARCH=arm64 O=/tmp/build -j6 olddefconfig modules_prepare
cp /module/rgb20sx_uv.c /tmp/uv/
echo "obj-m := rgb20sx_uv.o" >/tmp/uv/Makefile
make ARCH=arm64 O=/tmp/build M=/tmp/uv EXTRA_CFLAGS=-I/tmp/kernel modules
strip --strip-debug -o "/out/$1" /tmp/uv/rgb20sx_uv.ko
' bash "$name"
