# Keep the preset save directory writable. Only the packaged libraries are read-only.
shader_assets=$PLUMOS_ROOT/share/retroarch/shaders
shader_user=${PLUMOS_SDCARD_ROOT:-/storage/user}/Shaders
shader_browser=$PLUMOS_ROOT/config/shaders
shader_format=glsl
if [ "${malisx2:-0}" -eq 1 ]; then
    shader_browser=$shader_browser-slang
    shader_format=slang
fi
link_shader_folder() {
    if [ -d "$1" ] && [ ! -e "$shader_browser/$2" ] && [ ! -L "$shader_browser/$2" ]; then
        "$BB" ln -s "$1" "$shader_browser/$2" || :
    fi
}
if "$BB" mkdir -p "$shader_browser"; then
    link_shader_folder "$shader_assets/shaders_$shader_format" Libretro
    link_shader_folder "$shader_assets/gba-native-lcd" gba-native-lcd
    link_shader_folder "$shader_assets/mgb-native-lcd" mgb-native-lcd
    link_shader_folder "$shader_user" User
    case "$(get_config_string video_shader_dir)" in
        ''|default|"$PLUMOS_ROOT"/config/shaders|"$PLUMOS_ROOT"/config/shaders-slang|\
        '~/plumos-rk3566/frontend/config/shaders'|'~/plumos-rk3566/frontend/config/shaders-slang')
            if [ -z "$append_config" ]; then
                append_config="$RUNTIME_ROOT/retroarch/menu.$$.cfg"
            fi
            printf 'video_shader_dir = "%s"\n' "$shader_browser" >>"$append_config"
            ;;
    esac
fi
