#!/bin/sh
# Inputs: ARM64 FFmpeg installation prefix and output app directory.
set -eu
cd "$(dirname "$0")"
. ./build-image.sh
mkdir -p "$2/av" "$2/lang"
cp lang/*.json "$2/lang/"
docker run --rm --platform linux/arm64 -v "$1:/ff:ro" -v "$PWD:/src:ro" -v "$2:/out" \
  -v "$PWD/../emulators/audio-router:/router:ro" "$MUSE_BUILD_IMAGE" sh -ec '
    cc -O2 -DPIC -DPLUMOS_INTERNAL_ONLY -fPIC -Wall -Wextra -shared -Wl,-z,relro,-z,now \
      -o /out/internal.so /router/plumos_hotplug.c -lasound
    cp /router/LICENSE /out/ROUTER-LICENSE
    build_native() {
      g++ -std=c++17 -Wall -O3 "/src/$1.cpp" -o "$2" -I/ff/include -I/usr/include/libdrm \
      -L/ff/lib -Wl,-rpath-link,/ff/lib -lavformat -lavcodec -lavutil -lswscale -lswresample -lasound -ldrm -lpng -ljpeg -lz
    }
    build_native native /out/native
    build_native test_layout /tmp/test-layout
    LD_LIBRARY_PATH=/ff/lib /tmp/test-layout
    cp -L /ff/lib/libavcodec.so.59 /ff/lib/libavformat.so.59 /ff/lib/libavutil.so.57 /ff/lib/libswscale.so.6 /ff/lib/libswresample.so.4 /out/av/'
cp fallback.z Unifont-OFL.txt internal.conf dialog.py activities.py desk.py layers.py themes.py onboarding.py provision.py game.py ui.py bridge.py device.py downloads.py install.py launch SDK-LICENSE ../music/fonts/umplus_j12r.bdf ../music/fonts/LICENSE_E "$2/"
