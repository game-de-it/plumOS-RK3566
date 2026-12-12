#!/bin/bash
# Run in the Bubble tools container, with the prepared FE source as argument.
set -eu
src=$(cd "$1" && pwd)
scripts=$(cd "$(dirname "$0")" && pwd)
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
cd "$temp"
export PLUMOS_ROOT=$temp PLUMOS_RUNTIME_ROOT=$temp/runtime PLUMOS_DEVICE_ID=rg353m
mkdir -p config/system runtime/audio proc/asound/rockchiprk817co proc/device-tree sys/class/extcon/extcon0
echo rk-headset >sys/class/extcon/extcon0/name
sed -e "s|/proc/|$temp/proc/|g;s|/sys/|$temp/sys/|g;s|/usr/bin/amixer|$temp/mixer|g" \
    "$scripts/plumos-rk3566-audio-route" > route
cat >mixer <<'SH'
#!/bin/sh
case "$*" in
    *cget*) cat choices ;;
    *cset*) for last do :; done; echo "$last" > mixer-path ;;
esac
SH
chmod +x mixer
mkdir -p proc/asound/card0 proc/asound/card1 dev/snd
echo rockchiprk817co >proc/asound/card0/id
echo usb >proc/asound/card1/id
touch dev/snd/pcmC0D0p dev/snd/pcmC1D0p proc/asound/card1/usbid
sed "s|/run/plumos-353m/|$temp/runtime/|g;s|/proc/asound/|$temp/proc/asound/|g;s|/dev/snd/|$temp/dev/snd/|g" "$scripts/audio-router/plumos_hotplug.c" > router.c
cat >usb.c <<'C'
#include <assert.h>
#include <alsa/asoundlib.h>
static int opens;
static int test_open(snd_pcm_t **p, const char *name, snd_pcm_stream_t stream, int mode) {
    ++opens;
    return snd_pcm_open(p, "null", stream, mode);
}
#define snd_pcm_open test_open
#include "router.c"
int main(void) {
    plumos_pcm_t pcm = {0};
    pcm.io.private_data = &pcm;
    pcm.io.rate = 48000;
    assert(switch_route(&pcm, 0) == 0);
    pcm.volume_level = 14;
    printf("%d:%d\n", pcm.physical_is_usb, playback_volume(&pcm));
    if (pcm.dual_jack) {
        pcm.dual_jack = 0; /* simulate insertion during playback */
        assert(switch_route(&pcm, 0) == 0 && opens == 2);
        assert(switch_route(&pcm, 0) == 0 && opens == 2);
    }
    snd_pcm_close(pcm.physical);
}
C
cc -O2 -DPIC -D_GNU_SOURCE usb.c -lasound -o usb
cat >menu.c <<'C'
#define main frontend_main
#include "plumos_controller_ui.c"
#undef main
#include <assert.h>
int main(int argc, char **argv) {
    static struct ui_state ui;
    strcpy(ui.system_config_path, "config/system/settings.json");
    load_device_settings(&ui);
    assert(!strcmp(ui.device.audio_output, argv[1]));
    size_t count;
    const struct setting_choice *items = setting_choices("system_audio_output", &count);
    assert(count == atoi(argv[2]));
    for (size_t n = 0; n < count; ++n)
        assert(strcmp(items[n].raw, "usb_dac") && strcmp(items[n].raw, "speaker"));
    if (count == 3) assert(!strcmp(items[2].display, "Speaker + Headphone"));
}
C
cc -O2 -D_GNU_SOURCE -DPLUMOS_BUBBLE_INPUT=1 -I"$src" menu.c -lm -o menu
check() {
    printf '{"audio_output":"%s"}\n' "$1" >config/system/settings.json
    echo "HEADPHONE=$2" >sys/class/extcon/extcon0/state
    sh route apply
    test "$(cat mixer-path)" = "$3"
    test "$(./usb)" = "$4:${7:-14}"
    ./menu "$5" "$6"
}
echo "Item 'SPK' 'HP' 'HP_NO_MIC' 'SPK_HP'" >choices
for model in RG353M RG353V RG353P RG503 'RG ARC'; do
    rm -f runtime/audio/*
    echo "Anbernic $model" >proc/device-tree/model
    check usb_dac 0 SPK 1 auto 3
    check auto 1 HP_NO_MIC 1 auto 3
    check speaker 1 HP_NO_MIC 1 auto 3
    check headphone 0 HP_NO_MIC 0 headphone 3 0
    check headphone 1 HP_NO_MIC 0 headphone 3
    check headphone 0 HP_NO_MIC 0 headphone 3 0
    check speaker_headphone 0 SPK_HP 0 speaker_headphone 3
    check speaker_headphone 1 SPK_HP 0 speaker_headphone 3
    test -f runtime/audio/dual-jack
    check speaker_headphone 0 SPK_HP 0 speaker_headphone 3
    test ! -e runtime/audio/dual-jack
done
for model in 'Powkiddy RGB20 Pro' 'Powkiddy RK2023'; do
    rm -f runtime/audio/*
    echo "$model" >proc/device-tree/model
    check speaker_headphone 0 HP 1 auto 1
    check headphone 0 HP 1 auto 1
done
for model in 'Powkiddy RGB30' 'Powkiddy RGB10 Max 3' 'GameKiddy GKDmini PRO' 'GameKiddy GKD Geek'; do
    rm -f runtime/audio/*
    echo "$model" >proc/device-tree/model
    case "$model" in
        Powkiddy*) hp=SPK ;;
        *mini*) hp=HP ;;
        *) hp=HP_NO_MIC ;;
    esac
    check speaker_headphone 1 "$hp" 1 auto 2
    check headphone 0 "$hp" 0 headphone 2 0
    check headphone 1 "$hp" 0 headphone 2
done
rm -f runtime/audio/*
echo 'Anbernic RG353M' >proc/device-tree/model
: >choices
check speaker_headphone 1 HP_NO_MIC 1 auto 1
echo "Item 'HP' 'HP_NO_MIC'" >choices
check headphone 0 HP_NO_MIC 0 headphone 2 0
rm -f runtime/audio/*
echo other >sys/class/extcon/extcon0/name
check headphone 0 SPK 1 auto 1
echo 'Audio menu, legacy settings and route checks passed'
