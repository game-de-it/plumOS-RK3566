"""Private Muse connection for a previously paired device. Never expose shell commands."""
import asyncio
import downloads
import copy
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import time
import uuid
from contextlib import asynccontextmanager, aclosing

logging.disable(logging.CRITICAL)
from musegadget import config, identity, service, muse_api, server_hosts, link_client, __version__
from musegadget.link_client import Header, HttpStream, MAX_STREAM_BUFFER_BYTES, REQUEST_TIMEOUT_S
from musegadget.muse_turn import MuseTurn, ReplayScope
from typing import Sequence, AsyncIterator

# Adapted from LinkSession.stream_http, using the gadget service for media.
# Copyright (c) Meta Platforms, Inc. and affiliates. Apache-2.0, see SDK-LICENSE.
class MediaSession(link_client.LinkSession):
    @asynccontextmanager
    async def gadget_stream(
        self, method: str, path: str, body: bytes = b"", *, headers: Sequence[Header] = (),
        max_buffer_bytes: int = MAX_STREAM_BUFFER_BYTES,
    ) -> AsyncIterator[HttpStream]:
        """Open a bounded HTTP response stream; closing it cancels its request.

        The response status and headers are available on entry. Consumers
        iterate byte chunks without holding up the control stream. Pending
        chunks coalesce into 16 KiB buffers. A consumer that exceeds its byte
        budget fails independently; the default budget is 1 MiB.
        """
        if not self._running:
            raise ConnectionError("Muse session is not connected")
        stream = HttpStream(max_buffer_bytes)
        stream_id = None

        def encrypt():
            nonlocal stream_id
            encrypted = self._transport.encrypt_http_request(
                method, path, body, service="gadget", headers=self._http_headers(headers),
            )
            stream_id = encrypted.stream_id
            self._streams[stream_id] = stream
            return encrypted

        try:
            await self._send_complete(encrypt)
            await asyncio.wait_for(stream.ready, REQUEST_TIMEOUT_S)
            yield stream
        finally:
            if stream_id is not None:
                self._streams.pop(stream_id, None)
                if not stream.ended and not stream.reset_requested:
                    stream.reset_requested = True
                    await self._send_complete(lambda: self._transport.encrypt_reset(stream_id, service="gadget", reason="consumer closed"))
            stream.close()



class Unpaired(Exception):
    pass


def pairing():
    state, p = config.pairing_state()
    if state != config.VALID or not config.pairing_owner(p):
        raise Unpaired
    if not (config.sdk_token_hint(config.sdk_token()) == p['sdk_token_hint']
            and server_hosts.api_allowed(p.get('api_url_v2'))
            and server_hosts.noise_allowed(p.get('noise_host'))):
        raise Unpaired
    return p


def owner():
    return hashlib.sha256(str(config.pairing_owner(pairing())).encode()).hexdigest()


def connect():
    p = pairing()
    node = identity.load_or_create().node_id
    if p['node_id'] != node:
        raise Unpaired
    root = muse_api.api_root(p.get('api_url_v2', ''))
    refresh = p.get("access_token_saved_at", 0) < time.time()-service.TOKEN_REFRESH_AGE_S
    for attempt in range(2):
        if refresh or attempt:
            if config.rotation_journaled(p):
                raise Unpaired
            _, p = service.rotate_tokens(p, node, root, config.sdk_token())
            if not p:
                raise ConnectionError
        vms, code = muse_api.fetch_vms_with_status(p['access_token'], root)
        if code != 401 or refresh:
            break
    if code != 200:
        raise ConnectionError
    vm = service.select_vm(vms, p.get('preferred_vm_id'))
    if not vm:
        raise ConnectionError

    def deny(*args, **kwargs):
        raise PermissionError

    device = link_client.DeviceDescription(node_id=node, display_name='plumOS',
                                            version=__version__, commands={})
    vm_id = muse_api.vm_session_id(vm)
    session = MediaSession(
        noise_host=server_hosts.noise_host(p.get('noise_host')),
        vm_id=vm_id, vm_auth_token=vm['vm_auth_token'],
        device=device, run_command=deny,
        owner_guard=lambda: config.pairing_is(config.pairing_owner(p)))

    session.wake_id = vm_id
    return session


