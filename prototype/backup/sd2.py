"""Offline SD1 migration for the RK3566 frontend. Never extract arbitrary paths."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from contextlib import contextmanager

FE = Path('/storage/plumos-rk3566/frontend')
USER = Path('/storage/user')
SD = Path('/run/media/sd2')
NAME = re.compile(r'[0-9]{8}-[0-9]{6}')
PART = 1024**3
BLOCK = 512*1024
LIMIT = 32*1024**2
SA = 'config/standalone/'
PSP = SA+'ppsspp/ppsspp/PSP/'
PS2 = 'state/standalone/armsx2/ARMSX2/'
# (relative path, allowed suffixes). No runtime, credentials or device settings.
GROUPS = {
    'saves': [('saves/', ()), (SA+'drastic/work/backup/', ()),
              (SA+'pcsx_rearmed/home/.pcsx/memcards/', ()),
              (SA+'openbor/data/Saves/', ()), (PSP+'SAVEDATA/', ()),
              ('state/standalone/mupen64plus-gliden64/save/', ()),
              (PS2+'memcards/', ())],
    'states': [('states/', ()), ('state/picoarch/', ('.st#', '.png')),
               (SA+'drastic/work/savestates/', ()),
               (SA+'pcsx_rearmed/home/.pcsx/sstates/', ()),
               (PSP+'PPSSPP_STATE/', ()),
               ('state/standalone/ppsspp-2.0/config/ppsspp/PSP/PPSSPP_STATE/', ()),
               (PS2+'sstates/', ())],
    'frontend': [('config/frontend/settings.json', ()),
                 ('state/frontend/favorites.json', ()), ('state/frontend/recent.json', ()),
                 ('state/frontend/core-overrides.json', ())],
    'remaps': [('config/retroarch/config/', ('.rmp', '.opt'))],
    'images': [('Images/', ())], 'bios': [('BIOS/', ())], 'roms': [('Roms/', ())]
}
for variant in ('yabasanshiro', 'yabasanshiro-pirry'):
    folder = SA+variant+'/home/.yabasanshiro/'
    GROUPS['saves'].append((folder+'backup.bin', ()))
    GROUPS['states'].append((folder, ('.yss', '.png')))
OPTIONAL = ('remaps', 'images', 'bios', 'roms')


def check(ok, message='Invalid backup'):
    if not ok:
        raise ValueError(message)


def allowed(group, name):
    if any(x in ('', '.', '..') for x in name.split('/')) or '\\' in name:
        return False
    for prefix, suffix in GROUPS[group]:
        if not prefix.endswith('/'):
            if name == prefix:
                return True
        elif name.startswith(prefix):
            return not suffix or name.lower().endswith(suffix) or (
                '.st#' in suffix and re.search(r'\.st[0-9]+$', name))
    return False


def safe(root, name):
    p = root / name
    check(p.resolve() == p, 'Unsafe path or link')
    return p


def space(path, amount):
    check(shutil.disk_usage(path).free >= amount + LIMIT,
          'Not enough space on '+('SD2' if path == SD else 'SD1'))


def report(text):
    print(text, flush=True)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(BLOCK), b''):
            h.update(data)
    return h.hexdigest()


class Parts:
    """Split compressed streams below FAT32's limit. Read only declared parts."""
    def __init__(self, path, group, count=None):
        self.base = path / (group+'.tar.gz')
        self.count = count
        self.index = 0
        self.file = None
        self.digests = {}

    def next(self):
        self.close()
        self.file = safe(self.base.parent, self.base.name+'.%04d' % self.index).open(
            'xb' if self.count is None else 'rb')
        self.index += 1
        if self.count is None:
            self.digests[Path(self.file.name).name] = hashlib.sha256()

    def write(self, data):
        while data:
            if not self.file or self.file.tell() == PART:
                self.next()
            n = self.file.write(data[:PART-self.file.tell()])
            self.digests[Path(self.file.name).name].update(data[:n])
            data = data[n:]

    def read(self, n):
        if not self.file and self.index < self.count:
            self.next()
        while self.file:
            data = self.file.read(n)
            if data:
                return data
            if self.index == self.count:
                break
            self.next()
        return b''

    def close(self):
        if self.file:
            self.file.close()
            self.file = None


