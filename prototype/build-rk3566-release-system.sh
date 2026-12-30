#!/bin/bash
# Repack a tested RK3566 SYSTEM with the current frontend and runtime names.
set -euo pipefail

if [ "$#" -lt 4 ] || [ "$#" -gt 5 ]; then
    echo "Usage: $0 BASE_SYSTEM BUBBLE_GIT RELEASE_VERSION NEW_OUTPUT_DIRECTORY [REBUILT_RETROARCH]" >&2
    exit 2
fi
prototype=$(cd "$(dirname "$0")" && pwd)
base=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
upstream=$2
version=$3
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 2
mkdir "$4"
out=$(cd "$4" && pwd)
work=$(mktemp -d "$out/work.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
revision=ec81d42c0c2c39e7a32973bfe4df9b3027512a5d
if [ "$#" -eq 5 ]; then
    install -m755 "$5" "$work/retroarch"
fi
if [ -n "${PLUMOS_PPSSPP_BUILD:-}" ]; then
    install -m755 "$PLUMOS_PPSSPP_BUILD" "$work/PPSSPPSDL"
fi
if [ -n "${PLUMOS_PPSSPP20_BUILD:-}" ]; then
    cp -a "$PLUMOS_PPSSPP20_BUILD" "$work/ppsspp-2.0"
else
    "$prototype/emulators/build-ppsspp-2.0.sh" "$work/ppsspp20-build"
    mv "$work/ppsspp20-build/runtime" "$work/ppsspp-2.0"
fi
if [ -n "${PLUMOS_PANEL_SDL2_BUILD:-}" ]; then
    install -m755 "$PLUMOS_PANEL_SDL2_BUILD" "$work/panel-sdl2.so"
fi
if [ -n "${PLUMOS_PANEL_RGA_BUILD:-}" ]; then
    install -m644 "$PLUMOS_PANEL_RGA_BUILD" "$work/panel-rga.so"
fi
if [ -n "${PLUMOS_PICOARCH_BUILD:-}" ]; then
    install -m755 "$PLUMOS_PICOARCH_BUILD" "$work/picoarch"
fi
# Rebuild the ARM32 display integration even when the base predates this layout fix.
bash "$prototype/emulators/prepare-bubble-source.sh" "$upstream" "$work/drastic-src"
drastic_tools=${PLUMOS_DRASTIC_TOOLS_IMAGE:-plumos-rk3566-bubble-core-tools:ec81d42}
if [ -z "${PLUMOS_DRASTIC_TOOLS_IMAGE:-}" ] && ! docker image inspect "$drastic_tools" >/dev/null 2>&1; then
    docker build --platform linux/arm64 -t "$drastic_tools" "$work/drastic-src/docker/plumos-bubble-core-tools"
fi
docker run --rm --platform linux/arm64 -v "$work/drastic-src:/work" -w /work "$drastic_tools" \
    ./scripts/build-drastic-bubble.sh
install -m644 "$work/drastic-src/output/drastic/bubble/lib/libSDL2-2.0.so.0" "$work/drastic-sdl.so"
install -m755 "$work/drastic-src/output/drastic/bubble/runner" "$work/drastic-runner"
rm -rf "$work/drastic-src"
if [ -n "${PLUMOS_DRASTIC_RUNNER_BUILD:-}" ]; then
    install -m755 "$PLUMOS_DRASTIC_RUNNER_BUILD" "$work/drastic-runner"
fi
# The base SYSTEM may predate the portrait-panel renderer in the standalone apps.
if [ -n "${PLUMOS_E5PLUS_BOOT:-}" ] && [ -z "${PLUMOS_APPS_BUILD:-}" ]; then
    PLUMOS_APPS_BUILD="$work/e5-apps"
    bash "$prototype/stage-bubble-apps.sh" "$upstream" "$revision" \
        plumos-rk3566-bubble-tools:ec81d42 "$work/e5-apps-source" "$PLUMOS_APPS_BUILD"
    mv "$work/e5-apps-source/music" "$work/music"
else
    # Cached app bundles may contain the old player and its incompatible ABI.
    bash "$prototype/music/build.sh" "$work/music" "$upstream"
fi
if [ -n "${PLUMOS_APPS_BUILD:-}" ]; then
    install -m755 "$PLUMOS_APPS_BUILD/apps/nextcommander/bin/NextCommander" "$work/NextCommander"
    install -m755 "$PLUMOS_APPS_BUILD/bin/plumos-ggfe" "$work/plumos-ggfe"
fi
if [ -n "${PLUMOS_FLYCAST_MALISX2_BUILD:-}" ]; then
    install -m755 "$PLUMOS_FLYCAST_MALISX2_BUILD/retroarch-vulkan" "$work/"
    install -m644 "$PLUMOS_FLYCAST_MALISX2_BUILD/flycast_malisx2_libretro.so" "$work/"
fi
if [ -n "${PLUMOS_RETROARCH_VULKAN_BUILD:-}" ]; then
    install -m755 "$PLUMOS_RETROARCH_VULKAN_BUILD" "$work/retroarch-vulkan"
fi
bash "$prototype/emulators/build-yabanjin.sh" "$work/yabanjin"
"$prototype/emulators/build-core-updates.sh" "$upstream" "$work/core-updates"
if [ -n "${PLUMOS_SWANSTATION_MALISX2_BUILD:-}" ]; then
    install -m644 "$PLUMOS_SWANSTATION_MALISX2_BUILD/swanstation_malisx2_libretro.so" "$work/"
    install -m644 "$PLUMOS_SWANSTATION_MALISX2_BUILD/SwanStation-MaliSX2-LICENSE" "$work/"
fi
if [ -n "${PLUMOS_N64_MALISX2_BUILD:-}" ]; then
    install -m644 "$PLUMOS_N64_MALISX2_BUILD/mupen64plus_next_malisx2_libretro.so" "$work/"
    install -m644 "$PLUMOS_N64_MALISX2_BUILD/Mupen64Plus-Next-MaliSX2-LICENSE" "$work/"
fi
if [ -n "${PLUMOS_PARALLEL_N64_VULKAN_BUILD:-}" ]; then
    install -m644 "$PLUMOS_PARALLEL_N64_VULKAN_BUILD/parallel_n64_malisx2_libretro.so" "$work/"
    install -m644 "$PLUMOS_PARALLEL_N64_VULKAN_BUILD/ParaLLEl-N64-Vulkan-LICENSE" "$work/"
fi
if [ -n "${PLUMOS_ARES_N64_BUILD:-}" ]; then
    install -m644 "$PLUMOS_ARES_N64_BUILD/ares_n64_libretro.so" "$work/"
    install -m644 "$PLUMOS_ARES_N64_BUILD/ares-N64-LICENSE" "$work/"
fi
if [ -n "${PLUMOS_MAME2010_BUILD:-}" ]; then
    install -m644 "$PLUMOS_MAME2010_BUILD/mame2010_libretro.so" "$work/"
    install -m644 "$PLUMOS_MAME2010_BUILD/MAME2010-LICENSE" "$work/"
fi
if [ -n "${PLUMOS_FLYCAST2021_BUILD:-}" ]; then
    install -m644 "$PLUMOS_FLYCAST2021_BUILD/flycast2021_libretro.so" "$work/"
    install -m644 "$PLUMOS_FLYCAST2021_BUILD/Flycast2021-LICENSE" "$work/"
fi
if [ -n "${PLUMOS_ARMSX2_BUILD:-}" ]; then
    cp -a "$PLUMOS_ARMSX2_BUILD" "$work/armsx2"
fi
if [ -n "${PLUMOS_YABASANSHIRO_PIRRY_BUILD:-}" ]; then
    cp -a "$PLUMOS_YABASANSHIRO_PIRRY_BUILD" "$work/yabasanshiro-pirry"
else
    # Earlier SYSTEMs can contain the same upstream revision with a different SH-2 patch.
    bash "$prototype/emulators/build-yabasanshiro-pirry.sh" "$work/yabasanshiro-pirry"
fi
if [ -n "${PLUMOS_YABASANSHIRO_BUILD:-}" ]; then
    install -m755 "$PLUMOS_YABASANSHIRO_BUILD" "$work/yabasanshiro"
fi
if [ -n "${PLUMOS_MUPEN64PLUS_GLIDEN64_BUILD:-}" ]; then
    cp -a "$PLUMOS_MUPEN64PLUS_GLIDEN64_BUILD" "$work/mupen64plus-gliden64"
fi
"$prototype/emulators/build-rgb20sx-uv.sh" "$work/rgb20sx_uv.ko"
if [ -n "${PLUMOS_E5PLUS_BOOT:-}" ]; then
    install -m644 "$PLUMOS_E5PLUS_BOOT/8733bs.ko" "$work/8733bs.ko"
fi
mkdir "$work/source"
git -C "$upstream" archive "$revision" src/frontend src/services/plumos_bubble_volume_keys.c \
    package/frontend-bubble/plumos \
    package/network-services-bubble/plumos/bin/plumos-network-services \
    scripts/build-bubble-update-package.py | tar -xf - -C "$work/source"
"$prototype/prepare-rk3566-frontend.sh" "$work/source"
bash "$prototype/update/build-display.sh" "$work"
"$prototype/build-frontend-docker.sh" "$work" "$work/source/src/frontend"
"$prototype/emulators/build-audio-router.sh" "$work/audio"
sed -f "$prototype/update/configure-rk3566-update.sed" \
    "$work/source/scripts/build-bubble-update-package.py" > "$out/build-runtime-update.py"
chmod 755 "$out/build-runtime-update.py"
install -m644 "$prototype/update/wrap-023.py" "$prototype/update/handoff.py" "$out/"

bash "$prototype/muse/prepare.sh" "$work/muse" "$upstream"
bash "$prototype/storage/stage-exfat.sh" "$work/exfat"
docker run --rm -i --platform linux/arm64 \
    -v "$base:/base:ro" -v "$prototype:/prototype:ro" \
    -v "$work:/build:ro" -v "$out:/out" \
    plumos-rk3566-runtime-tools:ec81d42 bash -s -- "$version" <<'BUILD'
set -euo pipefail
root=$(mktemp -d)
unsquashfs -quiet -no-progress -d "$root" /base
payload=$root/usr/lib/plumos-353m
frontend=$payload/frontend
cp -a /build/exfat/. "$frontend/"
if [ -f /build/8733bs.ko ]; then
    echo "ee822a18b01f492351ced40be52117d0ce7d62e5a30d7cb9ce81cbd53b88c8f9  /build/8733bs.ko" | sha256sum -c -
    install -Dm644 /build/8733bs.ko "$payload/hardware/e5plus/4.19.219+/8733bs.ko"
    # The stock E5P initramfs checks this path before switching to native init.
    tree=$root/usr/lib/kernel-overlays/base/lib/modules
    mkdir -p "$tree"
    ln -sfnT ../../../../plumos-353m/hardware/e5plus/4.19.219+ "$tree/4.19.219+"
    test -s "$tree/4.19.219+/8733bs.ko"
    test "$(readlink "$root/usr/lib/systemd/systemd")" = ../plumos-353m/init
fi
install -Dm644 /build/rgb20sx_uv.ko "$payload/hardware/rgb20sx/rgb20sx_uv.ko"
cp -a /build/audio/lib/. "$frontend/lib/"
grep -qx 'plumOS-RK3566 native userspace' "$payload/native-system"
cc -O2 -Wall -Wextra -o "$frontend/bin/plumos-volume-keys" /build/source/src/services/plumos_bubble_volume_keys.c
for program in plumos-controller-ui plumos-library-scan plumos-text-ui plumos-frontend; do
    install -m755 "/build/compiled/$program" "$frontend/bin/$program"
done
install -m755 /prototype/system/usr/lib/plumos-353m/frontend/bin/plumos-power-menu-overlay "$frontend/bin/"
install -m755 /build/plumos-update-display "$frontend/bin/"
install -m644 /prototype/backup/sd2.py "$frontend/bin/sd2.py"
install -m644 /prototype/update/online.py "$frontend/bin/online.py"
install -m644 /build/source/package/frontend-bubble/plumos/share/frontend/lang/*.lang \
    "$frontend/share/frontend/lang/"
if [ -f /build/retroarch ]; then
    install -m755 /build/retroarch "$frontend/bin/retroarch"
    digest=$(sha256sum /build/retroarch | cut -d ' ' -f 1)
    sed -i "s|^[[:xdigit:]]\{64\}  bin/retroarch\$|$digest  bin/retroarch|" \
        "$frontend/components/retroarch/checksums.sha256"
fi
if [ -f /build/PPSSPPSDL ]; then
    ppsspp=emulator/standalone/ppsspp/bin/PPSSPPSDL
    install -m755 /build/PPSSPPSDL "$frontend/$ppsspp"
    digest=$(sha256sum /build/PPSSPPSDL | cut -d ' ' -f 1)
    sed -i "s|^[[:xdigit:]]\{64\}  $ppsspp\$|$digest  $ppsspp|" \
        "$frontend/components/standalone/checksums.sha256"
fi
(cd /build/ppsspp-2.0 && sha256sum -c SHA256SUMS)
rm -rf "$frontend/emulator/standalone/ppsspp-2.0"
cp -a /build/ppsspp-2.0 "$frontend/emulator/standalone/"
update_binary() {
    source=$1
    relative=$2
    component=$3
    [ -f "$source" ] || return 0
    test -f "$frontend/$relative"
    install -m755 "$source" "$frontend/$relative"
    digest=$(sha256sum "$source" | cut -d ' ' -f 1)
    checksums=$frontend/components/$component/checksums.sha256
    sed -i "s|^[[:xdigit:]]\{64\}  $relative\$|$digest  $relative|" "$checksums"
    grep -Fxq "$digest  $relative" "$checksums"
}
update_binary /build/panel-sdl2.so lib/rgb10max3/libSDL2-2.0.so.0 pyxel
update_binary /build/panel-rga.so lib/rgb10max3/librga.so.2 pyxel
update_binary /build/picoarch picoarch/bin/picoarch picoarch
update_binary /build/drastic-runner emulator/standalone/drastic/runner standalone
python3 /prototype/emulators/install-drastic-sdl.py "$frontend" /build/drastic-sdl.so
update_binary /build/NextCommander apps/nextcommander/bin/NextCommander nextcommander
bash /prototype/music/install.sh /build/music "$frontend"
if [ -f /build/plumos-ggfe ]; then
    install -m755 /build/plumos-ggfe "$frontend/bin/"
fi
if [ -f /build/retroarch-vulkan ]; then
    install -m755 /build/retroarch-vulkan "$frontend/bin/"
fi
cp -R /build/yabanjin/. "$frontend/"
python3 /prototype/emulators/core-updates.py stage "$frontend" /build/core-updates
if [ -f /build/swanstation_malisx2_libretro.so ]; then
    install -m644 /build/swanstation_malisx2_libretro.so "$frontend/cores/"
    install -m644 /build/SwanStation-MaliSX2-LICENSE "$frontend/licenses/"
fi
if [ -f /build/flycast_malisx2_libretro.so ]; then
    install -m644 /build/flycast_malisx2_libretro.so "$frontend/cores/"
fi
if [ -f /build/mupen64plus_next_malisx2_libretro.so ]; then
    install -m644 /build/mupen64plus_next_malisx2_libretro.so "$frontend/cores/"
    install -m644 /build/Mupen64Plus-Next-MaliSX2-LICENSE "$frontend/licenses/"
fi
if [ -f /build/parallel_n64_malisx2_libretro.so ]; then
    install -m644 /build/parallel_n64_malisx2_libretro.so "$frontend/cores/"
    install -m644 /build/ParaLLEl-N64-Vulkan-LICENSE "$frontend/licenses/"
fi
if [ -f /build/ares_n64_libretro.so ]; then
    install -m644 /build/ares_n64_libretro.so "$frontend/cores/"
    install -m644 /build/ares-N64-LICENSE "$frontend/licenses/"
fi
if [ -f /build/mame2010_libretro.so ]; then
    install -m644 /build/mame2010_libretro.so "$frontend/cores/"
    install -m644 /build/MAME2010-LICENSE "$frontend/licenses/"
fi
if [ -f /build/flycast2021_libretro.so ]; then
    install -m644 /build/flycast2021_libretro.so "$frontend/cores/"
    install -m644 /build/Flycast2021-LICENSE "$frontend/licenses/"
fi
if [ -d /build/armsx2 ]; then
    rm -rf "$frontend/emulator/standalone/armsx2"
    cp -a /build/armsx2 "$frontend/emulator/standalone/armsx2"
fi
mkdir -p "$frontend/emulator/standalone/yabasanshiro-pirry"
install -m755 /build/yabasanshiro-pirry/yabasanshiro-pirry "$frontend/emulator/standalone/yabasanshiro-pirry/"
install -m644 /build/yabasanshiro-pirry/{COPYING.txt,SOURCE_COMMIT} "$frontend/emulator/standalone/yabasanshiro-pirry/"
if [ -f /build/yabasanshiro ]; then
    yaba=emulator/standalone/yabasanshiro/yabasanshiro
    install -m755 /build/yabasanshiro "$frontend/$yaba"
    digest=$(sha256sum /build/yabasanshiro | cut -d ' ' -f 1)
    sed -i "s|^[[:xdigit:]]\{64\}  $yaba\$|$digest  $yaba|" "$frontend/components/standalone/checksums.sha256"
fi
if [ -d /build/mupen64plus-gliden64 ]; then
    rm -rf "$frontend/emulator/standalone/mupen64plus-gliden64"
    cp -a /build/mupen64plus-gliden64 "$frontend/emulator/standalone/"
fi
install -m755 /prototype/system/usr/lib/plumos-353m/{mount-frontend,start-frontend} "$payload/"
install -m755 /prototype/boot-system/init "$payload/init"
cc -static -O2 -Wall -Wextra -o "$payload/standalone-menu-chord" /prototype/emulators/standalone-menu-chord.c
bash /prototype/emulators/stage-malisx2-kms.sh "$frontend"
python3 /prototype/muse/stage.py /build/muse "$frontend"
python3 /prototype/normalize-rk3566-runtime.py "$payload"
python3 /prototype/emulators/configure-standalone-menu-chords.py "$frontend"
for file in "$frontend/VERSION" "$root/etc/plumos-system-version"; do
    printf '%s\n' "$1" > "$file"
done
python3 /prototype/emulators/verify-release-runtime.py "$frontend"
bash /prototype/muse/verify.sh "$root"
sh /prototype/emulators/test-emulator-logging.sh "$frontend"
chroot "$root" /bin/sh -n /usr/lib/plumos-353m/init
chroot "$root" /usr/lib/plumos-353m/frontend/bin/plumos-controller-ui --help >/dev/null
chroot "$root" /usr/lib/plumos-353m/frontend/bin/plumos-library-scan --help >/dev/null
mksquashfs "$root" /out/SYSTEM.partial -noappend -all-root -comp lzo -b 524288 -no-xattrs -no-progress
chmod 644 /out/SYSTEM.partial
mv /out/SYSTEM.partial /out/SYSTEM
BUILD
(cd "$out" && shasum -a 256 SYSTEM > SHA256SUMS)
