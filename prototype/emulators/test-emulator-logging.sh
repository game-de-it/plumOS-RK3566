#!/bin/sh
# Run against a normalized frontend in the runtime-tools container.
set -eu
root=${1:?expected staged frontend directory}
factory=$root/factory-defaults/retroarch/retroarch-rk3566.cfg
runner=$root/bin/plumos-standalone-launch
merge=$root/bin/plumos-retroarch-config-merge
grep -qx 'libretro_log_level = "1"' "$factory"
grep -Fq 'drastic_debug_level=${PLUMOS_DRASTIC_DEBUG_LEVEL:-ERROR}' "$runner"
grep -Fq 'FATAL|ERROR|DEBUG|TRACE)' "$runner"
grep -Fq '*) drastic_debug_level=ERROR ;;' "$runner"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export PLUMOS_BUSYBOX=$(command -v busybox)
export PLUMOS_RETROARCH_FACTORY_CONFIG="$factory"
unset PLUMOS_RETROARCH_CONFIG PLUMOS_RETROARCH_CONFIG_STATE
for level in new 0 1 2 3; do
    export PLUMOS_ROOT="$work/$level"
    cfg=$PLUMOS_ROOT/config/retroarch/retroarch-rk3566.cfg
    backup=$PLUMOS_ROOT/state/retroarch/pre-rk3566-core-log.cfg
    mkdir -p "${cfg%/*}"
    if [ "$level" != new ]; then
        sed "s/^libretro_log_level = \"1\"$/libretro_log_level = \"$level\"/" "$factory" >"$cfg"
        echo '# custom setting' >>"$cfg"
        cp "$cfg" "$work/before"
    fi
    sh "$merge"
    case "$level" in
        new) cmp "$factory" "$cfg" ;;
        0)
            cmp "$work/before" "$backup"
            sed 's/^libretro_log_level = "0"$/libretro_log_level = "1"/' "$work/before" | cmp - "$cfg"
            # A later explicit DEBUG selection must stick.
            cp "$work/before" "$cfg"
            sh "$merge"
            cmp "$work/before" "$cfg" ;;
        *) test ! -e "$backup"; cmp "$work/before" "$cfg" ;;
    esac
done
