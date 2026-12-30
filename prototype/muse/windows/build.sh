#!/bin/sh
# Maintainer packaging on macOS/Linux with .NET 10 SDK, zip and shasum.
set -eu
cd "$(dirname "$0")"
out=${1:-../../../output/muse}
mkdir -p "$out"
out=$(cd "$out" && pwd)
export NUGET_PACKAGES="${NUGET_PACKAGES:-$HOME/.nuget/packages}"
dotnet restore MuseSetup.csproj --locked-mode
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
for arch in x64 arm64; do
    rid=win-$arch
    dest="$work/$rid"
    dotnet publish MuseSetup.csproj --no-restore -c Release -r "$rid" --self-contained true -o "$dest"
    test -s "$dest/MuseSetup.exe"
    test "$(ls -1 "$dest"|wc -l)" -eq 1
    mkdir "$dest/licenses"
    cp ../../../LICENSE "$dest/licenses/plumOS.txt"
    cp "$NUGET_PACKAGES/bouncycastle.cryptography/2.7.0/LICENSE.md" "$dest/licenses/BouncyCastle.md"
    runtime=$(dotnet --list-runtimes | awk '$1=="Microsoft.NETCore.App" && $2 ~ /^10[.]/ {print $2}' |tail -1)
    core="$NUGET_PACKAGES/microsoft.netcore.app.runtime.$rid/$runtime"
    cp "$core/LICENSE.TXT" "$dest/licenses/dotnet.txt"
    cp "$core/THIRD-PARTY-NOTICES.TXT" "$dest/licenses/dotnet-third-party.txt"
    cp "$NUGET_PACKAGES/microsoft.windowsdesktop.app.runtime.$rid/$runtime/LICENSE" "$dest/licenses/WindowsDesktop.txt"
    printf 'Windows SDK / C# WinRT\nhttps://aka.ms/WinSDKLicenseURL\nhttps://github.com/microsoft/CsWinRT/blob/master/LICENSE\n' > "$dest/licenses/WindowsSDK.txt"
    cp README.ja.md "$dest/"
    name="Muse-Setup-Windows-$arch.zip"
    (cd "$dest" && zip -Xq "$work/$name" MuseSetup.exe README.ja.md licenses/*)
    mv "$work/$name" "$out/$name"
    (cd "$out" && shasum -a 256 "$name" > "$name.sha256")
done