class WakeGate:
    """Foreground-only wake, following the pinned Linux SDK's service policy.

    LinkSession handles registration but only Service normally asks to wake.
    Do not run the command service. Keep the cooldown across app launches
    in /run, independent of RTC/NTP changes and without writing to the SD.
    No tokens or raw VM IDs are stored.
    The caller holds the application's exclusive running.lock.
    """
    def __init__(self, root):
        self.path = root/'wake.json'
        self.floor = 0
        self.holds = {}
        try:
            state = json.loads(self.path.read_text())
            self.floor = float(state['floor'])
            self.holds = {key: (float(until), float(backoff), str(result))
                          for key, (until, backoff, result) in state['holds'].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def save(self):
        tmp = self.path.with_suffix('.tmp')
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            tmp.write_text(json.dumps(dict(floor=self.floor, holds=self.holds)))
            tmp.replace(self.path)
        except OSError:
            pass  # The in-memory cooldown still applies.

    def request(self, session, stop):
        # Executed in a worker thread, even if the UI has since been closed.
        if stop.is_set() or not session.owned():
            raise Unpaired
        now = time.monotonic()
        key = hashlib.sha256(session.wake_id.encode()).hexdigest()
        until, backoff, message = self.holds.get(key, (0, 0, 'wake_wait'))
        if now < max(until, self.floor):
            return message, None
        p = pairing()
        api = muse_api.api_root(p.get('api_url_v2', ''))
        self.floor = now + service._jittered(service.WAKE_INTERVAL_S)
        self.save()
        if stop.is_set() or not session.owned():
            raise Unpaired
        reply = muse_api.wake_vm(p['access_token'], session.wake_id, api)
        if not session.owned():
            raise Unpaired
        code = reply.status
        until = 0
        if code in (401, 403, 404):
            # This refuses the wake only. Never discard or rotate credentials here.
            message, backoff = 'wake_phone', 0
            until = time.monotonic() + service._jittered(service.WAKE_REFUSED_INTERVAL_S)
        elif code == 429 or (code == 503 and reply.retry_after is not None):
            message = 'wake_limit'
            hold = service._WakeHold(backoff=backoff)
            delay = service.Service._limited_wait(hold, reply.retry_after)
            until = time.monotonic() + service._jittered(delay)
            backoff = hold.backoff
        elif code is not None and 200 <= code < 300:
            message, backoff = 'wake_wait', 0
        else:
            message = 'wake_error'
        self.holds[key] = (until, backoff, message)
        self.save()
        return message, code or 0


class AvatarPending(Exception):
    """Identity is available before all outfit variants have been published."""


class Cache:
    """One complete generation per paired owner. Never store remote URLs."""
    def __init__(self, root):
        self.root = root / owner()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.muse_name = None
        self.pairs = {}
        self.index = self.root / 'current'
        self.current = None
        if self.index.exists():
            key = self.index.read_text()
            if re.fullmatch('[a-f0-9]{64}', key) and (self.root/key/'idle.mp4').is_file():
                self.current = self.root / key

    def clip(self, name):
        if self.current:
            path = self.current / (name+'.mp4')
            return path if path.is_file() else self.current/'idle.mp4'
        return '-'

    @staticmethod
    async def download(s, url, file):
        async with s.gadget_stream('GET', url, headers=[Header('Accept', 'video/mp4')],
                                   max_buffer_bytes=4<<20) as stream:
            if stream.status != 200:
                raise ConnectionError
            with file.open('wb') as output:
                async for chunk in stream:
                    if output.tell()+len(chunk) > 12<<20:
                        raise ValueError
                    output.write(chunk)
        with file.open('rb') as f:
            if f.read(8)[4:] != b'ftyp':
                raise ValueError

    async def prepare_masks(self, s, generate, progress):
        # The light movie always remains usable. The dark movie is transient.
        # The generation directory already keys the light URLs and update time.
        count = 0
        generated = 0
        for movie in self.current.glob('*.mp4'):
            if movie.stem not in self.pairs:
                movie.with_suffix('.mp4.mask').unlink(missing_ok=True)
                movie.with_suffix('.mask-id').unlink(missing_ok=True)
        for name, url in self.pairs.items():
            light = self.current/(name+'.mp4')
            mask = self.current/(name+'.mp4.mask')
            mark = self.current/(name+'.mask-id')
            key = hashlib.sha256(('v1:'+url).encode()).hexdigest()
            if (mask.is_file() and mark.is_file() and
                    mark.read_text() == f'{key} {mask.stat().st_size}'):
                count += 1
                continue
            # Never combine a new pair with the previous mask, even if the
            # transfer times out or the app is closed during generation.
            mask.unlink(missing_ok=True)
            mark.unlink(missing_ok=True)
            progress(name)
            dark = self.current/'dark.part'
            pending = self.current/'mask.part'
            try:
                start = time.monotonic()
                await self.download(s, url, dark)
                decode = time.monotonic()
                await generate(light, dark, pending)
                duration = time.monotonic()-decode
                if owner() != self.root.name:
                    raise Unpaired
                pending.replace(mask)
                mark.write_text(f'{key} {mask.stat().st_size}')
                count += 1
                generated += 1
                progress(name, decode-start, duration)
            except (OSError, ValueError, RuntimeError, TimeoutError):
                # A single variant may not exist or may have different timing.
                mask.unlink(missing_ok=True)
                mark.unlink(missing_ok=True)
            finally:
                pending.unlink(missing_ok=True)
                dark.unlink(missing_ok=True)
        return count, generated

    def masks_current(self):
        for name, url in self.pairs.items():
            mask = self.current/(name+'.mp4.mask')
            mark = self.current/(name+'.mask-id')
            key = hashlib.sha256(('v1:'+url).encode()).hexdigest()
            if not (mask.is_file() and mark.is_file() and
                    mark.read_text() == f'{key} {mask.stat().st_size}'):
                return False
        return {p.name[:-9] for p in self.current.glob('*.mp4.mask')} == self.pairs.keys()

    @staticmethod
    def same_media(old, new):
        # Timestamps and URLs can change without any new animation.
        def assets(folder):
            return {p.name for p in folder.iterdir() if p.suffix in ('.mp4', '.mask')}
        names = assets(new)
        if names != assets(old):
            return False
        for name in names:
            with (old/name).open('rb') as a, (new/name).open('rb') as b:
                while True:
                    block = a.read(131072)
                    if block != b.read(131072):
                        return False
                    if not block:
                        break
        return True

    async def sync(self, s, check, *, prepare=None, keep_previous=False):
        # No partial name, video or mask changes are visible during downloads.
        staged = copy.copy(self)
        result = await staged._sync(s, check, prepare, keep_previous)
        self.current, self.muse_name, self.pairs = staged.current, staged.muse_name, staged.pairs
        return result

    async def _sync(self, s, check, prepare, keep_previous):
        response = await s.request("GET", "/api/gadget/identity", service="gadget",
                                   headers=s._http_headers())
        if not response['ok']:
            raise ConnectionError
        info = response['response']['result']
        # Names can change without new video URLs. Keep them in memory only.
        name = info.get('name')
        if not isinstance(name, str) or not name.strip():
            name = getattr(s, 'muse_name', None)
        self.muse_name = name if isinstance(name, str) else None
        avatar = info.get('avatar')
        clips = avatar.get('video_variants') if isinstance(avatar, dict) else None
        if not isinstance(clips, dict):
            raise AvatarPending
        self.pairs = {}
        urls = {}
        for name in ('idle', 'waking', 'working', 'making_something'):
            options = clips.get(name) or {}
            url = options.get('light') or options.get('dark')
            if not url:
                continue
            if not re.fullmatch(r'/api/gadget/identity/avatar\?[!-~]{1,1024}', url):
                raise ValueError
            urls[name] = url
            dark = options.get('dark')
            if (options.get('light') and isinstance(dark, str) and dark != url
                    and re.fullmatch(r'/api/gadget/identity/avatar\?[!-~]{1,1024}', dark)):
                self.pairs[name] = dark
        if 'idle' not in urls:
            raise AvatarPending
        # The service can return only light clips partway through an outfit
        # change. Do not replace a usable transparent set with opaque movies.
        if self.current:
            for role in ('idle', 'working', 'waking'):
                if role not in urls and (self.current/(role+'.mp4')).is_file():
                    raise AvatarPending
                if (prepare and role not in self.pairs
                        and (self.current/(role+'.mp4.mask')).is_file()):
                    raise AvatarPending
        version = json.dumps([info.get('updated_ms'), urls], sort_keys=True).encode()
        key = hashlib.sha256(version).hexdigest()
        # Keep the original cache key compatible with previously paired units.
        paired_key = hashlib.sha256(version+json.dumps(self.pairs,sort_keys=True).encode()).hexdigest()
        old = self.current
        alias = old/'equivalent' if old else None
        known = alias.read_text() if alias and alias.is_file() else old.name if old else None
        reuse = (known in (key, paired_key)
                 and all((old/(n+'.mp4')).is_file() for n in urls))
        if reuse and (not prepare or self.masks_current()):
            return 'cached'
        if prepare:
            key = paired_key if old != self.root/paired_key else key
        dest = self.root/key
        tmp = self.root/'staging'
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir()
        try:
            for name, url in urls.items():
                file = tmp / (name+'.mp4')
                if reuse:
                    os.link(old/file.name, file)
                else:
                    await self.download(s, url, file)
                    await check(file)
            self.current = tmp
            if prepare and self.pairs:
                await prepare(self)
            same = old and await asyncio.to_thread(self.same_media, old, tmp)
            if owner() != self.root.name:
                raise Unpaired
            if same:
                # The player reopens the current path on each loop. Leave it intact.
                for mark in tmp.glob('*.mask-id'):
                    mark.replace(old/mark.name)
                (tmp/'equivalent').write_text(key)
                (tmp/'equivalent').replace(alias)
                self.current = old
                return 'unchanged'
            if dest.exists():
                shutil.rmtree(dest)
            tmp.rename(dest)
            new = self.root/'new'
            new.write_text(key)
            new.replace(self.index)
            self.current = dest
            for path in self.root.iterdir():
                if keep_previous and path == old:
                    continue
                if path != dest and re.fullmatch('[a-f0-9]{64}', path.name):
                    shutil.rmtree(path, ignore_errors=True)
            return 'synced'
        finally:
            if tmp.exists():
                shutil.rmtree(tmp)


class Conversation:
    def __init__(self):
        self.sid = str(uuid.uuid4())
        self.scope = ReplayScope()

    async def ask(self, session, *, message='', wav=None, voice=True, on_sent=None, image=None, require_text=False):
        opts = dict(session_id=self.sid, output_modality='voice' if voice else 'text')
        turn = MuseTurn(self.sid, owns_chat=True, replay_scope=self.scope)
        if image is not None:
            result = await session.send_image(image, 'image/png', message=message, **opts)
        elif wav is None:
            result = await session.send_chat(message, **opts)
        else:
            result = await session.send_voice(wav, device='mcu-wearable', **opts)
        if not result['ok']:
            raise ConnectionError
        if on_sent:
            on_sent()
        turn.acknowledge(result['response'])
        try:
            async with aclosing(session.subscribe_chat(self.sid)) as events:
                async for event in events:
                    turn.feed(event)
                    for msg in turn.replies.values():
                        # A vision turn can finish an empty message before the answer.
                        if msg.bound and msg.done and msg.message_id and (not require_text or (msg.text or '').strip()):
                            return msg
            raise ConnectionError
        finally:
            turn.retire()


# A generation can finish minutes after the spoken reply. Only revisit the
# handheld's own main conversation, never the separate suggestion thread.
def remember_chat(root, sid):
    if str(uuid.UUID(sid)) != sid:
        raise ValueError
    temp = root / 'last-chat.new'
    temp.write_text(sid)
    temp.replace(root / 'last-chat')


MEDIA_TYPES = {'video/mp4': '.mp4', 'image/png': '.png', 'image/jpeg': '.jpg'}
USER_VOLUME = Path('/storage/user')
FAT_MAX = (1 << 32) - 1


def attachment_nodes(data):
    """Only walk structured attachment fields, never parse chat text or variant URLs."""
    if isinstance(data, list):
        for entry in data:
            yield from attachment_nodes(entry)
    elif isinstance(data, dict) and not data.get('missing'):
        if 'path' in data or 'uri' in data:
            yield data
        for key, value in data.items():
            if key not in ('variants', 'thumbnail', 'preview', 'poster', 'metadata'):
                yield from attachment_nodes(value)


def workspace_path(path):
    if not isinstance(path, str) or not path.startswith('sandbox://workspace/'):
        return False
    parts = path.split('/')[3:]
    return (len(path) <= 2048 and path.isprintable() and not any(c in path for c in '%\\?#')
            and all(part and not part.startswith('.') for part in parts))


def attachments(events, sid):
    seen = set()
    for event in reversed(events):
        e = event.get('payload') or {}
        if event.get('role') != 'assistant' or e.get('session_id') != sid:
            continue
        fields = [e.get(k) for k in ('attachments','resources','presentations','files')]
        if event.get('event_name') == 'delta.presentation':
            fields.append(e.get('data'))
        for item in attachment_nodes(fields):
            path = item.get('path') or item.get('uri')
            if not workspace_path(path):
                continue
            size = item.get('byte_len',item.get('size_bytes'))
            if size is not None and (type(size) is not int or size < 0):
                continue
            pub = item.get('publication_id') or e.get('message_id') or e.get('id') or ''
            key = hashlib.sha256(json.dumps([sid,pub,path]).encode()).hexdigest()
            if key in seen:
                continue
            seen.add(key)
            mime = item.get('mime') or item.get('mime_type') or ''
            suffix = MEDIA_TYPES.get(mime) if isinstance(mime,str) else None
            # Preview limits protect RAM. Saving streams every type directly to SD.
            if (not size or size > (32 if suffix == '.mp4' else 16) << 20 or
                    (path.startswith('sandbox://workspace/video-projects/') and
                     (suffix != '.mp4' or not path.lower().endswith('.mp4')))):
                suffix = None
            yield key, (path, suffix, size)


def media_items(events, sid):
    return [item for _,item in attachments(events,sid) if item[1]]


def current_chat(root):
    try:
        sid = (root/'last-chat').read_text()
    except FileNotFoundError:
        return None
    if str(uuid.UUID(sid)) != sid:
        raise ValueError
    return sid


async def chat_events(session, sid):
    if str(uuid.UUID(sid)) != sid:
        raise ValueError
    reply = await session.request('GET', '/chat/history?session_id='+sid+'&limit=24')
    if reply['status'] != 200:
        raise ConnectionError
    return reply['response']['result']['chat_events']


async def chat_media(session, root):
    sid = current_chat(root)
    if not sid:
        return []
    return media_items(await chat_events(session,sid),sid)


async def download(session, item, f, limit):
    from urllib.parse import quote
    path, _, size = item
    if not workspace_path(path):
        raise ValueError
    route = '/fs/raw/' + quote(path.removeprefix('sandbox://'), safe='/')
    if size is not None and size > limit:
        raise ValueError
    async with session.stream_http('GET', route) as response:
        if response.status != 200:
            raise ConnectionError
        chunks = aiter(response)
        while True:
            chunk = await asyncio.wait_for(anext(chunks,None), 60)
            if chunk is None:
                break
            if f.tell()+len(chunk) > (size if size is not None else limit):
                raise ValueError
            f.write(chunk)
        if size is not None and f.tell() != size:
            raise ValueError


async def fetch_media(session, item, directory):
    suffix = item[1]
    if suffix not in MEDIA_TYPES.values():
        raise ValueError
    target = directory / ('view'+suffix)
    with target.open('xb') as f:
        await download(session,item,f,(32 if suffix == '.mp4' else 16) << 20)
    with target.open('rb') as f:
        head = f.read(12)
    if not {'.mp4': head[4:8] == b'ftyp', '.png': head.startswith(b'\x89PNG\r\n\x1a\n'),
            '.jpg': head.startswith(b'\xff\xd8\xff')}[suffix]:
        raise ValueError
    return target


def export_name(path):
    import unicodedata
    name = unicodedata.normalize('NFC',path.rsplit('/',1)[-1])
    name = ''.join('_' if c in '<>:"/\\|?*' or unicodedata.category(c)[0]=='C' else c
                   for c in name).strip(' .') or 'file'
    if re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]',name.split('.')[0].rstrip(),re.I):
        name = '_'+name
    stem, ext = os.path.splitext(name)
    if len(ext.encode()) > 64:
        stem, ext = name, ''
    return stem.encode()[:220-len(ext.encode())].decode(errors='ignore')+ext