def scan(root, group):
    def fail(error):
        raise error
    for prefix, _ in GROUPS[group]:
        p = safe(root, prefix)
        if not prefix.endswith('/'):
            if p.is_file():
                yield prefix
            continue
        if not p.exists():
            continue
        for folder, dirs, files in os.walk(p, onerror=fail):
            dirs[:] = [d for d in dirs if not (Path(folder)/d).is_symlink()]
            for file in files:
                q = Path(folder)/file
                name = q.relative_to(root).as_posix()
                if not q.is_symlink() and q.is_file() and allowed(group, name):
                    yield name


def verify(path):
    report('Checking SHA-256...')
    manifest = safe(path, 'manifest.json')
    sums = safe(path, 'SHA256SUMS')
    check(manifest.stat().st_size <= LIMIT and sums.stat().st_size <= LIMIT)
    meta = json.loads(manifest.read_text())
    check(meta['format'] == 'plumos-rk3566-1' and meta['groups'])
    names = ['manifest.json']
    seen = set()
    for group, info in meta['groups'].items():
        check(group in GROUPS and 0 < info['parts'] <= 4096)
        names.extend(group+'.tar.gz.%04d' % i for i in range(info['parts']))
        for name, size in info['files'].items():
            check(allowed(group, name) and name.casefold() not in seen and
                  type(size) is int and size >= 0)
            seen.add(name.casefold())
    check(seen, 'Empty backup')
    expected = sums.read_text().splitlines()
    check(len(expected) == len(names))
    for name, line in zip(names, expected):
        check(line == sha(safe(path, name))+'  '+name, 'SHA-256 mismatch')
    return meta


def destination(group, user):
    return user if group in ('images', 'bios', 'roms') else FE


def backup(base, mask, user):
    groups = {}
    total = 0
    for group in GROUPS:
        if group in OPTIONAL and not mask & (1 << OPTIONAL.index(group)):
            continue
        root = destination(group, user)
        files = {p: (root/p).stat().st_size for p in scan(root, group)}
        if files:
            groups[group] = dict(files=files)
            total += sum(files.values()) + len(files)*2048
    check(groups, 'Nothing to back up')
    space(SD, total + total//100)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    final = base/stamp
    check(not final.exists(), 'Retry in one second')
    tmp = Path(tempfile.mkdtemp(dir=base, prefix='.writing-'))
    try:
        checksums = {}
        for group, info in groups.items():
            root = destination(group, user)
            stream = Parts(tmp, group)
            try:
                with tarfile.open(fileobj=stream, mode='w|gz', bufsize=BLOCK) as archive:
                    for i, (name, size) in enumerate(info['files'].items()):
                        if i % 100 == 0:
                            report('Saving %s %d/%d' % (group, i+1, len(info['files'])))
                        p = safe(root, name)
                        check(p.is_file() and p.stat().st_size == size, 'Source changed')
                        archive.add(p, arcname=name, recursive=False)
                info['parts'] = stream.index
                checksums.update(stream.digests)
            finally:
                stream.close()
        meta = dict(format='plumos-rk3566-1', version=(FE/'VERSION').read_text().strip(),
                    groups=groups)
        raw = json.dumps(meta, ensure_ascii=False).encode()
        (tmp/'manifest.json').write_bytes(raw)
        with (tmp/'SHA256SUMS').open('x') as out:
            print(hashlib.sha256(raw).hexdigest(), 'manifest.json', sep='  ', file=out)
            for name, digest in checksums.items():
                print(digest.hexdigest(), name, sep='  ', file=out)
        os.sync()
        verify(tmp)
        tmp.rename(final)
        os.sync()
        report('Verified '+stamp)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)


