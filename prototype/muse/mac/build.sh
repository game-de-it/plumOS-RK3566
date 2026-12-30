#!/bin/sh
set -eu
dest="${1:?output folder required}/Muse Setup.app"
mkdir -p "$dest/Contents/MacOS"
cp "$(dirname "$0")/Info.plist" "$dest/Contents/"
python3 "$(dirname "$0")/resources.py" "$dest/Contents/Resources"
plutil -lint "$dest/Contents/Info.plist"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for arch in arm64 x86_64; do
  xcrun swiftc -O -target "$arch-apple-macosx13.0" "$(dirname "$0")/"*.swift -o "$tmp/$arch"
done
lipo -create "$tmp/arm64" "$tmp/x86_64" -output "$dest/Contents/MacOS/MuseSetup"
codesign --force --sign "${CODESIGN_IDENTITY:--}" "$dest"
codesign --verify --strict "$dest"
