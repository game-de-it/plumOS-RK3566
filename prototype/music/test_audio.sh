#!/usr/bin/env bash
# Generate non-musical fixtures. Requires ffmpeg and the target build libraries.
set -euo pipefail
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
LD_LIBRARY_PATH= ffmpeg -v error -f lavfi -i "sine=frequency=443:sample_rate=48000:duration=6" \
  -af volume=0.06 -ac 2 "$dir/wav.wav"
for ext in flac m4a mp3 ogg opus; do
  LD_LIBRARY_PATH= ffmpeg -v error -i "$dir/wav.wav" -metadata replaygain_track_gain=-3.0 "$dir/$ext.$ext"
done
g++ -O2 -std=c++17 "$(dirname "$0")/test_audio.cpp" -o "$dir/regression" \
  $(pkg-config --cflags --libs libavformat libavcodec libavutil libswresample alsa) -pthread
"$dir/regression" "$dir"
