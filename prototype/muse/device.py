import asyncio
import downloads
from contextlib import asynccontextmanager, contextmanager
import stat
import tempfile
import os
from pathlib import Path
import io
import math
import wave
import re
from array import array

HOME = Path(__file__).resolve().parent
DATA = Path(os.environ.get('PLUMOS_MUSE_DATA', HOME.parent))
ROOT = Path(os.environ['PLUMOS_ROOT'])
LIB = ROOT/'apps/music-player/lib'
COMMAND = [LIB/'ld-linux-aarch64.so.1', '--library-path', f'{HOME}/av:{LIB}', HOME/'native']


@asynccontextmanager
async def process(*args, **kw):
    p = await asyncio.create_subprocess_exec(*COMMAND, *args, stderr=asyncio.subprocess.DEVNULL, **kw)
    try:
        yield p
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()


def playback_env(internal):
    if internal:
        return dict(os.environ, ALSA_CONFIG_PATH=str(HOME/'internal.conf'))
    return None


async def run(mode, path, *, internal=False):
    env = playback_env(internal) if mode == 'play' else None
    async with process(mode, path, env=env) as p:
        if await p.wait():
            raise RuntimeError(mode)


async def make_mask(light, dark, target):
    async with process("mask", light, dark, target) as p:
        if await asyncio.wait_for(p.wait(), 15):
            raise ValueError('incompatible pair')


async def valid_layer(kind, paths):
    invalid = False
    for path in paths:
        if path.is_file() and not path.is_symlink():
            try:
                await asyncio.wait_for(run('foreground' if kind == 'foreground' else 'wallpaper', path), 4)
                return True
            except (OSError, RuntimeError, TimeoutError):
                invalid = True
    if invalid:
        raise ValueError('image')
    return False


async def check(path):
    await asyncio.wait_for(run('check', path), 4)


def level(samples):
    avg = sum(samples)/len(samples)
    return int(math.sqrt(sum((x-avg)**2 for x in samples)/len(samples)))


def levels(raw):
    # Skip ADC start-up transients. Measure 40 ms at a time, ignoring DC bias.
    data = array('h', raw)
    return [level(data[i:i+960]) for i in range(4800, len(data)-959, 960)]


def dbfs(rms):
    return max(-96, min(0, round(20 * math.log10(max(rms, .5) / 32768))))


def bars(db):
    return max(0, min(10, (db+50)//5 + 1))


def calibration(raw):
    # Skip 200 ms, then measure ambient noise for 1.2 s.
    values = levels(raw)
    if len(values) < 30:
        raise ValueError
    baseline = sorted(values[:30])[22]
    rest = values[35:]
    peak = sorted(rest)[-4] if len(rest) >= 4 else 0
    return baseline, peak, audible(rest, baseline)


def audible(values, floor=0):
    if len(values) < 4:
        return False
    if not floor:
        floor = sorted(values)[len(values)//8]
    threshold = max(100, floor*2.5)
    return sum(x >= threshold for x in values) >= 4


def wav(raw, floor=0):
    if not audible(levels(raw), floor):
        raise ValueError
    output = io.BytesIO()
    with wave.open(output, 'wb') as f:
        f.setparams((1, 2, 24000, 0, 'NONE', ''))
        f.writeframes(raw)
    return output.getvalue()


async def mixer(*args):
    proc = await asyncio.create_subprocess_exec(ROOT/'bin/plumos-amixer', *args,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await proc.communicate()
    if proc.returncode:
        raise RuntimeError
    return out.decode()


async def record(release, meter):
    inputs = re.findall(r'^([0-9]+)-([0-9]+): (.*)capture [1-9]', Path('/proc/asound/pcm').read_text(), re.M)
    card, channel, name = min(inputs, key=lambda row: 'rk817' in row[2])
    opts = ['-c', str(int(card))]
    path = 'Capture MIC Path'
    restore = None
    try:
        if 'rk817' in name:
            state = await mixer(*opts, 'sget', path)
            if "Item0: 'MIC OFF'" in state:
                restore = 'MIC OFF'
                await mixer(*opts, 'sset', path, 'Main Mic')
        dev = f'plughw:{int(card)},{int(channel)}'
        async with process('capture', dev, stdin=asyncio.subprocess.PIPE,
                           stdout=asyncio.subprocess.PIPE) as p:
            async def read_mic():
                raw = bytearray()
                last = 0
                while chunk := await p.stdout.read(4800):
                    raw.extend(chunk)
                    if len(raw)-last >= 4800:
                        last = len(raw)
                        strength = level(array('h', raw[-4800:]))
                        meter(dbfs(strength), last/48000)
                return raw
            reader = asyncio.create_task(read_mic())
            try:
                await asyncio.wait_for(release.wait(), 20)
            except asyncio.TimeoutError:
                raise ValueError
            finally:
                p.stdin.close()
            raw = await asyncio.wait_for(reader, 2)
            if await p.wait():
                raise RuntimeError
            return raw, dev
    finally:
        if restore:
            await mixer(*opts, 'sset', path, restore)


# Use the SD directory directly. This also works with files copied from a PC.
def saved_media(volume):
    files = []
    for kind, suffixes in downloads.PREVIEW.items():
        folder = downloads.folder(volume, kind)
        try:
            entries = os.scandir(folder)
        except FileNotFoundError:
            continue
        with entries:
            for entry in entries:
                if entry.name.startswith('.') or not entry.name.lower().endswith(suffixes):
                    continue
                try:
                    st = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(st.st_mode) and st.st_size:
                    files.append((-st.st_mtime_ns, entry.name))
    return [name for _, name in sorted(files)]


@contextmanager
def local_media(volume, name):
    # Keep user paths out of the whitespace-delimited player protocol. Pin the
    # open inode for video and audio, without copying a large movie into RAM.
    suffix = Path(name).suffix.lower()
    kind = downloads.category(name)
    if name != Path(name).name or name.startswith('.') or suffix not in downloads.PREVIEW.get(kind, ()):
        raise ValueError
    path = downloads.folder(volume, kind)/name
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or not st.st_size:
            raise ValueError
        with tempfile.TemporaryDirectory(prefix='muse-local-', dir='/tmp') as tmp:
            link = Path(tmp)/('view'+suffix)
            link.symlink_to(f'/proc/{os.getpid()}/fd/{fd}')
            yield link
    finally:
        os.close(fd)
