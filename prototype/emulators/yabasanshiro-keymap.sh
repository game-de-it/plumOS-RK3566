#!/bin/sh
set -eu

model=${1-}
defaults=${2:?}
active=${3:?}
seed=$defaults/keymapv2.json
other=$defaults/keymapv2-arc.json
if [ "$model" = 'Anbernic RG ARC' ]; then
    seed=$other
    other=$defaults/keymapv2.json
fi

render() {
    if [ "${PLUMOS_YABA_KEYMAP_CRC:-0}" = 1 ]; then
        sed 's/190000004b4800000111000000010000/19009b4d4b4800000111000000010000/g' "$1"
    else
        cat "$1"
    fi
}

# Replace only an unedited factory map when moving the SD between models.
if [ -s "$active" ] && ! render "$other" | cmp -s - "$active"; then
    exit 0
fi
render "$seed" >"$active.next"
mv "$active.next" "$active"
