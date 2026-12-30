"""Local, short-lived transport for Muse Setup. No credentials in discovery or logs."""
import asyncio
import contextlib
import datetime
import ipaddress
import dialog
import os
from pathlib import Path
import re
import shutil
import socket
import tempfile

from musegadget import config, server_hosts

PORT = 48671
LABEL = b"EXPORTER-plumOS-Muse-Setup-v1"
PROBE = b"plumOS-Muse-discover-1"
OFFER = b"plumOS-Muse-ready-1"


def empty_state(path):
    return not path.is_symlink() and (not path.exists() or
            (path.is_dir() and not any(path.iterdir())))


def activate(stage, target):
    state, record = config.pairing_state(stage)
    if not (state == config.VALID and config.pairing_owner(record)
            and (stage/config.IDENTITY_FILE).is_file() and config.sdk_token(stage)
            and config.sdk_token_hint(config.sdk_token(stage)) == record['sdk_token_hint']
            and server_hosts.api_allowed(record.get('api_url_v2'))
            and server_hosts.noise_allowed(record.get('noise_host'))):
        raise ValueError("invalid setup")
    if not empty_state(target):
        raise FileExistsError()
    # Both directories live on the same ext4 partition. Never replace a paired SD.
    os.replace(stage, target)
    sync_directory(target.parent)


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def pending_unpair(base):
    return os.path.lexists(base/'.unpairing')


def unpair(base):
    """Only after confirmation, with the app lock held and all SDK workers stopped."""
    target = base/'state'
    retired = base/'.unpairing'
    cache = base/'cache'
    if config.state_dir() != target:
        raise ValueError('unexpected state path')
    for path in (target, retired, cache):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError('unsafe Muse directory')
    if pending_unpair(base):
        if target.exists():
            raise FileExistsError('conflicting registration')
    else:
        if not target.is_dir() or (target/config.OWNER_LOCK_FILE).is_symlink():
            raise ValueError('invalid state')
        with config.owner_lock(target, blocking=False):
            # The rename is the commit point. On power loss finish before
            # discovery, even if only some of the files have been removed.
            os.rename(target, retired)
            sync_directory(base)
    if cache.is_dir():
        for folder in cache.iterdir():
            if re.fullmatch('[0-9a-f]{64}', folder.name):
                if folder.is_symlink():
                    folder.unlink()
                elif folder.is_dir():
                    shutil.rmtree(folder)
        sync_directory(cache)
    # The next owner must opt in before the clock can contact Muse.
    (base/'desk.json').unlink(missing_ok=True)
    (base/'desk.new').unlink(missing_ok=True)
    # A Setup registration has its own personal SDK token and identity.
    # The SDK's ordinary unpair retains both, which would prevent fresh setup.
    shutil.rmtree(retired)
    sync_directory(base)


class Discovery(asyncio.DatagramProtocol):
    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if not ipaddress.ip_address(addr[0]).is_private:
            return
        if data == PROBE:
            self.transport.sendto(OFFER, addr)
        elif data == b'plumOS-Muse-discover-2':
            root = Path(os.getenv('PLUMOS_ROOT', '.'))
            code = dialog.locale(root/'config/system/settings.json')
            self.transport.sendto(b'plumOS-Muse-ready-2 '+code.encode('ascii'), addr)


async def accept():
    loop = asyncio.get_running_loop()
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(('', PORT))
        listener.setblocking(False)
        listener.listen(1)
        udp, _ = await loop.create_datagram_endpoint(Discovery, local_addr=('0.0.0.0', PORT))
        try:
            while True:
                sock, addr = await loop.sock_accept(listener)
                if ipaddress.ip_address(addr[0]).is_private:
                    return sock
                sock.close()
        finally:
            udp.close()


