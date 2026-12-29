"""Build native pixel fonts and embed the shared preview layers."""
import re
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
fonts = here / 'fonts'
glyphs = bytearray(65536 * 27)
for name in ('supplement-12', 'umplus_j12r'):
    for item in (fonts / (name + '.bdf')).read_text().split('STARTCHAR ')[1:]:
        match = re.search(r'ENCODING (\d+)', item)
        if not match or int(match[1]) >= 65536:
            continue
        i = int(match[1]) * 27
        glyphs[i] = int(re.search(r'DWIDTH (\d+)', item)[1])
        rows = item.split('BITMAP\n')[1].split('ENDCHAR')[0].split()
        for y, row in enumerate(rows[:13]):
            glyphs[i+1+y*2:i+3+y*2] = bytes.fromhex(row.ljust(4, '0')[:4])
import zlib
with Path(sys.argv[1]).open('w') as out:
    for name, data in [('sprites', (here/'art.z').read_bytes()), ('glyphs', zlib.compress(glyphs))]:
        print('static const unsigned char', name, '[]={', file=out)
        for i in range(0, len(data), 32):
            print(','.join(map(str, data[i:i+32])) + ',', file=out)
        print('};', file=out)
