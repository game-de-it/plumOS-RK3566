import asyncio
import fcntl
from functools import lru_cache
import json
import os
import signal
import struct
import tempfile
import time
import traceback
import zlib
from pathlib import Path

import bridge
import device
import dialog
import layers
import themes

A, B, X, Y, L1, R1, SELECT, START = 305, 304, 307, 308, 310, 311, 314, 315
UP, DOWN, LEFT, RIGHT = 544, 545, 546, 547
LIST_STEPS = {UP: -1, DOWN: 1, LEFT: -4, RIGHT: 4}
SETTINGS = device.ROOT/'config/system/settings.json'
LATIN = dialog.locale(SETTINGS) not in ('ch','ja')
T = dialog.language(SETTINGS)
HELP = T['home_hint']
BACK = T['retry']
SPACE = '0'*39
SYNC_INTERVAL = 900
PENDING_RETRY = 10


def number(n):
    if LATIN:
        return str(n)
    return ('－' if n < 0 else '') + ''.join(chr(ord(c)+0xfee0) for c in str(abs(n)))


def status(label):
    print(int(time.monotonic()), label, flush=True)


def failure(stage, exc):
    where = traceback.extract_tb(exc.__traceback__)[-1]
    status(f'{stage} {type(exc).__name__} {where.name}:{where.lineno}')


@lru_cache(maxsize=1)
def load_font():
    glyphs = {}
    for line in (device.HOME/T['font']).read_text().split('STARTCHAR ')[1:]:
        code = int(line.split('ENCODING ')[1].splitlines()[0])
        if code < 0:
            continue
        rows = line.split('BITMAP\n')[1].splitlines()[:13]
        glyphs[chr(code)] = ''.join(row[:3].ljust(3, '0') for row in rows)
    # The Japanese font takes precedence. Load only missing glyphs.
    fallback = zlib.decompress((device.HOME/'fallback.z').read_bytes())
    for code, *rows in struct.iter_unpack('>14H',fallback):
        c = chr(code)
        if c not in glyphs or (LATIN and dialog.compact(c)):
            glyphs[c] = ''.join(f'{bits:03x}' for bits in rows)
    return glyphs


