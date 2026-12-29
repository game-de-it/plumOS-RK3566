#!/bin/bash
set -euo pipefail
cd /out
app=apps/music-player
meta=components/music-player
doc=share/doc/music-player
bin=$app/bin/plumos-music-player.bin
mkdir -p bin "$app/bin" "$app/lib" "$meta" "$doc"
python3 /src/resources.py /tmp/resources.h
g++ -std=c++17 -O3 -I/tmp /src/main.cpp -o "$bin" -pthread \
  $(pkg-config --cflags --libs libdrm libavcodec libavformat libavutil libswresample alsa libpng libjpeg zlib)
g++ -std=c++17 -O2 -I/tmp /src/test_panel.cpp -o /tmp/test_panel \
  $(pkg-config --cflags --libs libdrm libavcodec libavformat libavutil libswresample libpng libjpeg zlib)
/tmp/test_panel
strip "$bin"
install -m755 /src/launch bin/plumos-music-player-launch
install -m644 /src/README.txt /src/fonts/{LICENSE_E,supplement-OFL.txt} /opt/music/COPYING.LGPLv2.1 "$doc/"
ldd "$bin" >/tmp/deps
if grep -q 'not found' /tmp/deps; then cat /tmp/deps >&2; exit 1; fi
while read -r path; do
    install -m755 "$path" "$app/lib/"
    if [[ $path != /opt/music/* ]]; then
        pkg=$(dpkg-query -S "$(readlink -f "$path")" 2>/dev/null | head -1 | cut -d: -f1 || true)
        if [ -z "$pkg" ]; then
            pkg=$(dpkg-query -S "*/$(basename "$(readlink -f "$path")")" | head -1 | cut -d: -f1)
        fi
        install -m644 "/usr/share/doc/$pkg/copyright" "$doc/$pkg.copyright"
    fi
done < <(awk '$3 ~ /^\// {print $3} $1 ~ /^\// {print $1}' /tmp/deps)
"$app/lib/ld-linux-aarch64.so.1" --library-path "$app/lib" --list "$bin" > /tmp/resolved
awk '/=>/ && $3 !~ /^apps\/music-player\/lib\// {print; exit 1}' /tmp/resolved
python3 - <<'PY'
import hashlib, json
from pathlib import Path
h = hashlib.sha256()
for f in sorted(Path('/src').rglob('*')):
    if f.is_file():
        h.update(str(f.relative_to('/src')).encode() + b'\0' + f.read_bytes())
metadata = dict(name='plumOS Music Player for plumOS-RK3566', component='music-player',
                device='rk3566', architecture='aarch64', source_ref='plumOS-A133P@69521a6888286bf76cae7e1e2814a990495ca3ac',
                source_sha256=h.hexdigest(), ffmpeg='5.1.9', themes=8, display='DRM/KMS',
                audio='ALSA plumos_output', input='RK3566 evdev')
Path('components/music-player/manifest.json').write_text(json.dumps(metadata, indent=2)+'\n')
PY
find "$app" "$doc" bin/plumos-music-player-launch "$meta/manifest.json" -type f | LC_ALL=C sort | xargs sha256sum > "$meta/checksums.sha256"
sha256sum --quiet -c "$meta/checksums.sha256"