def publish_file(tmp, name):
    # FAT has no hard links. Linux RENAME_NOREPLACE atomically preserves
    # existing files, including case-only collisions and concurrent FTP writes.
    import ctypes
    import errno
    rename = ctypes.CDLL(None,use_errno=True).renameat2
    stem, ext = os.path.splitext(name)
    for n in range(1,10001):
        target = tmp.with_name(name if n==1 else f'{stem} ({n}){ext}')
        if rename(-100,os.fsencode(tmp),-100,os.fsencode(target),1)==0:
            return target
        error = ctypes.get_errno()
        if error != errno.EEXIST:
            raise OSError(error,os.strerror(error))
    raise FileExistsError


async def save_attachment(session, root, key, item):
    import errno
    import tempfile
    receipts = root/'saved-files'
    receipt = receipts/key
    if receipt.exists():
        return None
    name = export_name(item[0])
    folder = downloads.folder(USER_VOLUME, downloads.category(name), create=True)
    size = item[2]
    if size is not None:
        if size > FAT_MAX:
            raise OSError(errno.EFBIG,'FAT32')
        if size > shutil.disk_usage(folder).free:
            raise OSError(errno.ENOSPC,'SD1')
    receipts.mkdir(exist_ok=True,mode=0o700)
    f = tempfile.NamedTemporaryFile(dir=folder,prefix='.muse-',suffix='.part',delete=False)
    tmp = Path(f.name)
    try:
        with f:
            await download(session,item,f,FAT_MAX)
            f.flush()
            os.fsync(f.fileno())
        result = publish_file(tmp,name)
        receipt.touch(mode=0o600)
        return result
    finally:
        tmp.unlink(missing_ok=True)
