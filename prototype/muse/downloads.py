"""SD1 attachment layout shared by the downloader and offline viewer."""
import errno
import os
from pathlib import Path

ROOT = Path('Roms/MUSE/Downloads')
# Classify by the final filename, independent of online preview size limits.
TYPES = {
    'Images': 'png jpg jpeg jpe gif webp avif heic heif bmp tif tiff svg ico apng',
    'Videos': 'mp4 m4v mov mkv webm avi mpg mpeg ts m2ts 3gp ogv flv wmv',
    'Audio': 'mp3 m4a wav flac ogg oga opus aac aif aiff wma midi mid amr',
}
BY_SUFFIX = {'.'+ext: kind for kind, exts in TYPES.items() for ext in exts.split()}
# Only formats supported by the native viewer.
PREVIEW = {
    'Images': ('.png', '.jpg', '.jpeg'),
    'Videos': ('.mp4',),
    # MIDI is saved but would require a synthesizer and instrument bank.
    'Audio': tuple('.'+ext for ext in TYPES['Audio'].split() if ext not in ('mid', 'midi')),
}


def category(name):
    return BY_SUFFIX.get(Path(name).suffix.lower(), 'Files')


def folder(volume, kind, *, create=False):
    if kind not in (*TYPES, 'Files'):
        raise ValueError
    if not os.path.ismount(volume):
        raise OSError(errno.ENODEV, 'SD1')
    path = volume
    for part in (*ROOT.parts, kind):
        path = path/part
        if path.is_symlink():
            raise OSError(errno.ELOOP, 'invalid download folder')
        if create:
            path.mkdir(exist_ok=True)
    return path
