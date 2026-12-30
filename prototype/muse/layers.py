"""Separate foreground/background pickers. None is OFF, '' is the original file."""
import json
import os
from pathlib import Path

import dialog
import themes

KINDS = ('foreground', 'background')
EXT = {'foreground': ('.png',), 'background': ('.png', '.jpg', '.jpeg')}
ROOT = Path('/storage/user/Images/Muse')


def valid(kind, name):
    return (isinstance(name, str) and bool(name) and not name.startswith('.')
            and '/' not in name and '\\' not in name and '\0' not in name
            and Path(name).suffix.lower() in EXT[kind]
            and dialog.clean(name) == name and len(name.encode('utf-8')) <= 255)


class Layers:
    def __init__(self, root=ROOT, settings=None):
        self.root = root
        self.settings = settings or Path(os.environ.get('PLUMOS_MUSE_DATA', Path(__file__).resolve().parent.parent))/'layers.json'
        self.theme = themes.DEFAULT
        self.kind = None
        self.entries = []
        self.selected = dict.fromkeys(KINDS, '')
        try:
            state = json.loads(self.settings.read_bytes())
            if isinstance(state, dict):
                if state.get('theme') in themes.KEYS:
                    self.theme = state['theme']
                for kind in KINDS:
                    name = state.get(kind, '')
                    if name is None or valid(kind, name):
                        self.selected[kind] = name
        except (ValueError, OSError):
            pass
        for kind in KINDS:
            try:
                (self.root/kind).mkdir(parents=True, exist_ok=True)
            except OSError:
                pass

    def choices(self, kind):
        folder = self.root/kind
        try:
            names = [] if folder.is_symlink() else sorted(
                (p.name for p in folder.iterdir() if valid(kind, p.name)
                 and not p.is_symlink() and p.is_file()), key=str.casefold)
        except OSError:
            names = []
        return [None, ''] + names

    def paths(self, kind, name):
        if name is None:
            return []
        if not name:
            return [self.root/(kind + ext) for ext in EXT[kind]]
        folder = self.root/kind
        return [] if folder.is_symlink() else [folder/name]

    def label(self, kind, name, t):
        if name is None:
            return t['layer_off']
        label = name or t['layer_default']
        if not any(p.is_file() and not p.is_symlink() for p in self.paths(kind, name)):
            label += t['layer_missing']
        return label

    def open(self, kind):
        self.kind = kind
        self.entries = self.choices(kind)
        name = self.selected[kind]
        return self.entries.index(name) if name in self.entries else 0

    def tokens(self, preview=None):
        # Hex keeps UTF-8 filenames, including spaces, out of the line protocol.
        def encode(kind):
            name = self.entries[preview] if preview is not None and self.kind == kind else self.selected[kind]
            if name is None:
                return '-'
            return name.encode().hex() if name else '.'
        return ' '.join(map(encode, KINDS))

    def save_picture(self, source, name):
        """Commit a confirmed local image without depending on the download afterward."""
        import bridge
        import filecmp
        import tempfile
        folder = self.root / 'background'
        if self.root.is_symlink() or folder.is_symlink():
            raise ValueError('unsafe background directory')
        folder.mkdir(parents=True, exist_ok=True)
        name = bridge.export_name(dialog.clean(name))
        if not valid('background', name):
            raise ValueError('invalid picture')
        # Keep both the original download and any different file with this name.
        for existing in dict.fromkeys((name, self.selected['background'])):
            if not existing:
                continue
            path = folder / existing
            if not path.is_symlink() and path.is_file() and filecmp.cmp(source, path, shallow=False):
                self.save({'background': existing})
                return
        f = tempfile.NamedTemporaryFile(prefix='.muse-', suffix='.part', dir=folder, delete=False)
        tmp = Path(f.name)
        try:
            with f, source.open('rb') as image:
                size = os.fstat(image.fileno()).st_size
                if not 0 < size <= 16 << 20:
                    raise ValueError('invalid size')
                for _ in range((size+65535)//65536):
                    f.write(image.read(65536))
                if f.tell()!=size or image.read(1):
                    raise ValueError('image changed')
                f.flush()
                os.fsync(f.fileno())
            result = bridge.publish_file(tmp, name)
            try:
                self.save({'background': result.name})
            except OSError:
                result.unlink(missing_ok=True)
                raise
        finally:
            tmp.unlink(missing_ok=True)

    def save(self, changes, *, theme=None):
        theme = self.theme if theme is None else theme
        if theme not in themes.KEYS:
            raise ValueError('Unknown theme')
        state = {**self.selected, **changes}
        tmp = self.settings.with_suffix('.new')
        try:
            with tmp.open('w', encoding='utf-8') as f:
                json.dump(dict(state, theme=theme), f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            tmp.replace(self.settings)
        finally:
            tmp.unlink(missing_ok=True)
        self.selected = state
        self.theme = theme
