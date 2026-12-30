"""Private Muse connection for a previously paired device. Never expose shell commands."""
import asyncio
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

    async def ask(self, session, *, message='', wav=None, voice=True):
        opts = dict(session_id=self.sid, output_modality='voice' if voice else 'text')
        turn = MuseTurn(self.sid, owns_chat=True, replay_scope=self.scope)
        if wav is None:
            result = await session.send_chat(message, **opts)
        else:
            result = await session.send_voice(wav, device='mcu-wearable', **opts)
        if not result['ok']:
            raise ConnectionError
        turn.acknowledge(result['response'])
        try:
            async with aclosing(session.subscribe_chat(self.sid)) as events:
                async for event in events:
                    turn.feed(event)
                    for msg in turn.replies.values():
                        if msg.bound and msg.done and msg.message_id:
                            return msg
            raise ConnectionError
        finally:
            turn.retire()

    @staticmethod
    async def audio(session, mid):
        data = bytearray()
        async with aclosing(session.stream_tts(mid)) as chunks:
            async for chunk in chunks:
                if len(data)+len(chunk) > 4<<20:
                    raise ValueError
                data.extend(chunk)
        if not data:
            raise ValueError
        return data
