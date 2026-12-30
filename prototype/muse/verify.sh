#!/bin/bash
# Use the shipped Python and dynamic loader, without starting networking or pairing.
set -euo pipefail
root=${1:?offline system}
fe=/usr/lib/plumos-353m/frontend
bundle=$fe/apps/muse
app=$bundle/app
music=$fe/apps/music-player/lib
(cd "$root$fe" && sha256sum -c components/muse/checksums.sha256 >/dev/null)
chroot "$root" /bin/sh -n "$app/launch"
chroot "$root" "$music/ld-linux-aarch64.so.1" --library-path "$app/av:$music" --list "$app/native" >/dev/null
chroot "$root" /bin/busybox env PLUMOS_ROOT="$fe" PLUMOS_PYTHON_EXTRA_PATH="$bundle/lib" \
    SSL_CERT_FILE="$bundle/lib/certifi/cacert.pem" /bin/sh "$fe/bin/plumos-python" -B -c '
import os, sys
sys.path.insert(0,sys.argv[1])
import ui, game, bridge, dialog, layers, onboarding, OpenSSL, websockets
assert os.path.isfile(os.environ["SSL_CERT_FILE"])
assert all((dialog.LANG/(code+".json")).is_file() for code in dialog.LANGUAGES)
assert ui.load_font()
print("Muse: runtime, fonts, SDK and translations OK")
' "$app"
