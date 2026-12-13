"""Check output of the actual ARM64 binary in a Linux ARM64 build container."""
import subprocess
import sys
from array import array

def render(w, h, model):
    frame = array('I', subprocess.check_output([sys.argv[1],str(w),str(h),model]))
    assert len(frame) == w*h
    assert all(color in frame for color in (0xffa83c,0x46d8ae,0xffffff))
    return frame

for w,h in [(640,480),(960,544),(720,720),(1024,768),(1280,720),(800,480),(480,320)]:
    ref = render(w,h,'landscape')
    for board, direction in [('Anbernic RG ARC',90),('GameMT E5 Plus',90),
                             ('Powkiddy RGB10 Max 3',270),('Powkiddy RGB10MAX3',270)]:
        if w==h:
            assert ref == render(w,h,board)
            continue
        if (w,h) not in ((640,480),(1280,720)): continue
        rotated=render(h,w,board)
        for y in range(h):
            if direction==90:
                assert ref[y*w:y*w+w] == rotated[h-1-y::h]
            else:
                assert ref[y*w:y*w+w] == rotated[y::h][::-1]
print('All display checks passed')
