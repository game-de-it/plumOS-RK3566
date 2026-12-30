#!/bin/sh
# Development only. Run on macOS/Linux with the handheld's SDK and pyOpenSSL
# on PYTHONPATH. Uses loopback and disposable credentials, no real pairing.
set -eu
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/../..:$PYTHONPATH"
dotnet build Checks.csproj -v:q
for opt in "" "--sdk"; do
    "${PYTHON:-python3}" -B fixture.py $opt &
    srv=$!
    trap 'kill "$srv" 2>/dev/null || :' EXIT
    sleep 1
    dotnet bin/Debug/net10.0/Checks.dll $opt
    wait "$srv"
    trap - EXIT
done
