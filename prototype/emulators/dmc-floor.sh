# Sourced by emulator launchers. The caller closes fd 8 in the emulator and
# restores the clock when the child exits.

dmc_floor_sysfs=${PLUMOS_DEVFREQ_ROOT:-/sys/class/devfreq}/dmc
dmc_floor_minimum=$dmc_floor_sysfs/min_freq
dmc_floor_snapshot=

plumos_devfreq_floor_target() {
    awk -v target="$2" -v cap="$3" '
        {
            for (i = 1; i <= NF; i++)
                if ($i ~ /^[0-9]+$/ && $i > floor &&
                    (!target || $i <= target) && (!cap || $i <= cap))
                    floor = $i
        }
        END { if (floor) print floor }
    ' "$1"
}

plumos_dmc_restore() {
    [ -n "$dmc_floor_snapshot" ] && [ -s "$dmc_floor_snapshot" ] || return 0
    read -r dmc_floor_previous dmc_floor_applied <"$dmc_floor_snapshot" || return 1
    case "$dmc_floor_previous:$dmc_floor_applied" in
        :*|*:|*[!0-9:]*) return 1 ;;
    esac
    read -r dmc_floor_current <"$dmc_floor_minimum" || return 1
    if [ "$dmc_floor_current" = "$dmc_floor_applied" ]; then
        printf '%s\n' "$dmc_floor_previous" >"$dmc_floor_minimum" || return 1
    fi
    rm -f "$dmc_floor_snapshot"
}

plumos_dmc_recover() {
    [ -w "$dmc_floor_minimum" ] && command -v flock >/dev/null 2>&1 || return 0
    mkdir -p "$RUNTIME_ROOT/retroarch" || return 1
    # Use the same lock and journal as the original Flycast 2021 launcher so
    # both launchers can coexist on an upgraded SD card.
    exec 8>>"$RUNTIME_ROOT/retroarch/flycast-dmc.lock"
    flock -n 8 || return 0
    dmc_floor_snapshot=$RUNTIME_ROOT/retroarch/flycast-dmc-min-freq
    plumos_dmc_restore
}

plumos_dmc_apply() {
    plumos_dmc_recover || return 1
    [ -n "$dmc_floor_snapshot" ] || return 0
    read -r dmc_floor_current <"$dmc_floor_minimum" &&
        read -r dmc_floor_maximum <"$dmc_floor_sysfs/max_freq" || return 0
    case "$dmc_floor_current:$dmc_floor_maximum" in
        :*|*:|*[!0-9:]*) return 0 ;;
    esac
    dmc_floor_target=$(plumos_devfreq_floor_target "$dmc_floor_sysfs/available_frequencies" \
        "$1" "$dmc_floor_maximum") || return 0
    [ -n "$dmc_floor_target" ] && [ "$dmc_floor_target" -gt "$dmc_floor_current" ] || return 0
    printf '%s %s\n' "$dmc_floor_current" "$dmc_floor_target" >"$dmc_floor_snapshot.next" &&
        mv "$dmc_floor_snapshot.next" "$dmc_floor_snapshot" || return 1
    if ! printf '%s\n' "$dmc_floor_target" >"$dmc_floor_minimum"; then
        rm -f "$dmc_floor_snapshot"
        return 1
    fi
}
