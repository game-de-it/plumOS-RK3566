#!/usr/bin/env python3
"""Add a DTB to the JELOS Rockchip resource partition."""

import hashlib
from pathlib import Path
import struct
import sys

BLOCK = 512
HEADER = struct.Struct("<4sHHBBBxI")
ENTRY = struct.Struct("<4s220s32sIII")


def append_dtb(original: bytes, name: str, dtb: bytes) -> bytes:
    magic, version, index_version, header_size, index_offset, entry_size, count = HEADER.unpack_from(original)
    if (magic, version, index_version, header_size, index_offset, entry_size) != (b"RSCE", 0, 0, 1, 1, 1):
        raise ValueError("Unexpected Rockchip resource header")
    name_bytes = name.encode("ascii")
    if not name_bytes.endswith(b".dtb") or len(name_bytes) >= 220 or dtb[:4] != b"\xd0\x0d\xfe\xed":
        raise ValueError("Invalid DTB name or content")
    start = (index_offset + count) * BLOCK
    end = start
    entries = bytearray(original[:start])
    for index in range(count):
        index_pos = (index_offset + index) * BLOCK
        tag, entry_name, digest, hash_size, offset, size = ENTRY.unpack_from(original, index_pos)
        content_pos = offset * BLOCK
        payload = original[content_pos:content_pos + size]
        if (tag != b"ENTR" or content_pos != end or len(payload) != size or hash_size != 20
                or hashlib.sha1(payload).digest() != digest[:hash_size]):
            raise ValueError(f"Invalid resource entry {index}")
        if entry_name.rstrip(b"\0") == name_bytes:
            raise ValueError(f"Resource name already exists: {name}")
        end += (size + BLOCK - 1) // BLOCK * BLOCK
        struct.pack_into("<I", entries, index_pos + 260, offset + 1)

    struct.pack_into("<I", entries, 12, count + 1)
    added = ENTRY.pack(b"ENTR", name_bytes, hashlib.sha1(dtb).digest(), 20, end // BLOCK + 1, len(dtb))
    data = entries + added.ljust(BLOCK, b"\0") + original[start:end] + dtb
    if len(data) > len(original) or any(original[end:]):
        raise ValueError("Resource partition has unexpected trailing data or insufficient space")
    return data.ljust(len(original), b"\0")


if __name__ == "__main__":
    partition, dtb, name, output = sys.argv[1:]
    Path(output).write_bytes(append_dtb(Path(partition).read_bytes(), name, Path(dtb).read_bytes()))
