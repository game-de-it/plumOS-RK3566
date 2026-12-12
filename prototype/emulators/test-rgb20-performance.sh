#!/bin/sh
# Run on Linux with flock. Never touch the host clock or thermal controls.
src=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cd "$d"
mkdir -p bin share/runtime cpu/policy0 temp/thermal_zone0 gpu/fde60000.gpu
export PLUMOS_CPUFREQ_ROOT=$PWD/cpu PLUMOS_THERMAL_ROOT=$PWD/temp PLUMOS_DEVFREQ_ROOT=$PWD/gpu PLUMOS_RUNTIME_ROOT=$PWD/run
sed "s|/proc/device-tree/model|$d/model|g; s|/proc/device-tree/opp-table-0/opp-1800000000/opp-microvolt|$d/voltage|g" "$src/plumos-performance-run" >bin/run
cp "$src/dmc-floor.sh" share/runtime/
echo 'Powkiddy RGB20 Pro' > model
c=cpu/policy0
t=temp/thermal_zone0
g=gpu/fde60000.gpu
echo 1800000 >$c/cpuinfo_max_freq
echo cpu-thermal >$t/type
echo 70000 >$t/trip_point_0_temp
echo 69000 >$t/temp
echo 1800000 >$c/scaling_max_freq
echo 200000000 >$g/min_freq
echo 800000000 >$g/max_freq
echo '200000000 800000000' >$g/available_frequencies
printf '#!/bin/sh\nexit 0\n' >bin/plumos-cpu-control
chmod +x bin/plumos-cpu-control
status=0
sh "$d/bin/run" performance sh -ec '
sleep .6
test "$(cat cpu/policy0/scaling_max_freq)" = 816000
test "$(cat gpu/*/min_freq)" = 200000000
echo 68125 >temp/thermal_zone0/temp
sleep .5
test "$(cat cpu/policy0/scaling_max_freq)" = 816000
echo 62000 >temp/thermal_zone0/temp
sleep .6
test "$(cat cpu/policy0/scaling_max_freq)" = 1800000
test "$(cat gpu/*/min_freq)" = 800000000
echo 68000 >temp/thermal_zone0/temp
sleep .6
test "$(cat cpu/policy0/scaling_max_freq)" = 1104000
exit 13' || status=$?
test "$status" = 13
test "$(cat $c/scaling_max_freq)" = 1800000
test "$(cat $g/min_freq)" = 200000000
echo 1416000 >$c/scaling_max_freq
sh "$d/bin/run" ondemand sh -ec 'sleep .5; test "$(cat cpu/policy0/scaling_max_freq)" = 1416000'
echo 1800000 >$c/scaling_max_freq
# Live voltages, including the untouched stock OPP and an unknown board OPP.
for bytes in '000 016 176 360' '000 016 035 110' '000 015 131 370'; do
    set -- $bytes
    printf "\\$1\\$2\\$3\\$4" >voltage
    sh "$d/bin/run" performance sh -ec 'sleep .5; test "$(cat cpu/policy0/scaling_max_freq)" = 1800000; test "$(cat gpu/*/min_freq)" = 800000000'
    sh "$d/bin/run" ondemand sh -ec 'sleep .5; test "$(cat cpu/policy0/scaling_max_freq)" = 1104000'
done
for bytes in '000 020 005 220' '000 000 000 000'; do
    set -- $bytes
    printf "\\$1\\$2\\$3\\$4" >voltage
    sh "$d/bin/run" performance sh -ec 'sleep .5; test "$(cat cpu/policy0/scaling_max_freq)" = 1104000; test "$(cat gpu/*/min_freq)" = 200000000'
done
echo 'Powkiddy RGB30' >model
sh "$d/bin/run" performance sh -ec 'sleep .5; test "$(cat cpu/policy0/scaling_max_freq)" = 1800000; test "$(cat gpu/*/min_freq)" = 800000000'
echo "RGB20 Pro thermal policy tests passed"
