#!/bin/sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
PLUMOS_ROOT="$tmp/frontend"
PLUMOS_SDCARD_ROOT="$tmp/user"
RUNTIME_ROOT="$tmp/runtime"
BB=env
assets=$PLUMOS_ROOT/share/retroarch/shaders
mkdir -p "$assets/shaders_glsl" "$assets/shaders_slang" "$assets/gba-native-lcd" \
    "$PLUMOS_SDCARD_ROOT/Shaders" "$RUNTIME_ROOT/retroarch"
get_config_string() { printf '%s\n' "$saved"; }
for malisx2 in 0 1 0; do
    saved='~/plumos-rk3566/frontend/config/shaders'
    append_config=
    . "$here/retroarch-shader-browser.sh"
    if [ "$malisx2" = 1 ]; then
        dir=$PLUMOS_ROOT/config/shaders-slang
        kind=slang
    else
        dir=$PLUMOS_ROOT/config/shaders
        kind=glsl
    fi
    test "$(readlink "$dir/Libretro")" = "$assets/shaders_$kind"
    test -d "$dir/gba-native-lcd"
    test -d "$dir/User"
    grep -Fxq "video_shader_dir = \"$dir\"" "$append_config"
    rm "$append_config"
done
saved='/storage/user/custom shaders'
append_config=$tmp/game.cfg
printf 'keep\n' >"$append_config"
. "$here/retroarch-shader-browser.sh"
test "$(cat "$append_config")" = keep
