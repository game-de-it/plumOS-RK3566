"""RG353M only. Duplicate the r5 JELOS slot over the mini PLUS slot."""
from hashlib import sha256
from pathlib import Path
import sys

if len(sys.argv) != 3:
    sys.exit("Expected r5.img output-directory")
base, out = map(Path, sys.argv[1:])
out.mkdir(exist_ok=True, parents=True)
target = out / "plumOS-RK3566-RG353M-fit-mirror-r6.img"
partial = target.with_suffix(".img.partial")
checksum = target.with_suffix(".img.sha256")
if target.exists() or checksum.exists():
    sys.exit("Refusing to overwrite an existing image or checksum")

block = 2 << 20
with base.open("rb") as src:
    original = sha256()
    for data in iter(lambda: src.read(block), b""):
        original.update(data)
    if original.hexdigest() != "6cb8320ce7383959def78545a3e99a16fece9c475d2c3525326a9082b70e531e":
        sys.exit("Expected unmodified shared r5")
    src.seek(6 << 20)
    fit = src.read(block)
    if sha256(fit).hexdigest() != "6c78449e4fc06ad279979550e28ac5d7706995df71663e56ccd8cfc4c8102bcf":
        sys.exit("Missing JELOS FIT")
    src.seek(0)
    with partial.open("xb") as dst:
        for index, data in enumerate(iter(lambda: src.read(block), b"")):
            dst.write(fit if index == 4 else data)

digest = sha256()
with base.open("rb") as src, partial.open("rb") as img:
    for index, data in enumerate(iter(lambda: src.read(block), b"")):
        actual = img.read(block)
        if actual != (fit if index == 4 else data):
            sys.exit(f"Readback mismatch at {index * block:#x}")
        digest.update(actual)
    if img.read(1):
        sys.exit("Trailing bytes")
partial.rename(target)
result = digest.hexdigest() + "  " + target.name + "\n"
checksum.write_text(result)
print(result)
