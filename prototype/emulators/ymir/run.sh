#!/bin/sh
# RG353M laboratory run. Start with display ownership already released.
set -eu
r=/storage/plumos-rk3566/frontend
RUNTIME_ROOT=/run/plumos-353m
export PLUMOS_ROOT=$r PLUMOS_RUNTIME_ROOT=$RUNTIME_ROOT PLUMOS_BUSYBOX=/usr/bin/busybox
export ALSA_CONFIG_PATH=$RUNTIME_ROOT/audio/asound.conf
export PLUMOS_BIOS_ROOT=/storage/user/BIOS PLUMOS_ROM_ROOT=/storage/user/Roms
rom=$(readlink -f "${1:?NTSC Saturn disc image required}")
test -s "$rom"
case "$rom" in "$PLUMOS_ROM_ROOT"/*) ;; *) exit 2 ;; esac
core=$(readlink -f "$(dirname "$0")/ymir_malisx2_libretro.so")
test -s "$core"
if pidof plumos-controller-ui retroarch-vulkan retroarch >/dev/null; then
    echo 'Display is in use' >&2
    exit 1
fi
test "$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_governor)" = ondemand
cd "$(mktemp -d /tmp/ymir-bench.XXXXXX)"
echo "Session in $PWD"
export HOME=$PWD/home XDG_CONFIG_HOME=$PWD/home
mkdir home save states
. "$r/share/runtime/dmc-floor.sh"
trap 'plumos_dmc_restore' EXIT
plumos_dmc_apply 1056000000
driver=$r/emulator/standalone/ppsspp/vulkan
export LD_LIBRARY_PATH="$driver:$r/emulator/lib:$r/frontend/lib"
export VK_DRIVER_FILES=$driver/malisx2_icd.json VK_ICD_FILENAMES=$driver/malisx2_icd.json
cat >bench.cfg <<CFG
system_directory = "/storage/user/BIOS"
savefile_directory = "$PWD/save"
savestate_directory = "$PWD/states"
video_driver = "vulkan"
video_context_driver = "khr_display"
video_vsync = "true"
video_fullscreen = "true"
video_threaded = "false"
video_shader_enable = "false"
config_save_on_exit = "false"
savestate_auto_load = "false"
savestate_auto_save = "false"
log_to_file = "false"
audio_driver = "alsa"
audio_device = "plumos_output"
audio_latency = "64"
CFG
LD_PRELOAD="$r/frontend/lib/libplumos-malisx2-legacy-kms.so" "$r/bin/retroarch-vulkan" -v -c "$r/config/retroarch/retroarch-rk3566.cfg" --appendconfig "$PWD/bench.cfg" -L "$core" "$rom" >ymir.log 2>&1 8>&-