class Channel:
    """TLS 1.3 with an ephemeral certificate. Users compare both live
    TLS exporter values before the Mac releases the SDK token."""
    def __init__(self, sock):
        from OpenSSL import SSL
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        key = ec.generate_private_key(ec.SECP256R1())
        now = datetime.datetime.now(datetime.timezone.utc)
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'plumOS Muse')])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .serial_number(x509.random_serial_number()).public_key(key.public_key())
                .not_valid_before(now-datetime.timedelta(days=1))
                .not_valid_after(now+datetime.timedelta(days=1)).sign(key, hashes.SHA256()))
        ctx = SSL.Context(SSL.TLS_SERVER_METHOD)
        ctx.set_min_proto_version(SSL.TLS1_3_VERSION)
        ctx.use_certificate(cert)
        ctx.use_privatekey(key)
        self.ssl = SSL
        self.sock = sock
        self.tls = SSL.Connection(ctx, None)
        self.tls.set_accept_state()
        self.loop = asyncio.get_running_loop()
        self.buf = bytearray()
        self.lock = asyncio.Lock()

    async def flush(self):
        async with self.lock:
            while True:
                try:
                    data = self.tls.bio_read(16384)
                except self.ssl.WantReadError:
                    return
                await self.loop.sock_sendall(self.sock, data)

    async def pump(self, fn):
        while True:
            try:
                result = fn()
            except self.ssl.WantReadError:
                await self.flush()
                data = await self.loop.sock_recv(self.sock, 16384)
                if not data:
                    raise EOFError()
                self.tls.bio_write(data)
            else:
                await self.flush()
                return result

    async def connect(self):
        await self.pump(self.tls.do_handshake)
        raw = self.tls.export_keying_material(LABEL, 4)
        digits = f'{int.from_bytes(raw, "big") % 100000000:08d}'
        return digits[:4] + ' ' + digits[4:]

    async def send(self, line):
        self.tls.sendall(line+b'\n')
        await self.flush()

    async def read(self):
        while b'\n' not in self.buf:
            if len(self.buf) > 2048:
                raise ValueError()
            chunk = await self.pump(lambda: self.tls.recv(2048))
            if not chunk:
                raise EOFError()
            self.buf.extend(chunk)
        line, _, self.buf = self.buf.partition(b'\n')
        if len(line) > 2048:
            raise ValueError()
        return bytes(line)


async def relay(channel, stage, target, show):
    env = dict(os.environ, MUSEGADGET_STATE_DIR=str(stage))
    worker = await asyncio.create_subprocess_exec(
        str(Path(env['PLUMOS_ROOT'])/'bin/plumos-python'), '-B',
        str(Path(__file__).with_name('provision.py')), env=env,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL)

    async def incoming():
        token = await channel.read()
        if not re.fullmatch(rb'mgst_[A-Za-z0-9_-]{1,480}', token):
            raise ValueError()
        worker.stdin.write(token+b'\n')
        del token
        while True:
            line = await channel.read()
            if not re.fullmatch(rb'ready|mtu [0-9]{1,4}|lost|rx [a-zA-Z0-9+/=]{1,1024}', line):
                raise ValueError()
            worker.stdin.write(line+b'\n')
            await worker.stdin.drain()

    async def outgoing():
        while True:
            line = (await worker.stdout.readline()).strip()
            if not line:
                raise EOFError()
            if line.startswith(b'open '):
                show('setup_phone', line[5:].decode('ascii'))
            elif line == b'paired':
                activate(stage, target)
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(channel.send(b'paired'), 2)
                return True
            await channel.send(line)
            if line in (b'invalid_sdk_token', b'offline', b'error', b'window_closed'):
                return False

    tasks = [asyncio.create_task(fn()) for fn in (incoming, outgoing)]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        return next(iter(done)).result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        worker.stdin.close()
        if worker.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                worker.terminate()
        await worker.wait()


async def run(target, show, confirm):
    if not empty_state(target):
        raise FileExistsError()
    show('setup_wait')
    with await asyncio.wait_for(accept(), 600) as sock:
        channel = Channel(sock)
        code = await asyncio.wait_for(channel.connect(), 10)
        show('setup_match', code)
        if not await asyncio.wait_for(confirm(), 120):
            return False
        await channel.send(b'confirmed')
        show('setup_token')
        with tempfile.TemporaryDirectory(dir=target.parent, prefix='.setup-') as tmp:
            return await asyncio.wait_for(relay(channel, Path(tmp)/'state', target, show), 900)
