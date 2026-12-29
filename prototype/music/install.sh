#!/bin/bash
# Install into the offline SYSTEM tree only. Leave state/ untouched.
set -euo pipefail
src=$(cd "${1:?missing package}" && pwd)
dest=${2:?missing frontend tree}
test -n "$dest" && test "$dest" != / && test -d "$dest/bin" || exit 1
(
    cd "$src"
    if command -v sha256sum >/dev/null; then
        sha256sum -c components/music-player/checksums.sha256 >/dev/null
    else
        shasum -a 256 -c components/music-player/checksums.sha256 >/dev/null
    fi
)
for part in apps/music-player components/music-player share/doc/music-player; do
    rm -rf "$dest/$part"
    mkdir -p "$dest/$part"
    cp -R "$src/$part/." "$dest/$part/"
done
install -m755 "$src/bin/plumos-music-player-launch" "$dest/bin/"
