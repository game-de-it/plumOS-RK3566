"""Build the bundled fallback from SDL2 test/unifont-13.0.06.hex (see Unifont-OFL.txt)."""
from pathlib import Path
import sys
import zlib

def subset(path):
    data = bytearray()
    for item in path.read_text().splitlines():
        code, bitmap = item.split(':')
        n = int(code, 16)
        if not (32 <= n < 0x250 or 0x2000 <= n < 0x2300 or 0x3000 <= n < 0xa000
                or 0xff00 <= n <= 0xffef):
            continue
        raw = bytes.fromhex(bitmap)
        w = len(raw)//16
        if w not in (1,2):
            continue
        rows = [int.from_bytes(raw[i:i+w],'big') for i in range(0,len(raw),w)]
        if w == 1:
            # Preserve the baseline, ascenders and accents of Latin characters.
            height = rows[2:15]
            height[0] |= rows[0] | rows[1]
            height[-1] |= rows[-1]
            pixels = [v<<4 for v in height]
        else:
            pixels = [0]*13
            for y, row in enumerate(rows):
                for x in range(16):
                    if row & (0x8000 >> x):
                        pixels[y*13//16] |= 0x800 >> (x*12//16)
        if w == 2 and chr(n) in '…“”‘’–—↑↓←→':
            pixels = [sum(0x800 >> x for x in range(8)
                          if row & (0x800 >> (x*12//8) | 0x800 >> ((x*12+6)//8))) for row in pixels]
        data += n.to_bytes(2,'big')
        data += b''.join(r.to_bytes(2,'big') for r in pixels)
    return zlib.compress(data,9)

if __name__ == '__main__':
    Path(__file__).with_name('fallback.z').write_bytes(subset(Path(sys.argv[1])))
