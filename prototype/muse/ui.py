import asyncio
from contextlib import aclosing
import activities
import desk
import downloads
import fcntl
import errno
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
PRODUCTS = ('pictures','movies','voices','notes')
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


async def stream_voice(session, mid, *, internal=False, present=None, primed=None,
                       source='chat', first_limit=40, play_limit=180):
    """Play a single SDK reply. Never feed the decoder before the UI frame is visible."""
    loop = asyncio.get_running_loop()
    start = loop.time()

    def timing(label):
        status(f'{source} voice {label} {round((loop.time()-start)*1000)}ms')

    async with aclosing(session.stream_tts(mid)) as chunks:
        # For the avatar, keep thinking until we have enough MP3 for the
        # decoder probe. Shorter announcements start as soon as EOF arrives.
        prefix = bytearray()
        async with asyncio.timeout(first_limit):
            async for chunk in chunks:
                if not chunk:
                    continue
                if not prefix:
                    timing('first')
                if len(prefix)+len(chunk) > 4<<20:
                    raise ValueError('voice size')
                prefix.extend(chunk)
                if not present or len(prefix)>=3072:
                    break
        if not prefix:
            raise ValueError('empty voice')
        async with asyncio.timeout(play_limit), device.process(
                'speech', stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                env=device.playback_env(internal)) as player:
            if present:
                if await asyncio.wait_for(present(), 3) is False:
                    return
                timing('presented')

            async def feed():
                size = len(prefix)
                player.stdin.write(prefix)
                await player.stdin.drain()
                async for chunk in chunks:
                    size += len(chunk)
                    if size > 4<<20:
                        raise ValueError('voice size')
                    player.stdin.write(chunk)
                    await player.stdin.drain()
                player.stdin.close()
                timing('received')

            async def monitor():
                line = await player.stdout.readline()
                if line == b'primed\n':
                    timing('buffered')
                    if primed is not None and not primed.done():
                        primed.set_result(True)
                    line = await player.stdout.readline()
                if await player.wait():
                    raise RuntimeError('voice output')
                frames, recoveries = map(int,line.split())
                status(f'{source} voice finished frames={frames} recoveries={recoveries}')

            async with asyncio.TaskGroup() as group:
                group.create_task(feed())
                group.create_task(monitor())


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
        self.files_now = asyncio.Event()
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
        self.desk_cfg = desk.Settings(device.DATA/'desk.json')
        self.desk_timer = desk.Schedule()
        self.desk_chat = bridge.Conversation()
        self.actions = asyncio.Queue(maxsize=1)
        self.ready = False
        self.busy = None
        self.game_info = activities.selected_game(os.environ)
        self.menu = 'guide' if self.game_info else 'home'
        self.cursor = self.page = 0
        self.parents = []
        self.split = False
        self.rounds = {}
        self.game = self.genre = self.difficulty = 0
        self.group = self.item = self.mood = 0
        self.saved_kind = None
        self.wall_preview = None
        self.saved_title = T['saved_title']
        self.recent_requests = set()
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

    def render(self, line, *, scroll=False):
        # Pack compact letters into the existing 12x13 renderer protocol.
        if LATIN and line:
            rows = [0]*13
            used = 0
            for c in line:
                width = 8 if dialog.compact(c) else 12
                if not scroll and used + width > 324:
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
        for c in (line if scroll else line[:27]):
            if '!' <= c <= '~':
                c = chr(ord(c)+0xfee0)
            if c == ' ':
                c = '　'
            codes.append(self.font.get(c, self.font.get('？', SPACE)))
        return ''.join(codes) or '-'

    def show(self, clip, title, tips, items=(), selected=-1, *, confirm=0, arrows=0, attachment=None, scroll_row=None, mode=''):
        path = self.cache.clip(clip) if self.cache else '-'
        if attachment:
            path = ('sound:' if self.internal else 'media:')+str(attachment)
        self.reading = None
        if self.tip_timer:
            self.tip_timer.cancel()
            self.tip_timer = None
        if self.pending_tip and self.ready and self.menu in ('home','reply','topics','options','media'):
            tips, self.pending_tip = self.pending_tip, None
            self.tip_timer = asyncio.get_running_loop().call_later(2, self.clear_tip)
        top, sep, bottom = title.partition('\n')
        if not sep:
            if len(title) > dialog.width(title,LATIN):
                top, _, bottom = dialog.pages(title, LATIN)[0].partition('\n')
        lines = [top, bottom, *items, *(['']*(4-len(items))), tips]
        data = ' '.join(self.render(x, scroll=i==scroll_row) for i, x in enumerate(lines))
        preview = self.cursor if self.menu == 'image_list' else None
        tokens = self.layers.tokens(preview)
        if self.menu=='wall_preview' and self.wall_preview:
            tokens = tokens.split()[0]+' @'+self.wall_preview.encode().hex()
        if self.menu == 'themes':
            start = self.list_start(len(themes.KEYS))
            colors = themes.colors(themes.KEYS[self.cursor], themes.KEYS[start:start+4])
        else:
            colors = themes.colors(self.layers.theme)
        if mode: colors += ' '+mode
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

    @staticmethod
    def saved_label(filename):
        name = dialog.clean(filename)
        limit = dialog.width(name, LATIN)
        if len(name) <= limit:
            return name
        suffix = Path(name).suffix[-8:]
        return name[:limit-len(suffix)-1] + '…' + suffix

    def list_start(self, size):
        return min(max(0, self.cursor-2), max(0, size-4))

    def list_view(self, title, tips, entries, label, *, filenames=False):
        base = self.list_start(len(entries))
        rows = []
        selected = self.cursor-base
        for i, entry in enumerate(entries[base:base+4]):
            name = label(entry)
            if filenames:
                rows.append(dialog.clean(name) if i==selected else self.saved_label(name))
            else:
                limit = dialog.width(name,LATIN)
                rows.append(name if len(name)<=limit else name[:limit-3]+'…'+name[-2:])
        position = (' ' if LATIN else '　') + f'{self.cursor+1}/{len(entries)}'
        self.show('idle', title+position, tips, rows, selected,
                  scroll_row=selected+2 if filenames else None)

    def push(self, menu, cursor=0):
        self.parents.append((self.menu,self.cursor,self.page))
        self.change(menu)
        self.cursor=cursor

    def pop(self):
        menu, cursor, page = self.parents.pop() if self.parents else ('home',0,0)
        self.change(menu)
        self.cursor, self.page=cursor,page

    def talk_items(self):
        items=[T['home'][0], self.question_label(T['home'][1]), T['home'][2]]
        if self.line:
            items=[T['resume'], T['new_topic'], self.question_label(T['new_question']), T['home'][2]]
        return items

    def section(self):
        m=self.menu
        if m.startswith('desk_'): return self.desk_section()
        if m=='guide': return '',T['guide']
        if m=='guide_confirm':
            return '',[T['confirm_options'][0],T['send']]
        if m=='talk': return T['tiles'][0], self.talk_items()
        if m in ('play','make','library'):
            return T['tiles'][('play','make','library').index(m)+1],T[m]
        if m=='options': return T['settings'],T['preferences']
        if m=='sound':
            value=T['internal' if self.internal else 'auto']
            return T['preferences'][0],[T['options'][0].format(output=value),T['options'][1]]
        if m=='look':
            return T['preferences'][1],[T['options'][4].format(theme=T['theme_names'][self.layers.theme]),
                                         T['options'][3],T['options'][2]]
        if m=='account':
            return T['preferences'][3],[T['reconnect'] if self.reconnect_menu else T['options'][2],T['options'][7]]
        if m=='need_net':
            return T[self.notice or 'required'],[T['reconnect'],T['on_sd'],T['desk'],T['back']]
        if m=='genres': return T['play'][1],T['genres']
        if m=='difficulties': return T['difficulty'],T['difficulties']
        if m=='continue_game': return T['continue_game'],[T['resume_game'],T['restart_game']]
        if m=='products': return T['make'][self.group],T[PRODUCTS[self.group]]
        if m=='moods': return T['mood'],T['moods']
        if m=='request':
            name=T[PRODUCTS[self.group]][self.item]
            return name+' / '+T['moods'][self.mood],[T['confirm_options'][0],T['send']]
        if m=='topics': return T['topic_title'],T['topics']
        return None

    def display(self):
        m=self.menu
        if m in ('home','offline'):
            name=dialog.clean(self.cache.muse_name or '') if self.cache and isinstance(self.cache.muse_name,str) else ''
            name=name or T['muse_fallback']
            name=name if len(name)<=14 else name[:13]+'…'
            return self.show('idle',name,T['tile_hint'],T['tiles'],self.cursor,
                             mode='h0' if m=='offline' else 'h1')
        if m in ('guide','guide_confirm','guide_wait'):
            system,title=self.game_info
            if m=='guide_wait':
                return self.show('idle',T[self.notice or 'connect'],T['guide_retry'])
            if m=='guide_confirm':
                hint=T['guide_send'].format(topic=T['guide'][self.parents[-1][1]])
            else:
                hint=T['guide_keys']
            return self.show('idle',system+'\n'+title,hint,self.section()[1],self.cursor,scroll_row=1)
        if m=='desk':
            return self.draw_desk()
        if m=='location':
            return self.show('idle','SD1\nRoms/MUSE/Downloads/Files/',T['back'])
        if m=='queued':
            return self.show('idle',T['pending'],T['back'])
        if m=='game':
            game=self.rounds[self.game]
            pages=dialog.pages(game['scene'],LATIN)
            self.page=min(self.page,len(pages)-1)
            arrows=int(self.page>0)|2*int(self.page+1<len(pages))
            hint=T['accept']
            if len(pages)>1: hint=f'{self.page+1}/{len(pages)}  '+hint
            return self.show('idle',pages[self.page],hint,game['choices'],self.cursor,arrows=arrows)
        section=self.section()
        if section:
            hint={'topics':'choose_hint','options':'setting_hint'}.get(m,'accept')
            if m=='desk_settings': hint='desk_only'
            if m in ('desk_minutes','desk_hourly') and self.cursor:
                hint='desk_send'
            return self.list_view(section[0],T[hint],section[1],str)
        items, tips, text = [], T['mic_keys'], ''

        if self.menu == 'wall_preview':
            return self.draw_wall_preview()
        if self.menu == 'saved':
            if not self.saved:
                return self.show('idle', self.saved_notice, T['media_hint'])
            image = downloads.category(self.saved[self.cursor])=='Images'
            return self.list_view(self.saved_title, T['picture_hint' if image else 'media_hint'],
                                  self.saved, str, filenames=True)
        elif self.menu == 'media':
            if not self.media:
                return self.show('idle', self.media_notice, T['media_hint'])
            return self.list_view(T['options'][5], T['media_hint'], self.media,
                                  lambda entry: entry[0].rsplit('/', 1)[1], filenames=True)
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
                                  lambda name: self.layers.label(kind, name, T), filenames=True)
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
        await self.presented(ticket)
        self.reading = ('idle', T['playing'], ())
        status('idle presented')

    async def presented(self, ticket):
        await self.player.stdin.drain()
        while True:
            reply = await self.player.stdout.readline()
            if not reply:
                raise ConnectionError
            seq, presented, *stats = map(int, reply.split())
            if seq != ticket:  # A previous turn may have been cancelled.
                continue
            if len(stats) == 4:
                samples, peak, recoveries, frames = stats
                status(f'video frames={frames} audio samples={samples} peak={peak} recoveries={recoveries}')
            if not presented:
                raise RuntimeError('video')
            return presented

    async def speak(self, session, mid):
        try:
            await stream_voice(session, mid, internal=self.internal, present=self.show_speaker)
        except Exception as exc:
            failure('play', exc)
            self.show_reply('idle', T['no_audio'])
            await asyncio.sleep(1.5)

    async def chat(self, session, message='', wav=None):
        self.show('working', T['loading'], T['cancel'])
        try:
            msg = await asyncio.wait_for(self.conversation.ask(session, message=message, wav=wav, on_sent=self.track_request), 65)
        except Exception as exc:
            failure('request', exc)
            self.show('idle', T['request_error'], T['cancel'])
            await asyncio.sleep(2)
            return
        self.started = True
        self.line = dialog.clean(msg.text) or T['voice_only']
        if self.menu!='reply':
            if self.menu in ('topics','mic_help'): self.pop()
            if self.menu=='home': self.push('talk')
            if self.menu=='talk': self.cursor=0
            self.push('reply')
        else: self.change('reply')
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
        self.push('themes')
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
        self.pop()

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
                self.pop()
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

    def track_request(self, sid=None):
        # Keep watching the main chat even if the user cancels the wait for speech.
        if not self.cache:
            return
        try:
            sid = sid or self.conversation.sid
            self.recent_requests.add(sid)
            if bridge.current_chat(self.cache.root) != sid:
                bridge.remember_chat(self.cache.root,sid)
        except (ValueError,OSError) as exc:
            failure('remember chat', exc)
        self.files_now.set()

    async def export_loop(self, session):
        root = self.cache.root
        watched = {}
        last_tip = None
        while True:
            self.files_now.clear()
            saved = False
            error = None
            try:
                active = bridge.current_chat(root)
                if active:
                    watched[active] = time.monotonic()+1800
            except (ValueError,OSError) as exc:
                failure('chat id',exc)
            for sid in self.recent_requests:
                watched[sid] = time.monotonic()+1800
            self.recent_requests.clear()
            for sid, expiry in list(watched.items()):
                if time.monotonic() > expiry:
                    del watched[sid]
                    continue
                try:
                    events = await bridge.chat_events(session,sid)
                    files = list(bridge.attachments(events,sid))
                except Exception as exc:
                    failure('attachment history',exc)
                    continue
                for key, item in files:
                    try:
                        if await bridge.save_attachment(session,root,key,item):
                            status('file saved')
                            saved = True
                    except Exception as exc:
                        failure('file save',exc)
                        error = 'file_space' if isinstance(exc,OSError) and exc.errno in (
                            errno.ENOSPC,errno.EFBIG) else 'file_failed'
            if saved or (error and error != last_tip):
                self.pending_tip = T[error or 'file_saved']
                if self.ready and self.menu in ('home','reply','topics','options','media'):
                    self.display()
            last_tip = error
            try:
                await asyncio.wait_for(self.files_now.wait(), 15 if watched else 90)
            except TimeoutError:
                pass

    async def load_media(self, session):
        self.files_now.set()
        self.change('media')
        self.media = []
        self.media_notice = T['media_empty']
        self.show('working', T['loading'], T['cancel'])
        try:
            self.media = await asyncio.wait_for(bridge.chat_media(session, self.cache.root), 20)
            status(f'attachments {len(self.media)}')
        except Exception as exc:
            failure('attachments', exc)
            self.media_notice = T['media_error']

    async def present_file(self, file):
        self.ticket += 1
        self.show('media', '', '', confirm=self.ticket, attachment=file)
        mode = await asyncio.wait_for(self.presented(self.ticket), 6)
        if mode == 2:
            status('attachment with audio')
            await self.presented(self.ticket)
            return
        status('attachment presented')
        # B cancels the active operation and redraws the list.
        await asyncio.Event().wait()

    async def view_media(self, session):
        self.show('working', T['loading'], T['cancel'])
        try:
            with tempfile.TemporaryDirectory(prefix='muse-view-', dir='/tmp') as tmp:
                item = self.media[self.cursor]
                file = await asyncio.wait_for(bridge.fetch_media(session, item, Path(tmp)), 60)
                await self.present_file(file)
        except Exception as exc:
            failure('attachment', exc)
            self.show('idle', T['media_error'], T['cancel'])
            await asyncio.sleep(2)

    def scan_saved(self):
        selected = self.saved[self.cursor] if self.saved else None
        try:
            self.saved = device.saved_media(bridge.USER_VOLUME)
            if self.saved_kind:
                self.saved = [f for f in self.saved if downloads.category(f)==self.saved_kind]
            self.saved_notice = T['saved_empty']
        except OSError as exc:
            failure('SD1', exc)
            self.saved = []
            self.saved_notice = T['saved_error']
        self.cursor = self.saved.index(selected) if selected in self.saved else 0
        status(f'saved items {len(self.saved)}')

    async def view_saved(self):
        name = self.saved[self.cursor]
        audio = downloads.category(name) == 'Audio'
        try:
            with device.local_media(bridge.USER_VOLUME, name) as file:
                if audio:
                    self.show('idle', T['audio_playing']+'\n'+dialog.clean(name), T['audio_stop'], scroll_row=1)
                    status('saved audio start')
                    try:
                        await device.run('play', file, internal=self.internal)
                    except asyncio.CancelledError:
                        status('saved audio stopped')
                        raise
                    status('saved audio finished')
                else:
                    await self.present_file(file)
        except (OSError, ValueError, RuntimeError, ConnectionError) as exc:
            failure('saved media', exc)
            self.show('idle', T['no_audio' if audio else 'media_error'], T['cancel'])
            await asyncio.sleep(2)
            self.scan_saved()

    async def preview_background(self, session):
        # Keep the gallery selection and the old settings until A confirms.
        name = self.saved[self.cursor]
        previous = self.cursor
        message = 'layer_invalid'
        try:
            with device.local_media(bridge.USER_VOLUME, name) as source:
                before = source.stat()
                if before.st_size > 16 << 20:
                    raise ValueError('large image')
                message = 'wall_connect'
                if not self.cache or not self.cache.current:
                    raise ConnectionError
                if not (self.cache.current/'idle.mp4.mask').is_file():
                    if not session or not self.cache.pairs:
                        raise ConnectionError
                    await asyncio.wait_for(self.ensure_masks(session), 60)
                message = 'layer_invalid'
                self.wall_preview = name
                self.change('wall_preview')
                self.ticket += 1
                self.draw_wall_preview(self.ticket)
                await asyncio.wait_for(self.presented(self.ticket), 6)
                while True:
                    self.ready = True
                    key = await self.actions.get()
                    self.ready = False
                    if key in (B, START):
                        return
                    if key == A:
                        break
                current = downloads.folder(bridge.USER_VOLUME, 'Images') / name
                now = current.lstat()
                if (not os.path.samestat(before, now) or before.st_size != now.st_size
                        or before.st_mtime_ns != now.st_mtime_ns):
                    raise ValueError('image changed')
                message = 'layer_error'
                self.layers.save_picture(source, name)
                message = 'wall_saved'
                status('gallery background saved')
        except (OSError, ValueError, RuntimeError, ConnectionError, TimeoutError) as exc:
            failure('gallery background', exc)
            if isinstance(exc, OSError) and exc.errno in (errno.ENOSPC,errno.EFBIG):
                message = 'file_space'
        finally:
            self.ready = False
            self.wall_preview = None
            self.change('saved')
            self.cursor = previous
        self.show('idle', T[message], T['back'])
        await asyncio.sleep(1.1)

    def draw_wall_preview(self, ticket=0):
        self.show('idle', T['wall_confirm']+'\n'+dialog.clean(self.wall_preview),
                  T['wall_keys'], scroll_row=1, confirm=ticket)

    async def browse_saved(self,kind=None, *, session=None):
        self.saved_kind=kind
        self.saved_title=T['library'][('Images','Videos','Audio').index(kind)+1] if kind else T['saved_title']
        previous = self.menu, self.cursor, self.page
        parent = self.busy
        self.resume.clear()
        self.change('saved')
        self.saved = []
        try:
            self.scan_saved()
            while not self.stop.is_set():
                self.display()
                self.ready = True
                key = await self.actions.get()
                self.ready = False
                if key in (B, START):
                    return
                if key == X or (not self.saved and key == A):
                    self.scan_saved()
                elif self.saved and key in LIST_STEPS:
                    self.cursor = (self.cursor + LIST_STEPS[key]) % len(self.saved)
                elif self.saved and key in (A, Y):
                    if key == Y and downloads.category(self.saved[self.cursor]) != 'Images':
                        continue
                    operation = self.preview_background(session) if key == Y else self.view_saved()
                    self.busy = asyncio.create_task(operation)
                    try:
                        await self.busy
                    except asyncio.CancelledError:
                        if asyncio.current_task().cancelling():
                            raise
                    finally:
                        self.busy = parent
        finally:
            self.ready = False
            self.menu, self.cursor, self.page = previous
            if not self.reconnect_menu: self.resume.set()

    async def play_turn(self, session, choice=None, *, restart=False):
        game=self.game
        old=self.rounds.get(game)
        channel=old['channel'] if old and not restart else bridge.Conversation()
        self.show('working',T['loading'],T['cancel'])
        try:
            prompt=activities.turn_prompt(T,game,self.genre,self.difficulty,choice)
            msg=await asyncio.wait_for(channel.ask(session,message=prompt,voice=False),65)
            scene, choices, correct=activities.parse_turn(msg.text,game==1)
        except Exception as exc:
            failure('activity',exc)
            self.show('idle',T['request_error'],T['cancel'])
            await asyncio.sleep(2)
            return
        self.rounds[game]=dict(channel=channel,scene=scene,choices=choices,correct=correct)
        status('activity ready '+str(game))
        if self.menu=='game':
            self.change('game')
        elif self.menu=='continue_game':
            self.change('game')
        else:
            self.push('game')

    async def game_key(self, session, key):
        game=self.rounds[self.game]
        if key in (UP,DOWN):
            self.cursor=(self.cursor+LIST_STEPS[key])%len(game['choices'])
        elif key in (LEFT,RIGHT):
            last=len(dialog.pages(game['scene'],LATIN))-1
            self.page=max(0,min(last,self.page+(1 if key==RIGHT else -1)))
        elif key==A:
            if self.game!=1:
                await self.play_turn(session,game['choices'][self.cursor])
            elif game['correct'] is None:
                await self.play_turn(session)
            else:
                right=game['correct']
                result=T['correct'] if self.cursor==right else T['answer']
                game.update(scene=result+'　'+game['choices'][right],choices=[T['new_quiz']],correct=None)
                self.page=self.cursor=0

    async def generate(self,session):
        # Leave the chat and its four answers intact. An acknowledgement
        # starts attachment polling even if generation takes several minutes.
        channel=bridge.Conversation()
        prompt=activities.request(T,self.group,self.item,self.mood)
        self.show('working',T['loading'],T['cancel'])
        try:
            result=await asyncio.wait_for(session.send_chat(
                prompt,session_id=channel.sid,output_modality='text'),30)
            if not result['ok']:
                raise ConnectionError
        except Exception as exc:
            failure('create',exc)
            self.show('idle',T['request_error'],T['cancel'])
            await asyncio.sleep(2)
            return
        self.track_request(channel.sid)
        self.change('queued')

    async def choose(self,session):
        m,i=self.menu,self.cursor
        offline=self.reconnect_menu is not None
        if m=='guide':
            self.push('guide_confirm')
        elif m=='guide_confirm':
            self.pop()
            if i==1 and not offline and session is not None:
                await self.chat(session,activities.consult(T,self.game_info,self.cursor))
        elif m in ('home','offline'):
            self.push('need_net' if offline and i!=3 else ('talk','play','make','library')[i])
        elif m=='need_net':
            if i==0:
                self.retry.set()
                self.pop()
            elif i==3: self.pop()
            else: self.push('library' if i==1 else 'desk')
        elif m=='talk':
            if self.line and i==0:
                self.push('reply')
            else:
                i-=int(bool(self.line))
                if i==0: self.push('topics')
                elif i==1: await self.chat(session,T['next_question' if self.line else 'first_question'])
                else: self.push('mic_help')
        elif m=='topics':
            text=T['topics'][i]
            if not self.started: text=T['first_message'].format(message=text)
            status('user topic')
            await self.chat(session,text)
        elif m=='reply':
            status('choice submitted')
            await self.chat(session,self.choices[i])
        elif m=='play':
            self.game=i
            if i in self.rounds: self.push('continue_game')
            elif i==1: self.push('genres')
            else: await self.play_turn(session)
        elif m=='continue_game':
            if i==0: self.change('game')
            elif self.game==1: self.change('genres')
            else: await self.play_turn(session,restart=True)
        elif m=='genres':
            self.genre=i
            self.push('difficulties')
        elif m=='difficulties':
            self.difficulty=i
            await self.play_turn(session,restart=True)
        elif m=='make':
            self.group=i
            self.push('products')
        elif m=='products':
            self.item=i
            self.push('moods')
        elif m=='moods':
            self.mood=i
            self.push('request')
        elif m=='request':
            if i==0: self.pop()
            else: await self.generate(session)
        elif m=='desk' or m.startswith('desk_'):
            await self.desk_choose(session)
        elif m in ('queued','location'):
            self.pop()
        elif m=='library':
            if i<4:
                await self.browse_saved((None,'Images','Videos','Audio')[i], session=session)
            elif i==4:
                if offline: self.push('need_net')
                else:
                    self.push('media')
                    await self.load_media(session)
            else: self.push('location')
        elif m=='options':
            self.push(('sound','look','desk','account','confirm')[i])
        elif m=='sound':
            if i==0: self.internal=not self.internal
            else: self.push('check_help')
        elif m=='look':
            if i==0: self.push('themes',themes.KEYS.index(self.layers.theme))
            elif i==1: self.push('layers')
            elif offline: self.push('need_net')
            else: self.sync_now.set()
        elif m=='account':
            if i==1: self.push('unpair')
            elif offline:
                self.retry.set()
                self.parents.clear()
                self.change('offline')
            else: self.sync_now.set()

    async def handle(self, session, key):
        idx=self.cursor
        m=self.menu
        if m=='guide_wait':
            if key==B: self.stop.set()
            elif key==A: self.retry.set()
        elif m=='guide' and key==B:
            self.stop.set()
        elif m=='media':
            if key in (B,START): self.pop()
            elif key==X or (key==A and not self.media): await self.load_media(session)
            elif self.media and key in LIST_STEPS:
                self.cursor=(idx+LIST_STEPS[key])%len(self.media)
            elif self.media and key==A: await self.view_media(session)
        elif m=='themes':
            await self.theme_action(key)
        elif m in ('layers','image_list'):
            await self.image_action(session,key)
        elif m in ('unpair','confirm'):
            if key in (UP,DOWN): self.cursor^=1
            elif key==A and idx==1:
                self.unpair_requested=m=='unpair'
                self.stop.set()
            elif key in (A,B,START): self.pop()
        elif key==B:
            if m not in ('home','offline'): self.pop()
        elif key==START:
            if m=='options': self.pop()
            else: self.push('options')
        elif m in ('home','offline') and key in LIST_STEPS:
            if self.split: self.cursor^=1 if key in (LEFT,RIGHT) else 2
            else: self.cursor=(idx+(1 if key in (RIGHT,DOWN) else -1))%4
        elif m in ('home','offline') and key==X:
            self.push('desk')
        elif m=='game':
            await self.game_key(session,key)
        elif key in LIST_STEPS and self.section():
            count=len(self.section()[1])
            if count>4 or key in (UP,DOWN): self.cursor=(idx+LIST_STEPS[key])%count
        elif key==SELECT and m in ('home','talk','offline','reply'):
            self.push('need_net' if self.reconnect_menu else 'topics')
        elif key==L1:
            self.internal=not self.internal
            self.show('idle',T['internal' if self.internal else 'auto'],T['setting_hint'])
            await asyncio.sleep(.8)
        elif key==R1 or (key==Y and m in ('home','talk','reply','mic_help') and not self.reconnect_menu):
            wav=await self.microphone(key)
            if wav and key==Y and not self.stop.is_set(): await self.chat(session,wav=wav)
        elif m=='reply' and key in (LEFT,RIGHT):
            self.turn_page(key)
        elif m=='reply' and key in (UP,DOWN):
            self.cursor=(idx+LIST_STEPS[key])%4
        elif key==X and m=='reply':
            await self.refresh(session,self.choices)
        elif key==A: await self.choose(session)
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

    def desk_values(self, key):
        if key=='minutes':
            return [T['layer_off']]+[T['desk_minutes'].format(n=n) for n in desk.INTERVALS[1:]]
        if key=='hourly':
            return [T['layer_off'], T['desk_voice']]
        return [T['desk_allday'] if end==24 else f'{start:02d}:00 - {end:02d}:00'
                for start,end in desk.WINDOWS]

    def desk_label(self, key):
        value = getattr(self.desk_cfg,key)
        return self.desk_values(key)[list(self.desk_cfg.options()[key]).index(value)]

    def desk_section(self):
        labels = [T['desk_talk'],T['desk_hour'],T['desk_hours']]
        if self.menu=='desk_settings':
            rows = [label+'  '+self.desk_label(key)
                    for key,label in zip(self.desk_cfg.options(),labels)]
            return T['desk_title'],rows+[T['desk_try']]
        name = self.menu.removeprefix('desk_')
        label = labels[list(self.desk_cfg.options()).index(name)]
        return label,self.desk_values(name)

    def draw_desk(self, line=None, *, confirm=0):
        cfg = self.desk_cfg
        if line is not None:
            hint = T['desk_stop']
        else:
            hint = T['desk_keys']
            if self.reconnect_menu:
                hint = T['disconnected']+'  '+hint
            if not (cfg.minutes or cfg.hourly):
                line = T['desk']
            elif not cfg.allowed(time.localtime().tm_hour):
                line = T['desk_quiet']
            else:
                parts=[]
                if cfg.minutes: parts.append(self.desk_label('minutes'))
                if cfg.hourly: parts.append(T['desk_hour'])
                line='  /  '.join(parts)
        return self.show('idle',time.strftime('%Y / %m / %d')+'\n'+line,hint,
                         mode='d0',confirm=confirm)

    async def desk_choose(self,session):
        m,i = self.menu,self.cursor
        if m=='desk':
            self.push('desk_settings')
        elif m=='desk_settings':
            if i==3:
                await self.desk_event(session,'hourly',sample=True)
            else:
                name = list(self.desk_cfg.options())[i]
                options = list(self.desk_cfg.options()[name])
                self.push('desk_'+name,options.index(getattr(self.desk_cfg,name)))
        else:
            field = m.removeprefix('desk_')
            value = list(self.desk_cfg.options()[field])[i]
            try:
                self.desk_cfg.save(field,value)
            except OSError:
                self.show('idle',T['layer_error'],T['back'])
                await asyncio.sleep(1.2)
                return
            self.pop()

    async def desk_event(self,session,event,*,sample=False):
        # Auto remarks have their own conversation and never touch the four
        # suggestions, game turns, attachment history or microphone.
        cfg = self.desk_cfg
        local = time.localtime()
        if session is None:
            if sample:
                self.show('idle',T['required'],T['back'])
                await asyncio.sleep(1.5)
            return
        enabled = cfg.minutes if event=='talk' else cfg.hourly
        if not sample and (not enabled or self.menu!='desk' or not cfg.allowed(local.tm_hour)):
            return
        start = desk.stamp()
        def expired():
            current = desk.stamp()
            clock = time.localtime()
            return (desk.jumped(start,current) or self.stop.is_set()
                    or (not sample and (self.menu!='desk' or not cfg.allowed(clock.tm_hour)))
                    or (event=='hourly' and clock[:5]!=local[:5]))
        source = 'sample' if sample else 'auto'
        status('desk '+source+' '+event+' voice')
        try:
            self.draw_desk(T['loading'])
            prompt = desk.request(event,local,T['lang_name'])
            chat = self.desk_chat if event=='talk' else bridge.Conversation()
            deadline = asyncio.get_running_loop().time()+45
            async with asyncio.timeout_at(deadline):
                msg = await chat.ask(session,message=prompt)
            if expired(): return

            async def present():
                if expired(): return False
                text = dialog.clean(msg.text or '') or T['playing']
                self.ticket += 1
                if event=='talk':
                    self.show('idle',dialog.pages(text,LATIN)[0],T['desk_stop'],confirm=self.ticket)
                else:
                    line = text if len(text)<=dialog.width(text,LATIN) else T['desk_hour']
                    self.draw_desk(line,confirm=self.ticket)
                await self.presented(self.ticket)
                return not expired()

            await stream_voice(session, msg.message_id, internal=self.internal, present=present,
                               source='desk '+event, play_limit=30,
                               first_limit=deadline-asyncio.get_running_loop().time())
        except asyncio.CancelledError:
            status('desk stopped')
            raise
        except Exception as exc:
            failure('desk audio',exc)
            if not expired():
                self.draw_desk(T['no_audio'])
                await asyncio.sleep(1.6)

    async def next_action(self,session):
        # Only the clock's input loop can initiate an automatic sound.
        if self.menu!='desk':
            return await self.actions.get()
        self.desk_timer.reset()
        tick = time.localtime()[:5]
        while True:
            now = desk.stamp()
            event = self.desk_timer.poll(self.desk_cfg,now,session is not None)
            if not self.actions.empty():
                return self.actions.get_nowait()
            if event:
                self.ready = False
                self.busy = asyncio.create_task(self.desk_event(session,event))
                try:
                    while not self.busy.done():
                        await asyncio.wait([self.busy],timeout=.25)
                        if desk.jumped(now,desk.stamp()):
                            self.busy.cancel()
                    await self.busy
                except asyncio.CancelledError:
                    if asyncio.current_task().cancelling():
                        raise
                finally:
                    self.busy.cancel()
                    await asyncio.gather(self.busy,return_exceptions=True)
                    self.busy = None
                self.ready = True
            minute = time.localtime()[:5]
            if event or minute!=tick:
                tick = minute
                self.display()
            try:
                async with asyncio.timeout(.5):
                    return await self.actions.get()
            except TimeoutError:
                pass

    async def controls(self, session):
        while True:
            self.ready = True
            self.display()
            try:
                key = await self.next_action(session)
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
                 asyncio.create_task(self.refresh_loop(session)),
                 asyncio.create_task(self.export_loop(session))]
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
            # Local playback belongs to the user, not the network session.
            if self.menu in ('saved','wall_preview') and not ui.done():
                await self.resume.wait()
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
            if self.menu in ('need_net','guide_wait'): self.display()

    async def close_offline(self):
        if self.reconnect_menu:
            self.reconnect_menu.cancel()
            await asyncio.gather(self.reconnect_menu, return_exceptions=True)
            self.reconnect_menu = None
            self.notice = None

    async def offline(self):
        # Keep exit and manual retry responsive during network requests.
        saved = self.menu,self.cursor,self.page,self.parents
        self.parents=[]
        self.change('guide_wait' if self.game_info else 'offline')
        if saved[0]=='home': self.cursor=saved[1]
        if saved[0]=='desk':
            self.push('desk')
        try:
            while not self.stop.is_set():
                self.display()
                self.ready=True
                key=await self.next_action(None)
                self.ready=False
                self.resume.clear()
                await self.handle(None,key)
                if self.menu in ('offline','need_net','desk','guide_wait'):
                    self.resume.set()
        finally:
            self.clear_input()
            self.resume.set()
            pos,clock=self.cursor,self.menu=='desk'
            self.menu,self.cursor,self.page,self.parents=saved
            if self.menu=='desk' and not clock: self.pop()
            elif self.menu!='desk' and clock: self.push('desk')
            elif self.menu=='home' and 0<=pos<4: self.cursor=pos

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
                    if key == X and screen == 'setup_wait':
                        return 'saved'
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
            if not keys.cancelled() and not keys.exception() and keys.result() == 'saved':
                await self.browse_saved()
                continue
            present('setup_retry')
            while True:
                key = await self.actions.get()
                if key == B:
                    self.stop.set()
                    return
                if key == X:
                    await self.browse_saved()
                    break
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
            self.desk_cfg = desk.Settings(base/'desk.json')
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
                        self.disconnected('connect')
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
        env = dict(os.environ, PLUMOS_MUSE_INTERNAL=str(device.HOME/'internal.conf'))
        async with device.process('video', stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, env=env) as player:
            app = App(player)
            layout=await asyncio.wait_for(player.stdout.readline(), 5)
            if layout not in (b'layout 0\n',b'layout 1\n'): raise RuntimeError('display layout')
            app.split=layout==b'layout 1\n'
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