class App:
    def __init__(self, player):
        self.player = player
        self.ticket = 0
        self.font = load_font()
        self.cache = None
        self.stop = asyncio.Event()
        self.unpair_requested = False
        self.reconnect_menu = None
        self.retry = asyncio.Event()
        self.resume = asyncio.Event()
        self.resume.set()
        self.notice = None
        self.wake = None
        self.sync_now = asyncio.Event()
        self.cache_lock = asyncio.Lock()
        self.pending_tip = None
        self.tip_timer = None
        self.connected = False
        self.start_down = False
        self.start_combo = False
        self.brightness = asyncio.Queue(maxsize=20)
        self.release = asyncio.Event()
        self.held = None
        self.floor = {}
        self.internal = True
        self.layers = layers.Layers()
        self.actions = asyncio.Queue(maxsize=1)
        self.ready = False
        self.busy = None
        self.menu = 'home'
        self.cursor = self.page = 0
        self.previous = 'home'
        self.reading = None
        self.line = ''
        self.choices = []
        self.started = False
        self.conversation = bridge.Conversation()

    @property
    def line(self):
        return self._line

    @line.setter
    def line(self, text):
        self._line = text
        self.pages = dialog.pages(text, LATIN)
        self.page = 0

    def turn_page(self, key):
        step = 1 if key == RIGHT else -1
        self.page = min(len(self.pages)-1, max(0, self.page+step))

    def show_reply(self, clip, status=None, *args, **kwargs):
        tip = status or T['response_hint']
        if len(self.pages)>1:
            fmt = T['paging_busy' if status else 'paging']
            tip = fmt.format(page=self.page+1, total=len(self.pages), status=status)
            kwargs['arrows'] = int(self.page>0) | (int(self.page+1<len(self.pages)) << 1)
        self.show(clip, self.pages[self.page], tip, *args, **kwargs)
        # Don't replace a frame until the player acknowledges the audio start.
        if status and not kwargs.get('confirm'):
            self.reading = (clip, status, args)

    def render(self, line):
        # Pack compact letters into the existing 12x13 renderer protocol.
        if LATIN and line:
            rows = [0]*13
            used = 0
            for c in line:
                width = 8 if dialog.compact(c) else 12
                if used + width > 324:
                    break
                glyph = self.font.get(c, self.font['?'])
                for y in range(13):
                    bits = int(glyph[y*3:y*3+3],16)
                    rows[y] = rows[y]<<width | (bits >> (12-width))
                used += width
            cells = (used+11)//12
            pad = cells*12-used
            return ''.join(f'{((r<<pad)>>shift)&4095:03x}'
                           for shift in range((cells-1)*12,-1,-12) for r in rows)
        codes = []
        for c in line[:27]:
            if '!' <= c <= '~':
                c = chr(ord(c)+0xfee0)
            if c == ' ':
                c = '　'
            codes.append(self.font.get(c, self.font.get('？', SPACE)))
        return ''.join(codes) or '-'

    def show(self, clip, title, tips, items=(), selected=-1, *, confirm=0, arrows=0):
        path = self.cache.clip(clip) if self.cache else '-'
        self.reading = None
        if self.tip_timer:
            self.tip_timer.cancel()
            self.tip_timer = None
        if self.pending_tip and self.ready and self.menu in ('home','reply','topics','options'):
            tips, self.pending_tip = self.pending_tip, None
            self.tip_timer = asyncio.get_running_loop().call_later(2, self.clear_tip)
        top, sep, bottom = title.partition('\n')
        if not sep:
            if len(title) > dialog.width(title,LATIN):
                top, _, bottom = dialog.pages(title, LATIN)[0].partition('\n')
        lines = [top, bottom, *items, *(['']*(4-len(items))), tips]
        data = ' '.join(self.render(x) for x in lines)
        preview = self.cursor if self.menu == 'image_list' else None
        tokens = self.layers.tokens(preview)
        if self.menu == 'themes':
            start = self.list_start(len(themes.KEYS))
            colors = themes.colors(themes.KEYS[self.cursor], themes.KEYS[start:start+4])
        else:
            colors = themes.colors(self.layers.theme)
        if arrows:
            colors += f' p{arrows}'
        self.player.stdin.write(f'{path} {selected} {confirm} {data} {tokens} {colors}\n'.encode())
        if not title.startswith(T['mic']):
            status(clip)

    def change(self, menu):
        self.menu, self.cursor, self.page = menu, 0, 0
        status("menu " + menu)

    def question_label(self, template):
        name = dialog.clean(self.cache.muse_name or '') if self.cache else ''
        name = name or T['muse_fallback']
        # Keep the whole action visible even if the name is very long.
        available = 324 - sum(8 if LATIN and dialog.compact(c) else 12
                              for c in template.format(name=''))
        room = max(1, available//(8 if LATIN and all(map(dialog.compact,name)) else 12))
        if len(name) > room:
            name = name[:room-1] + '…'
        return template.format(name=name)

    def list_start(self, size):
        return min(max(0, self.cursor-2), max(0, size-4))

    def list_view(self, title, tips, entries, label):
        base = self.list_start(len(entries))
        rows = []
        for entry in entries[base:base+4]:
            name = label(entry)
            limit = dialog.width(name,LATIN)
            rows.append(name if len(name)<=limit else name[:limit-3]+'…'+name[-2:])
        position = (' ' if LATIN else '　') + f'{self.cursor+1}/{len(entries)}'
        self.show('idle', title+position, tips, rows, self.cursor-base)

    def display(self):
        items, tips, text = [], T['mic_keys'], ''
        if self.menu == 'home':
            items, text, tips = list(T['home']), T['welcome'], HELP
            if self.line:
                items[:3] = [T['new_topic'], T['new_question'], T['resume']]
                text = T['continue']
            items[1] = self.question_label(items[1])
        elif self.menu == 'topics':
            return self.list_view(T['topic_title'], T['choose_hint'], T['topics'], str)
        elif self.menu == 'options':
            output = T['internal' if self.internal else 'auto']
            theme = T['theme_names'][self.layers.theme]
            items = [s.format(output=output, theme=theme) for s in T['options']]
            return self.list_view(T['settings'], T['setting_hint'], items, str)
        elif self.menu == 'themes':
            def label(key):
                saved = T['theme_saved'] if key == self.layers.theme else ''
                return T['theme_names'][key] + saved
            return self.list_view(T['theme_title'], T['theme_hint'], themes.KEYS, label)
        elif self.menu == 'layers':
            items = [T[k]+'　'+self.layers.label(k, self.layers.selected[k], T)
                     for k in layers.KINDS] + [T['layer_both_off'], T['layer_back']]
            text,tips = T['layers'],T['layer_menu_hint']
        elif self.menu == 'image_list':
            kind = self.layers.kind
            return self.list_view(T[kind], T['layer_hint'], self.layers.entries,
                                  lambda name: self.layers.label(kind, name, T))
        elif self.menu == 'unpair':
            items, text, tips = T['unpair_options'], T['unpair'], T['confirm_hint']
        elif self.menu == 'confirm':
            items, text, tips = T['confirm_options'], T['confirm'], T['confirm_hint']
        elif self.menu == 'reply':
            return self.show_reply('idle', None, self.choices, self.cursor)
        else:
            text = T[self.menu]
        self.show('idle', text, tips, items, self.cursor)

    def keys(self, fd):
        try:
            events = os.read(fd, 24*32)
        except BlockingIOError:
            return
        except OSError:
            events = b''
        if not events:
            self.stop.set()
        for _, _, kind, key, down in struct.iter_unpack('llHHi', events):
            if kind == 0 and key == 3:  # SYN_DROPPED
                self.start_down = False
            if kind == 1 and down != 2:
                self.key(key, down)

    def key(self, key, down):
        # EVIOCGRAB keeps the system shortcut daemon from seeing this pad.
        # Commit START on release only when it wasn't part of a chord.
        if key == START:
            if down:
                self.start_down, self.start_combo = True, False
                return
            pending = self.start_down and not self.start_combo
            self.start_down = False
            if not pending:
                return
            down = True
        elif self.start_down and key in (LEFT, RIGHT):
            self.start_combo = True
            if down and not self.brightness.full():
                self.brightness.put_nowait('up' if key == RIGHT else 'down')
            return
        if key == self.held and not down:
            self.held = None
            self.release.set()
        elif down and self.ready:
            self.ready = False
            if key in (Y, R1):
                self.held = key
                self.release.clear()
            self.actions.put_nowait(key)
        elif down and key in (LEFT, RIGHT) and self.busy and self.reading and len(self.pages)>1:
            clip, tip, args = self.reading
            self.turn_page(key)
            self.show_reply(clip, tip, *args)
        elif down and key == B and self.busy:
            self.busy.cancel()

    async def adjust_brightness(self):
        while True:
            direction = await self.brightness.get()
            try:
                proc = await asyncio.create_subprocess_exec(
                    '/bin/busybox', 'sh', device.ROOT/'bin/plumos-display-control', direction,
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                if await proc.wait():
                    status('brightness failed')
            except OSError as exc:
                failure('brightness', exc)

    def confirm_unpair(self, key, *, offline=False):
        if key in (UP, DOWN):
            self.cursor ^= 1
        elif key == A and self.cursor == 1:
            self.unpair_requested = True
            self.stop.set()
        elif key in (B, A, START):
            self.change('offline' if offline else 'options')
            self.cursor = len(T['offline_options'])-1 if offline else len(T['options'])-2

    def confirm_exit(self, key):
        if key in (UP, DOWN):
            self.cursor ^= 1
        elif key == A and self.cursor == 1:
            self.stop.set()
        elif key in (B, A, START):
            self.change('options')
            self.cursor = len(T['options'])-1

    async def microphone(self, key):
        def meter(db, seconds):
            count = device.bars(db)
            bar = '■'*count+'・'*(10-count)
            tips = T['record'] if key == Y else T['quiet' if seconds < 1.6 else 'speak']
            self.show('idle', T['mic']+'　'+bar+'　'+number(db)+(' dBFS' if LATIN else 'ｄＢＦＳ'), tips)
        meter(-96, 0)
        try:
            raw, dev = await device.record(self.release, meter)
            if key == Y:
                return device.wav(raw, self.floor.get(dev, 0))
            floor, peak, detected = device.calibration(raw)
            self.floor[dev] = floor
            low, high = device.dbfs(floor), device.dbfs(peak)
            status(f'local mic floor {low} signal {high} detected {detected}')
            self.show('idle', T['detected' if detected else 'low'],
                      T['levels'].format(low=number(low), high=number(high)))
            await asyncio.sleep(3)
        except (ValueError, RuntimeError, OSError, TimeoutError) as exc:
            failure('mic', exc)
            self.show('idle', T['mic_error'], T['mic_fallback'])
            await asyncio.sleep(2.5)

    async def propose(self, session, avoid):
        # Isolate the formatter from the actual conversation and its audio.
        prompt = T['suggest'].format(line=json.dumps(self.line[:800], ensure_ascii=False),
                                     avoid=json.dumps(avoid, ensure_ascii=False))
        try:
            helper = bridge.Conversation()
            msg = await asyncio.wait_for(helper.ask(session, message=prompt, voice=False), 22)
            items = dialog.suggestions(msg.text, avoid)
            if any(not self.readable(item) for item in items):
                raise ValueError
            status('four choices received')
            return items
        except Exception as exc:
            failure('choices', exc)
            return None

    def readable(self, item):
        return all(c in self.font or ' ' <= c <= '~' for c in item)

    async def refresh(self, session, avoid=()):
        self.show_reply('working', T['suggesting'])
        result = await self.propose(session, avoid)
        self.choices = result or list(T['fallback'])
        self.cursor = 0
        if not result:
            self.show_reply('idle', T['fallback_notice'], self.choices)
            await asyncio.sleep(1.3)

    async def show_speaker(self):
        self.ticket += 1
        ticket = self.ticket
        self.show_reply('idle', T['playing'], confirm=ticket)
        await self.player.stdin.drain()
        while True:
            reply = await self.player.stdout.readline()
            if not reply:
                raise ConnectionError
            seq, presented = map(int, reply.split())
            if seq != ticket:  # A previous turn may have been cancelled.
                continue
            if not presented:
                raise RuntimeError('video')
            self.reading = ('idle', T['playing'], ())
            status('idle presented')
            return

    async def speak(self, session, mid):
        try:
            audio = await asyncio.wait_for(self.conversation.audio(session, mid), 40)
            with tempfile.TemporaryDirectory(dir='/tmp') as folder:
                file = Path(folder)/'reply.mp3'
                file.write_bytes(audio)
                await asyncio.wait_for(self.show_speaker(), 2)
                status('play start')
                await asyncio.wait_for(device.run('play', file, internal=self.internal), 180)
                status('played')
        except Exception as exc:
            failure('play', exc)
            self.show_reply('idle', T['no_audio'])
            await asyncio.sleep(1.5)

    async def chat(self, session, message='', wav=None):
        self.show('working', T['loading'], T['cancel'])
        try:
            msg = await asyncio.wait_for(self.conversation.ask(session, message=message, wav=wav), 65)
        except Exception as exc:
            failure('request', exc)
            self.show('idle', T['request_error'], T['cancel'])
            await asyncio.sleep(2)
            return
        self.started = True
        self.line = dialog.clean(msg.text) or T['voice_only']
        self.change('reply')
        self.choices = list(T['fallback'])
        self.show_reply('working', T['suggesting'])
        # Only the main voice reply has a TTS request. A second chat supplies text.
        task = asyncio.create_task(self.propose(session, ()))
        try:
            await self.speak(session, msg.message_id)
            if not task.done():
                self.show_reply('idle', T['suggesting'])
            items = await task
            if items:
                self.choices = items
            else:
                self.show_reply('idle', T['fallback_notice'], self.choices)
                await asyncio.sleep(1.3)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    def open_themes(self):
        self.change('themes')
        self.cursor = themes.KEYS.index(self.layers.theme)

    async def theme_action(self, key, *, offline=False):
        if key in LIST_STEPS:
            self.cursor = (self.cursor + LIST_STEPS[key]) % len(themes.KEYS)
            return
        if key == A:
            try:
                self.layers.save({}, theme=themes.KEYS[self.cursor])
            except OSError:
                self.show('idle', T['layer_error'], T['theme_hint'])
                await asyncio.sleep(1.2)
                return
        elif key not in (B, START):
            return
        self.change('offline' if offline else 'options')
        self.cursor = 3 if offline else 4

    async def image_action(self, session, key):
        picker = self.menu == 'image_list'
        if key in (UP, DOWN):
            size = len(self.layers.entries) if picker else 4
            self.cursor = (self.cursor + (1 if key == DOWN else -1)) % size
            return
        if key in (B, START) or (not picker and self.cursor == 3 and key == A):
            if picker:
                self.change('layers')
                self.cursor = layers.KINDS.index(self.layers.kind)
            else:
                self.change('options' if session else 'offline')
                self.cursor = 3 if session else 2
            return
        if key != A:
            return
        if not picker and self.cursor < 2:
            kind = layers.KINDS[self.cursor]
            index = self.layers.open(kind)
            # A first visit after starting with background OFF can have no
            # matte yet. Prepare it before preview, never on every button.
            if (kind == 'background' and session and self.cache and self.cache.pairs
                    and self.cache.current and not (self.cache.current/'idle.mp4.mask').is_file()
                    and (len(self.layers.entries)>2 or
                         any(p.is_file() for p in self.layers.paths(kind, '')))):
                try:
                    await asyncio.wait_for(self.ensure_masks(session), 60)
                except bridge.Unpaired:
                    raise
                except Exception as exc:
                    failure('preview', exc)
                    self.show('idle', T['wall_error'], T['wait'])
                    await asyncio.sleep(1.2)
            self.change('image_list')
            self.cursor = index
            return
        if picker:
            kind = self.layers.kind
            name = self.layers.entries[self.cursor]
            if name is not None:
                try:
                    if not await device.valid_layer(kind, self.layers.paths(kind, name)):
                        raise ValueError('unavailable')
                    if kind == 'background' and session:
                        await self.ensure_masks(session)
                except bridge.Unpaired:
                    raise
                except Exception as exc:
                    failure('layer', exc)
                    self.show('idle', T['wall_error' if kind == 'background' and
                                       isinstance(exc, ConnectionError) else 'layer_invalid'], T['layer_hint'])
                    await asyncio.sleep(1.2)
                    return
            changes = {kind: name}
        else:
            changes = dict.fromkeys(layers.KINDS)
        try:
            self.layers.save(changes)
        except OSError:
            self.show('idle', T['layer_error'], T['layer_menu_hint'])
            await asyncio.sleep(1.2)
            return
        self.change('layers')
        self.cursor = layers.KINDS.index(kind) if picker else 2

    async def handle(self, session, key):
        idx = self.cursor
        if self.menu == 'themes':
            await self.theme_action(key)
        elif self.menu in ('layers','image_list'):
            await self.image_action(session, key)
        elif self.menu == 'unpair':
            self.confirm_unpair(key)
        elif self.menu == 'confirm':
            self.confirm_exit(key)
        elif self.menu == 'topics' and key in LIST_STEPS:
            self.cursor = (idx + LIST_STEPS[key]) % len(T['topics'])
        elif key in (UP, DOWN) and self.menu in ('home','options','reply'):
            size = len(T['options']) if self.menu == 'options' else 4
            self.cursor = (idx + (1 if key == DOWN else -1)) % size
        elif key in (LEFT, RIGHT) and self.menu == 'reply':
            self.turn_page(key)
        elif key == B:
            if self.menu != 'home':
                target = {'options':self.previous, 'check_help':'options'}.get(self.menu, 'home')
                self.change(target)
        elif key == START:
            if self.menu in ('options', 'check_help'):
                self.change(self.previous)
            else:
                self.previous = self.menu
                self.change('options')
        elif key == SELECT:
            self.change('topics')
        elif key == L1:
            self.internal = not self.internal
            if self.menu != 'options':
                self.show('idle', T['internal' if self.internal else 'auto'], T['setting_hint'])
                await asyncio.sleep(.8)
        elif key in (Y, R1):
            wav = await self.microphone(key)
            if wav and not self.stop.is_set():
                await self.chat(session, wav=wav)
        elif key == X and self.menu == 'reply':
            await self.refresh(session, self.choices)
        elif key == A:
            if self.menu == 'home':
                if idx == 0:
                    self.change('topics')
                elif idx == 1:
                    status('leading question')
                    await self.chat(session, T['next_question' if self.line else 'first_question'])
                elif idx == 2:
                    self.change('reply' if self.line else 'mic_help')
                else:
                    self.previous = 'home'
                    self.change('options')
            elif self.menu == 'options':
                if idx == 0:
                    self.internal = not self.internal
                elif idx == 1:
                    self.change('check_help')
                elif idx == 2:
                    self.sync_now.set()
                elif idx == 3:
                    self.change('layers')
                elif idx == 4:
                    self.open_themes()
                elif idx == 5:
                    self.change('unpair')
                else:
                    self.change('confirm')
            elif self.menu == 'topics':
                text = T['topics'][idx]
                if not self.started:
                    text = T['first_message'].format(message=text)
                status('user topic')
                await self.chat(session, text)
            elif self.menu == 'reply':
                status('choice submitted')
                await self.chat(session, self.choices[idx])
        return False

    async def ensure_masks(self, session):
        # A background picker and a refresh must never write the same files.
        async with self.cache_lock:
            await self.build_masks(session, self.cache, visible=True)

    async def build_masks(self, session, cache, *, visible=False):
        def progress(name, transfer=None, decode=None):
            if decode is not None:
                status(f'mask {name} transfer={transfer:.3f} generate={decode:.3f}')
            elif visible:
                self.show('waking', T['matte'], T['wait'])
        count, created = await cache.prepare_masks(session, device.make_mask, progress)
        status(f'masks usable={count} created={created}')
        if not count or count != len(cache.pairs):
            raise ConnectionError('matte')

    def clear_tip(self):
        self.tip_timer = None
        if self.ready and self.connected and not self.reconnect_menu:
            self.display()

    async def sync_avatar(self, session, *, manual=False):
        start = time.monotonic()
        tip = None
        redraw = False
        try:
            async with self.cache_lock:
                old_name = self.cache.muse_name
                name = self.layers.selected['background']
                background = any(p.is_file() and not p.is_symlink()
                                 for p in self.layers.paths('background', name))
                async def prepare(cache):
                    await self.build_masks(session, cache)
                async with asyncio.timeout(120):
                    result = await self.cache.sync(
                        session, device.check, prepare=prepare if background else None,
                        keep_previous=True)
                status('sync ' + result)
                renamed = dialog.clean(old_name or '') != dialog.clean(self.cache.muse_name or '')
                if result == 'synced':
                    tip = T['avatar_changed']
                elif renamed and old_name:
                    tip = T['name_changed']
                # First fetch of a name is not a rename. Only the home label changes.
                redraw = bool(tip) or (renamed and self.menu == 'home')
        except bridge.Unpaired:
            raise
        except bridge.AvatarPending:
            status('sync pending')
            return True
        except Exception as exc:
            failure('sync', exc)
            if manual or not self.cache.current:
                tip = T['sync_error']
                redraw = True
        status(f'sync seconds={time.monotonic()-start:.3f}')
        if redraw:
            self.pending_tip = tip
            if self.ready:
                self.display()

        return False

    async def refresh_loop(self, session):
        retry = PENDING_RETRY
        while not asyncio.current_task().cancelling():
            manual = self.sync_now.is_set()
            self.sync_now.clear()
            if manual:
                retry = PENDING_RETRY
            pending = await self.sync_avatar(session, manual=manual)
            delay = retry if pending else SYNC_INTERVAL
            retry = min(retry*2, SYNC_INTERVAL) if pending else PENDING_RETRY
            if asyncio.current_task().cancelling():
                return
            try:
                async with asyncio.timeout(delay):
                    await self.sync_now.wait()
            except TimeoutError:
                pass

    async def controls(self, session):
        while True:
            self.ready = True
            self.display()
            try:
                key = await self.actions.get()
            finally:
                self.ready = False
            self.busy = asyncio.create_task(self.handle(session, key))
            try:
                await self.busy
            except asyncio.CancelledError:
                if asyncio.current_task().cancelling():
                    raise
            finally:
                self.busy = None

    async def interact(self, session):
        self.sync_now.clear()
        tasks = [asyncio.create_task(self.controls(session)),
                 asyncio.create_task(self.refresh_loop(session))]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if self.tip_timer:
                self.tip_timer.cancel()
                self.tip_timer = None
            self.pending_tip = None

    async def online(self):
        session = await asyncio.to_thread(bridge.connect)
        stop = asyncio.Event()
        network = asyncio.create_task(session.run(stop))

        async def client():
            await session.wait_registered(timeout=22)
            status('registered')
            self.connected = True
            # Do not steal focus from an exit confirmation.
            await self.resume.wait()
            await self.close_offline()
            await self.interact(session)

        ui = asyncio.create_task(client())
        try:
            await asyncio.wait({network, ui}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            ui.cancel()
            stop.set()
            await asyncio.gather(ui, return_exceptions=True)
            if not self.reconnect_menu:
                self.clear_input()
            outcome = await asyncio.wait_for(network, 8)
            status(outcome.name)
        # wait_registered can also raise when run ends before registration.
        # The transport outcome, especially UNREACHABLE, takes precedence.
        if outcome == bridge.link_client.Outcome.UNREACHABLE:
            self.disconnected(self.notice or 'wake_request')
            reason, code = await asyncio.to_thread(self.wake.request, session, self.stop)
            if code is not None:
                status('wake ' + str(code))
            return reason
        if outcome == bridge.link_client.Outcome.UNPAIRED:
            raise bridge.Unpaired
        if not ui.cancelled():
            ui.result()
        return 'offline'

    def clear_input(self):
        self.ready = False
        if not self.actions.empty():
            self.actions.get_nowait()

    def disconnected(self, reason):
        if not self.reconnect_menu:
            self.notice = reason
            self.reconnect_menu = asyncio.create_task(self.offline())
        elif self.notice != reason:
            self.notice = reason
            if self.menu == 'offline':
                self.list_view(T[reason], BACK, T['offline_options'], str)

    async def close_offline(self):
        if self.reconnect_menu:
            self.reconnect_menu.cancel()
            await asyncio.gather(self.reconnect_menu, return_exceptions=True)
            self.reconnect_menu = None
            self.notice = None

    async def offline(self):
        # Keep exit and manual retry responsive during network requests.
        saved = self.menu, self.cursor, self.page
        if self.menu == 'unpair':
            saved = 'options', len(T['options'])-2, 0
        if self.menu == 'themes':
            saved = 'options', 4, 0
        if self.menu == 'image_list':
            # Drop the unfinished preview before sharing the picker offline.
            saved = 'layers', layers.KINDS.index(self.layers.kind), 0
        self.change('offline')
        try:
            while not self.stop.is_set():
                if self.menu in ('confirm','unpair','layers','image_list','themes'):
                    self.display()
                else:
                    self.list_view(T[self.notice], BACK, T['offline_options'], str)
                self.ready = True
                key = await self.actions.get()
                if self.menu == 'themes':
                    await self.theme_action(key, offline=True)
                elif self.menu in ('layers','image_list'):
                    await self.image_action(None, key)
                elif self.menu == 'unpair':
                    self.confirm_unpair(key, offline=True)
                elif self.menu == 'confirm':
                    self.confirm_exit(key)
                    if self.menu == 'options':
                        self.change('offline')
                elif key == START or (key == A and self.cursor == 0):
                    self.retry.set()
                elif key in (UP, DOWN):
                    self.cursor = (self.cursor + (1 if key == DOWN else -1)) % len(T['offline_options'])
                elif key == A and self.cursor == 3:
                    self.open_themes()
                elif key == A and self.cursor == 4:
                    self.change('unpair')
                elif key == A:
                    self.change('layers' if self.cursor == 2 else 'confirm')
                if self.menu in ('confirm','unpair','layers','image_list','themes'):
                    self.resume.clear()
                else:
                    self.resume.set()
        finally:
            self.clear_input()
            self.resume.set()
            self.menu, self.cursor, self.page = saved

    async def setup(self, target):
        import onboarding
        while not self.stop.is_set() and onboarding.empty_state(target):
            approved = asyncio.Event()
            screen = None

            def present(key, detail=''):
                nonlocal screen
                screen = key
                title, rows, hint = T[key]
                self.show('idle', title, hint, [r.format(value=detail) for r in rows],
                          0 if detail else -1)
                self.clear_input()
                self.ready = True

            async def press():
                while True:
                    key = await self.actions.get()
                    if key == B:
                        self.stop.set()
                        return
                    if key == A and screen == 'setup_match':
                        approved.set()
                    self.ready = True

            keys = asyncio.create_task(press())
            registration = asyncio.create_task(onboarding.run(target, present, approved.wait))
            try:
                done, _ = await asyncio.wait([keys, registration], return_when=asyncio.FIRST_COMPLETED)
                if self.stop.is_set():
                    return
                if registration in done and registration.result():
                    status('setup complete')
                    return
            except Exception as exc:
                failure('setup', exc)
            finally:
                for task in (keys, registration):
                    task.cancel()
                await asyncio.gather(keys, registration, return_exceptions=True)
                self.clear_input()
            if not onboarding.empty_state(target):
                return
            present('setup_retry')
            while True:
                key = await self.actions.get()
                if key == B:
                    self.stop.set()
                    return
                if key == A:
                    break
                self.ready = True

    async def serve(self, reset=False):
        import onboarding
        status('language ' + dialog.locale(SETTINGS))
        base = device.DATA
        while reset or onboarding.pending_unpair(base):
            self.show('idle', T['unpair_busy'], T['wait'])
            try:
                await asyncio.to_thread(onboarding.unpair, base)
            except (OSError, ValueError) as exc:
                failure('unpair', exc)
                self.show('idle', T['unpair_error'], T['unpair_hint'])
                while True:
                    self.ready = True
                    key = await self.actions.get()
                    if key == B:
                        self.stop.set()
                        return
                    if key == A:
                        break
                continue
            status('unpair complete')
            self.show('idle', T['unpair_done'], '')
            await asyncio.sleep(1.2)
            break
        if os.getenv('MUSEGADGET_STATE_DIR'):
            await self.setup(Path(os.environ['MUSEGADGET_STATE_DIR']))
        backoff = 2
        try:
            while not self.stop.is_set():
                self.connected = False
                self.retry.clear()
                try:
                    cache = bridge.Cache(device.DATA/'cache')
                    if not self.cache or self.cache.root != cache.root:
                        self.wake = bridge.WakeGate(Path('/run/plumos-muse')/cache.root.name)
                        self.cache = cache
                    if not self.reconnect_menu:
                        self.show('waking', T['connect'], T['wait'])
                    reason = await self.online()
                except bridge.Unpaired:
                    self.cache = None
                    reason = 'pair'
                except Exception as exc:
                    failure('network', exc)
                    reason = 'offline'
                if self.stop.is_set():
                    return
                self.disconnected(reason)
                if self.connected:
                    backoff = 2
                # A warm VM can return quickly. Wake requests have their own,
                # much longer cooldown, also enforced on manual retries.
                limit = 12 if reason.startswith('wake_') else 60
                delay = None if reason == 'pair' else min(backoff, limit)
                try:
                    await asyncio.wait_for(self.retry.wait(), delay)
                    await asyncio.sleep(.5)
                    backoff = 2
                except TimeoutError:
                    backoff = min(limit, backoff*2)
        finally:
            await self.close_offline()


def gamepad():
    # Prefer the node selected by the FE. Input enumeration varies by board.
    event = os.getenv('PLUMOS_INPUT_EVENT')
    if event:
        return event
    path = Path('/dev/input/by-path/platform-singleadc-joypad-event-joystick')
    if path.is_char_device():
        return path
    for node in Path('/sys/class/input').glob('event*'):
        try:
            if (node/'device/name').read_text().strip() == 'retrogame_joypad':
                return Path('/dev/input')/node.name
        except OSError:
            continue
    raise FileNotFoundError('No handheld gamepad')


async def main(reset=False):
    loop = asyncio.get_running_loop()
    event = gamepad()
    with open(event, 'rb', buffering=0) as pad:
        fd = pad.fileno()
        os.set_blocking(fd, False)
        fcntl.ioctl(fd, 0x40044590, 1)  # EVIOCGRAB
        async with device.process('video', stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE) as player:
            app = App(player)
            loop.add_reader(fd, app.keys, fd)
            for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
                loop.add_signal_handler(sig, app.stop.set)
            tasks = [asyncio.create_task(action) for action in
                     (app.serve(reset), app.stop.wait(), app.adjust_brightness(), player.wait())]
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
                if player.returncode is not None:
                    status(f'video exit {player.returncode}')
            finally:
                loop.remove_reader(fd)
                player.stdin.close()
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                await asyncio.sleep(.18)
            return app.unpair_requested


if __name__ == '__main__':
    os.umask(0o077)
    with (device.DATA/'running.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (device.DATA/'status.log').open('w') as log:
            os.dup2(log.fileno(), 1)
            try:
                # Join network threads, stop the player and discard all chat
                # and avatar state before touching the saved registration.
                reset = False
                while asyncio.run(main(reset)):
                    reset = True
            except Exception as exc:
                failure('app', exc)
                raise SystemExit(1)
