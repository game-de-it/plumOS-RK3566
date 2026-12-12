"""Test the factory 8 MiB FIT slot, keeping the r3 SD SPL and 6 MiB FIT intact."""
from hashlib import sha256
from pathlib import Path
import shutil
import sys

if len(sys.argv) != 4:
    sys.exit("Expected r3.img mini-boot-prefix.bin output-directory")
base, donor, out = map(Path, sys.argv[1:])
out.mkdir(exist_ok=True, parents=True)
target = out / "plumOS-RK3566-common-mini-PLUS-probe-r4.img"
partial = target.with_suffix(".img.partial")
if target.exists() or partial.exists():
    sys.exit("Refusing to overwrite an existing image")

start, end = 8 << 20, 10 << 20
slot = donor.read_bytes()[start:end]
if sha256(slot).hexdigest() != "c9f8b396cc6298cfc263b15407b887aace44515d8a2c214e72c4de8fcbae1983":
    sys.exit("Expected the complete factory mini PLUS primary FIT slot")
with base.open("rb") as src:
    digest = sha256()
    for chunk in iter(lambda: src.read(1 << 20), b""):
        digest.update(chunk)
    if digest.hexdigest() != "a3132cdb1b7a3bf14acb9be07afa63347a4b6d19459044a42b5a6f78d0d638e7":
        sys.exit("Expected unmodified mini PLUS r3")
    src.seek(0)
    prefix = src.read(start)
    if prefix[0x600008:0x7c0400] != slot[8:0x1c0400]:
        sys.exit("The two FITs must contain the same payloads")
    with partial.open("xb") as dst:
        dst.write(prefix)
        dst.write(slot)
        src.seek(end)
        shutil.copyfileobj(src, dst, 1 << 20)

digest = sha256()
with base.open("rb") as src, partial.open("rb") as img:
    for pos in range(0, base.stat().st_size, 1 << 20):
        original = src.read(1 << 20)
        expected = slot[pos-start:pos-start+(1 << 20)] if start <= pos < end else original
        data = img.read(1 << 20)
        if data != expected:
            sys.exit(f"Readback mismatch at {pos:#x}")
        digest.update(data)
    if img.read(1):
        sys.exit("Trailing bytes")
partial.rename(target)
result = digest.hexdigest() + "  " + target.name + "\n"
target.with_suffix(".img.sha256").write_text(result)
print(result)
