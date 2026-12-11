#!/usr/bin/env python3
"""Make the legacy FIT's sector padding visible to the mainline SPL."""

import hashlib
from pathlib import Path
import struct
import subprocess
import sys


path = Path(sys.argv[1])
fit = bytearray(path.read_bytes())
magic, header_size = struct.unpack_from(">II", fit)
if magic != 0xD00DFEED:
    raise ValueError("Invalid FIT header")
payload_start = (header_size + 511) & ~511


def get(node: str, prop: str, kind: str = "s") -> str:
    return subprocess.check_output(
        ["fdtget", "-t", kind, str(path), node, prop], text=True
    ).strip()


images = subprocess.check_output(["fdtget", "-l", str(path), "/images"], text=True).splitlines()
if not images:
    raise ValueError("FIT has no images")
for name in images:
    node = f"/images/{name}"
    offset = int(get(node, "data-offset", "x"), 16)
    size = int(get(node, "data-size", "x"), 16)
    payload = fit[payload_start + offset:payload_start + offset + size]
    digest = bytes(int(byte, 16) for byte in get(f"{node}/hash", "value", "bx").split())
    if len(payload) != size or hashlib.new(get(f"{node}/hash", "algo"), payload).digest() != digest:
        raise ValueError(f"Invalid sector-aligned payload for {name}")

# The legacy SPL rounds the external data base to a sector. The newer SPL
# rounds it to four bytes. Advertise the existing padding to both loaders.
struct.pack_into(">I", fit, 4, payload_start)
path.write_bytes(fit)
print(f"Verified {len(images)} FIT payload hashes at sector-aligned base 0x{payload_start:x}.")