def restore(path, user):
    groups = verify(path)['groups']
    for root in (FE, user):
        sizes = [n for g, info in groups.items() if destination(g, user) == root
                 for n in info['files'].values()]
        if sizes:
            space(root, sum(sizes)+len(sizes)*(65536 if root == user else 4096))
    # Stage on the corresponding filesystem. Keep overwritten files after success.
    stages, moves, done = {}, [], []
    try:
        for group, info in groups.items():
            root = destination(group, user)
            if root not in stages:
                stages[root] = Path(tempfile.mkdtemp(prefix='.before-'+path.name+'-', dir=root))
            stage = stages[root]
            stream = Parts(path, group, info['parts'])
            pending = info['files'].copy()
            try:
                with tarfile.open(fileobj=stream, mode='r|gz', bufsize=BLOCK) as archive:
                    for i, member in enumerate(archive):
                        name = member.name
                        check(member.isfile() and pending.pop(name, -1) == member.size)
                        dest = safe(root, name)
                        check(not dest.exists() or dest.is_file())
                        new = stage/'new'/name
                        new.parent.mkdir(parents=True, exist_ok=True)
                        if i % 100 == 0:
                            report('Staging %s %d/%d' % (group, i+1, len(info['files'])))
                        with archive.extractfile(member) as src, new.open('xb') as out:
                            shutil.copyfileobj(src, out, BLOCK)
                        check(new.stat().st_size == member.size)
                        if group == 'frontend':
                            check(isinstance(json.loads(new.read_text()), (dict, list)))
                        moves.append((new, dest, stage/'old'/name))
                check(not pending)
            finally:
                stream.close()
        os.sync()
        report('Applying verified data...')
        for new, dest, old in moves:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                old.parent.mkdir(parents=True, exist_ok=True)
                dest.rename(old)
            done.append((dest, old))
            new.rename(dest)
        os.sync()
    except BaseException:
        for dest, old in reversed(done):
            if old.exists():
                old.replace(dest)
            else:
                dest.unlink(missing_ok=True)
        raise
    finally:
        for stage in stages.values():
            if (stage/'new').exists():
                shutil.rmtree(stage/'new')
            if not (stage/'old').exists():
                stage.rmdir()
    report('Restored. Reboot now.')


@contextmanager
def sd1():
    # A non-recursive bind reveals the original p5 under SD2's Roms bind.
    check(os.path.ismount(USER), 'SD1 user partition missing')
    tmp = tempfile.mkdtemp(dir='/run')
    try:
        subprocess.run(['mount', '-o', 'bind', str(USER), tmp], check=True)
        try:
            check(Path(tmp).stat().st_dev == USER.stat().st_dev != SD.stat().st_dev)
            yield Path(tmp)
        finally:
            subprocess.run(['umount', tmp], check=True)
    finally:
        os.rmdir(tmp)  # Never recursively remove a mount point.


def main(action, stamp, options):
    check(os.path.ismount(SD) and SD.resolve() == SD, 'Insert SD2 and reboot')
    base = safe(SD, 'plumOS-Backup')
    if action == 'backup':
        base.mkdir(exist_ok=True)
        with sd1() as user:
            backup(base, int(options), user)
        return
    check(NAME.fullmatch(stamp))
    path = safe(base, stamp)
    check(path.is_dir())
    if action == 'restore':
        with sd1() as user:
            restore(path, user)
    elif action == 'delete':
        check(safe(path, 'manifest.json').is_file())
        shutil.rmtree(path)
        os.sync()
        report('Backup deleted')


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except Exception as exc:
        print(repr(exc), file=sys.stderr)
        report(str(exc) if type(exc) is ValueError else 'Failed. Check cards and space.')
        sys.exit(1)
