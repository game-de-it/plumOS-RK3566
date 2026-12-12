"""Build a mini PLUS-only DDR comparison copy of the verified r2 probe."""
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import shutil
import sys

if len(sys.argv) != 4:
    sys.exit("Expected r2.img mini-boot-prefix.bin output-directory")
base, donor, out = map(Path, sys.argv[1:])
out.mkdir(exist_ok=True, parents=True)
target = out / "plumOS-RK3566-common-mini-PLUS-probe-r3.img"
partial = target.with_suffix(".img.partial")
if target.exists() or partial.exists():
    sys.exit("Refusing to overwrite an existing image")


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(block):
    if block[:4] != b"RKNS" or sha256(block[:1536]).digest() != block[1536:1568]:
        raise ValueError("Bad RKNS header")
    for offset in (120, 208):
        sector, count = unpack_from("<HH", block, offset)
        payload = block[sector*512:(sector+count)*512]
        if len(payload) != count*512 or sha256(payload).digest() != block[offset+24:offset+56]:
            raise ValueError("Bad DDR or SPL payload")
    if unpack_from("<HH", block, 120) != (4, 116):
        raise ValueError("Unexpected DDR layout")


if digest(base) != "54869e115b008611dd3cfb66da2b764567fb8b9a97ad7bf7fbd5c1ad00e2ad20":
    sys.exit("Expected unmodified mini PLUS r2 probe")
if digest(donor) != "3f12b5751ed2abca8983478bb9d9c611d02eee2e30623bf685e4662df76b9070":
    sys.exit("Expected known working mini PLUS boot prefix")
with base.open("rb") as f:
    f.seek(32768)
    block = bytearray(f.read(1048576-32768))
native = donor.read_bytes()[32768:1048576]
verify(block)
verify(native)
block[2048:61440] = native[2048:61440]
block[144:176] = sha256(block[2048:61440]).digest()
block[1536:1568] = sha256(block[:1536]).digest()
verify(block)
with base.open("rb") as src, partial.open("xb") as dst:
    dst.write(src.read(32768))
    dst.write(block[:61440])
    src.seek(94208)
    shutil.copyfileobj(src, dst, 1048576)
with base.open("rb") as a, partial.open("rb") as b:
    for start, end in [(0, 32768+144), (32768+176, 32768+1536), (32768+1568, 34816),
                       (94208, base.stat().st_size)]:
        a.seek(start)
        b.seek(start)
        for pos in range(start, end, 1048576):
            size = min(end-pos, 1048576)
            if a.read(size) != b.read(size):
                raise ValueError("Unexpected non-DDR change")
    b.seek(32768)
    verify(b.read(1048576-32768))
partial.rename(target)
result = digest(target) + "  " + target.name + "\n"
target.with_suffix(".img.sha256").write_text(result)
print(result)
