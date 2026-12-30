"""Offline checks using synthetic bytes only. Run with the SDK in PYTHONPATH."""
import asyncio
import unittest
import tempfile
import io
import wave
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
from contextlib import asynccontextmanager
import device
import dialog
import bridge
import ui
import layers
import themes


class Session:
    name = None
    dark = None
    version = 1
    downloads = 0
    url = '/api/gadget/identity/avatar?id=1'

    async def request(self, *args, **kw):
        clips = {'idle': {'light':self.url, 'dark':self.dark}, 'working':{'dark':self.url}}
        data = {'name': self.name, 'avatar':{'video_variants': clips}, 'updated_ms': self.version}
        return {'ok':True, 'response':{'result':data}}

    def _http_headers(self):
        return []

    @asynccontextmanager
    async def gadget_stream(self, *args, **kw):
        self.downloads += 1
        self.status = 200
        yield self

    async def __aiter__(self):
        yield b'\x00\x00\x00\x18ftyp'+bytes([self.version])


class Tests(unittest.IsolatedAsyncioTestCase):
    @patch('bridge.owner', return_value='local')
    async def test_atomic_cache(self, _):
        async def check(file):
            if file.name == 'working.mp4' and file.read_bytes()[-1] == 2:
                raise ValueError
        with tempfile.TemporaryDirectory() as d:
            session = Session()
            cache = bridge.Cache(Path(d))
            self.assertEqual(await cache.sync(session, check), 'synced')
            self.assertEqual(await bridge.Cache(Path(d)).sync(session, check), 'cached')
            self.assertEqual(session.downloads, 2)
            old = cache.clip('idle')
            self.assertEqual(old, cache.clip('waking'))
            session.version = 2
            with self.assertRaises(ValueError):
                await cache.sync(session, check)
            self.assertEqual(bridge.Cache(Path(d)).clip('idle'), old)
            session.version = 3
            await cache.sync(session, check)
            self.assertFalse(old.exists())
            self.assertEqual(cache.clip('idle').read_bytes()[-1], 3)
            session.url = 'https://example.invalid/'
            with self.assertRaises(ValueError):
                await cache.sync(session, check)
            with patch('bridge.owner', return_value='new'):
                self.assertEqual(bridge.Cache(Path(d)).clip('idle'), '-')

    @patch('bridge.owner', return_value='local')
    async def test_name_refresh_without_new_videos(self, _):
        with tempfile.TemporaryDirectory() as folder:
            app = ui.App(Mock())
            app.show = Mock()
            app.cache = bridge.Cache(Path(folder))
            session = Session()
            session.name = 'みかん'
            check = AsyncMock()
            self.assertEqual(await app.cache.sync(session, check), 'synced')
            app.display()
            self.assertEqual(app.show.call_args.args[3][1], 'みかんから質問してもらう')
            session.name = '  ゆず\nちゃん  '
            self.assertEqual(await app.cache.sync(session, check), 'cached')
            self.assertEqual(session.downloads, 2)
            app.line = 'hello'
            app.display()
            self.assertEqual(app.show.call_args.args[3][1], 'ゆず ちゃんに次の質問を頼む')
            session.name = None
            session.muse_name = 'テスト'
            await app.cache.sync(session, check)
            self.assertEqual(app.question_label('{name}'), 'テスト')
            session.muse_name = None
            await app.cache.sync(session, check)
            self.assertEqual(app.question_label('{name}'), ui.T['muse_fallback'])
            app.cache.muse_name = 'あ'*45
            for template in [ui.T['home'][1], ui.T['new_question']]:
                label = app.question_label(template)
                self.assertEqual(len(label), 27)
                self.assertTrue(label.endswith(template.format(name='…')))
            self.assertIn('…', app.font)
            self.assertIn('{name}', ui.T['home'][1])

    @patch('bridge.owner', return_value='local')
    async def test_background_cache(self, _):
        session = Session()
        check, progress = AsyncMock(), Mock()
        async def generate(light, dark, target):
            self.assertTrue(dark.is_file() and light.is_file())
            target.write_bytes(b'example mask')
        with tempfile.TemporaryDirectory() as folder:
            cache = bridge.Cache(Path(folder))
            await cache.sync(session, check)
            self.assertEqual(await cache.prepare_masks(session, generate, progress), (0, 0))
            session.dark = '/api/gadget/identity/avatar?id=2'
            await cache.sync(session, check)
            self.assertEqual(await cache.prepare_masks(session, generate, progress), (1, 1))
            mask = cache.current/'idle.mp4.mask'
            self.assertTrue(mask.is_file())
            cache = bridge.Cache(Path(folder))
            await cache.sync(session, check)
            self.assertEqual(await cache.prepare_masks(session, generate, progress), (1, 0))
            self.assertEqual(session.downloads, 3)
            mask.write_bytes(b'')
            self.assertEqual(await cache.prepare_masks(session, generate, progress), (1, 1))
            session.dark = '/api/gadget/identity/avatar?id=3'
            await cache.sync(session, check)
            bad = AsyncMock(side_effect=ValueError)
            self.assertEqual(await cache.prepare_masks(session, bad, progress), (0, 0))
            self.assertFalse(mask.exists())
            self.assertTrue(cache.clip('idle').is_file())
            self.assertFalse(list(cache.current.glob('*.part')))
            session.dark = 'https://example.invalid/'
            await cache.sync(session, check)
            self.assertEqual(await cache.prepare_masks(session, generate, progress), (0, 0))

    @patch('bridge.owner', return_value='local')
    @patch.object(device, 'check', new_callable=AsyncMock)
    async def test_silent_sync(self, check, _):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            session = Session()
            session.name = 'きなこ'
            app = ui.App(Mock())
            app.layers = layers.Layers(root, root/'prefs')
            app.cache = bridge.Cache(root)
            await app.cache.sync(session, check)
            old = app.cache.current
            app.change('reply')
            app.line = 'あ'*109
            app.choices = list('abcd')
            app.cursor, app.page = 2, 1
            app.connected = app.ready = True
            send = app.player.stdin.write
            await app.sync_avatar(session)
            self.assertEqual(session.downloads, 2)
            session.url += '&v=2'
            await app.sync_avatar(session)
            self.assertEqual(app.cache.current,old)
            await app.sync_avatar(session)
            self.assertEqual(session.downloads, 4)
            send.assert_not_called()
            session.name = 'あずき'
            app.ready = False  # the reply is still being spoken
            await app.sync_avatar(session)
            send.assert_not_called()
            self.assertEqual(app.pending_tip,ui.T['name_changed'])
            app.ready = True
            app.display()
            self.assertIsNotNone(app.tip_timer)
            app.tip_timer.cancel()
            app.clear_tip()
            self.assertEqual(send.call_count,2)
            self.assertTrue(send.call_args.args[0].endswith(b' p3\n'))
            self.assertEqual((app.menu,app.cursor,app.page),('reply',2,1))
            session.version = 2
            session.dark = '/api/gadget/identity/avatar?id=3'
            (root/'background.png').touch()
            async def generate(light,dark,mask):
                self.assertEqual(app.cache.current,old)
                mask.write_bytes(b'new mask')
            with patch.object(device,'make_mask',side_effect=ValueError):
                await app.sync_avatar(session)
            self.assertEqual(send.call_count,2)
            self.assertEqual(bridge.Cache(root).current,old)
            with patch.object(device,'make_mask',side_effect=generate):
                await app.sync_avatar(session)
                self.assertEqual(send.call_count,3)
                self.assertIn(app.render(ui.T['avatar_changed']).encode(),send.call_args.args[0])
                app.tip_timer.cancel()
                self.assertTrue(old.exists())
                self.assertEqual((app.cache.current/'idle.mp4.mask').read_bytes(),b'new mask')
                await app.sync_avatar(session)
                self.assertEqual(send.call_count,3)
            self.assertEqual((app.menu,app.cursor,app.page),('reply',2,1))

    @patch('bridge.owner', return_value='local')
    @patch.object(device, 'check', new_callable=AsyncMock)
    async def test_outfit_pending_then_complete(self, check, _):
        # Replay the incomplete responses seen while changing clothes on RGB30.
        session = Session()
        session.dark = '/api/gadget/identity/avatar?id=3'
        async def generate(light, dark, target):
            target.write_bytes(b'mask')
        async def prepare(cache):
            await cache.prepare_masks(session,generate,Mock())
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'background.png').touch()
            app = ui.App(Mock())
            app.layers = layers.Layers(root, root/'prefs')
            app.cache = bridge.Cache(root)
            await app.cache.sync(session,check,prepare=prepare)
            old = app.cache.current
            app.ready = app.connected = True
            app.sync_now.set()
            session.version = 2
            final = await session.request()
            session.dark = None
            light_only = await session.request()
            responses = iter([{'ok':True,'response':{'result':{'avatar':{}}}},
                              {'ok':True,'response':{'result':{'avatar':None}}},
                              light_only, final])
            send = app.player.stdin.write
            async def request(*args, **kwargs):
                self.assertEqual(bridge.Cache(root).current, old)
                self.assertEqual(app.cache.current, old)
                self.assertTrue((old/'idle.mp4.mask').exists())
                send.assert_not_called()
                return next(responses)
            session.request = request
            with patch.object(ui,'PENDING_RETRY',.01), patch.object(device,'make_mask',generate):
                worker = asyncio.create_task(app.refresh_loop(session))
                try:
                    async with asyncio.timeout(4):
                        while not send.called:
                            await asyncio.sleep(.01)
                    self.assertEqual(send.call_count,1)
                    self.assertIn(app.render(ui.T['avatar_changed']).encode(),send.call_args.args[0])
                    self.assertNotEqual(app.cache.current, old)
                    self.assertTrue((app.cache.current/'idle.mp4.mask').is_file())
                    self.assertEqual(session.downloads,6)
                finally:
                    worker.cancel()
                    await asyncio.gather(worker,return_exceptions=True)
                    if app.tip_timer:
                        app.tip_timer.cancel()

    @patch('bridge.owner', return_value='local')
    @patch.object(device, 'check', new_callable=AsyncMock)
    async def test_sync_during_input(self, check, _):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            session = Session()
            app = ui.App(Mock())
            app.layers = layers.Layers(root, root/'prefs')
            app.cache = bridge.Cache(root)
            await app.cache.sync(session, check)
            app.change('reply')
            app.line = 'あ'*60
            app.choices = list('abcd')
            request = session.request
            pending = asyncio.Event()
            released = asyncio.Event()
            checked = asyncio.Event()
            async def slow(*args, **kwargs):
                pending.set()
                await released.wait()
                checked.set()
                return await request(*args, **kwargs)
            session.request = slow
            with patch.object(ui,'SYNC_INTERVAL',0.05):
                task = asyncio.create_task(app.interact(session))
                try:
                    async with asyncio.timeout(5):
                        await pending.wait()
                        for key in (ui.RIGHT,ui.DOWN):
                            app.key(key,True)
                            while not app.ready:
                                await asyncio.sleep(0.01)
                        self.assertEqual((app.cursor, app.page),(1,1))
                        calls = app.player.stdin.write.call_count
                        self.assertEqual(calls,3)
                        pending.clear()
                        released.set()
                        await checked.wait()
                        await pending.wait()  # periodic refresh, no key press
                        self.assertEqual(app.player.stdin.write.call_count,calls)
                        self.assertTrue(app.ready)
                finally:
                    task.cancel()
                    await asyncio.gather(task,return_exceptions=True)
                self.assertFalse(app.ready)
                self.assertFalse(app.cache_lock.locked())

    @patch.object(device, 'valid_layer', new_callable=AsyncMock, return_value=True)
    async def test_layer_selection(self, valid_layer):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            settings = root/'selection.json'
            app = ui.App(Mock())
            app.layers = layers.Layers(root, settings)
            for name in ('標準 2.png','invalid.jpg','A.png','.DS_Store'):
                (root/'foreground'/name).touch()
            for name in ('A.JPG','B.png','C.jpeg','D.jpg','E.PNG'):
                (root/'background'/name).touch()
            self.assertEqual(app.layers.tokens(), '. .')
            self.assertEqual(app.layers.choices('foreground'),[None,'','A.png','標準 2.png'])
            session = Mock()
            app.ensure_masks = AsyncMock()
            async def press(*keys):
                for key in keys:
                    await app.handle(session, key)
                    app.display()
            await press(ui.START,ui.DOWN,ui.DOWN,ui.DOWN,ui.A)
            self.assertEqual(app.menu,'layers')
            await press(ui.A,ui.UP)
            self.assertEqual(app.layers.tokens(app.cursor), '- .')
            await press(ui.B)
            self.assertEqual(app.layers.tokens(), '. .')
            self.assertFalse(settings.exists())
            await press(ui.A,ui.DOWN,ui.DOWN,ui.A)
            self.assertEqual(app.layers.selected['foreground'], '標準 2.png')
            await press(ui.DOWN,ui.A,ui.UP,ui.UP,ui.A)
            self.assertEqual(app.layers.selected['background'], 'E.PNG')
            self.assertEqual(layers.Layers(root, settings).tokens(),app.layers.tokens())
            await press(ui.A,ui.DOWN,ui.A)
            self.assertEqual(app.layers.selected,dict(foreground='標準 2.png',background=None))
            await press(ui.DOWN,ui.A)
            self.assertEqual(layers.Layers(root, settings).tokens(), '- -')
            await press(ui.B,ui.B)
            self.assertEqual(app.menu,'home')
            settings.write_text('{"background":"../a.png","foreground":123}')
            self.assertEqual(layers.Layers(root,settings).tokens(), '. .')
            settings.write_text('bad json')
            self.assertEqual(layers.Layers(root,settings).tokens(), '. .')

    def test_themes(self):
        self.assertEqual(len(set(themes.PALETTES.values())), 16)
        self.assertEqual(set(ui.T['theme_names']), set(themes.KEYS))
        font = ui.load_font()
        for label in [*ui.T['theme_names'].values(), ui.T['theme_hint'],
                      ui.T['theme_saved'], ui.T['theme_title']]:
            self.assertLessEqual(len(label), 27)
            self.assertFalse(set(label) - font.keys(), label)

        def luminance(token):
            self.assertRegex(token, r'^[0-9a-f]{6}$')
            def linear(c):
                return c/12.92 if c <= 0.04045 else ((c+0.055)/1.055)**2.4
            return sum(w*linear(c/255) for w,c in
                       zip((0.2126,0.7152,0.0722),bytes.fromhex(token)))
        for key in themes.KEYS:
            values = list(map(luminance,themes.colors(key).split()))
            self.assertEqual(len(values),8)
            for i,j in [(0,1),(0,2),(3,4),(5,6),(0,7),(3,5)]:
                low,high = sorted((values[i],values[j]))
                self.assertGreaterEqual((high+.05)/(low+.05),3 if (i,j)==(3,5) else 4.5,key)

    async def test_theme_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            settings = root/'selection.json'
            settings.write_text('{"background":"Moon.png","foreground":null}')
            app = ui.App(Mock())
            app.layers = layers.Layers(root,settings)
            self.assertEqual(app.layers.theme,'standard')
            async def press(*keys):
                for key in keys:
                    await app.handle(None,key)
                    app.display()
            await press(ui.START,ui.UP,ui.UP,ui.UP,ui.A)
            self.assertEqual(app.menu,'themes')
            for i,key in enumerate(themes.KEYS):
                self.assertEqual(app.cursor,i)
                command = app.player.stdin.write.call_args.args[0].decode().split()
                self.assertEqual(command[-24:-16],themes.colors(key).split())
                await press(ui.DOWN)
            await press(ui.UP,ui.B)
            self.assertEqual(app.menu,'options')
            self.assertEqual(app.layers.theme,'standard')
            self.assertNotIn('theme',settings.read_text())
            await press(ui.A,ui.LEFT,ui.A)
            saved = layers.Layers(root,settings)
            self.assertEqual(saved.theme,'sakura')
            self.assertEqual(saved.selected,dict(background='Moon.png',foreground=None))
            saved.save({'background':None})
            self.assertEqual(layers.Layers(root,settings).theme,'sakura')
            app.open_themes()
            await app.theme_action(ui.RIGHT,offline=True)
            await app.theme_action(ui.A,offline=True)
            self.assertEqual((app.menu,app.cursor),('offline',3))
            self.assertEqual(layers.Layers(root,settings).theme,'standard')
            settings.write_text('{"theme":"missing"}')
            self.assertEqual(layers.Layers(root,settings).theme,'standard')

    def test_font(self):
        font = ui.load_font()
        self.assertEqual(font[' '], '0'*39)
        for name, line in ui.T.items():
            if name.startswith('wake_') or name == 'offline':
                self.assertLessEqual(len(line), 27)
                self.assertFalse(set(line) - font.keys(), name)
        for char in ui.HELP + ui.BACK:
            self.assertRegex(font[char], r'^[a-fA-F0-9]{39}$')

    @patch.object(bridge.service, '_wake_jitter', return_value=0)
    @patch.object(bridge, 'pairing', return_value={'access_token': 'test-secret'})
    @patch.object(bridge.muse_api, 'wake_vm')
    def test_wake_policy(self, send, *_):
        session = Mock(wake_id='test-instance')
        stop = asyncio.Event()
        with tempfile.TemporaryDirectory() as folder, patch('bridge.time.monotonic') as clock:
            root = Path(folder)
            def request(t, code, reason, retry=None):
                clock.return_value = t
                send.return_value = bridge.muse_api.WakeAnswer(code, retry)
                before = send.call_count
                # Even quitting and reopening must respect every cooldown.
                result = bridge.WakeGate(root).request(session, stop)
                self.assertEqual(result, (reason, code))
                self.assertEqual(send.call_count, before + int(code is not None))

            request(100, 401, 'wake_phone')
            request(110, None, 'wake_phone')
            session.wake_id = 'second'
            request(120, None, 'wake_wait')
            request(130, 202, 'wake_wait')
            session.wake_id = 'test-instance'
            request(699, None, 'wake_phone')
            request(700, 429, 'wake_limit')
            request(759, None, 'wake_limit')
            request(760, 429, 'wake_limit')
            request(879, None, 'wake_limit')
            request(880, 503, 'wake_limit', 180)
            request(1059, None, 'wake_limit')
            request(1060, 200, 'wake_wait')
            request(1090, 502, 'wake_error')
            request(1120, 403, 'wake_phone')
            request(1720, 404, 'wake_phone')
            disk = (root/'wake.json').read_text()
            self.assertNotIn('test-secret', disk)
            self.assertNotIn('test-instance', disk)
            clock.return_value = 3000
            session.owned.return_value = False
            with self.assertRaises(bridge.Unpaired):
                bridge.WakeGate(root).request(session, stop)
            session.owned.return_value = True
            stop.set()
            with self.assertRaises(bridge.Unpaired):
                bridge.WakeGate(root).request(session, stop)

    async def test_wake_only_when_unreachable(self):
        outcome = bridge.link_client.Outcome
        for result in (outcome.UNREACHABLE, outcome.AUTH_REJECTED, outcome.FORBIDDEN,
                       outcome.CLOSED, outcome.UNPAIRED):
            app = ui.App(Mock())
            app.wake = Mock()
            app.wake.request.return_value = ('wake_phone', 401)
            session = Mock()
            session.wait_registered = AsyncMock(side_effect=ConnectionError)
            session.run = AsyncMock(return_value=result)
            with patch.object(bridge, 'connect', return_value=session):
                try:
                    if result == outcome.UNREACHABLE:
                        self.assertEqual(await app.online(), 'wake_phone')
                        app.wake.request.assert_called_once_with(session, app.stop)
                    else:
                        with self.assertRaises((ConnectionError, bridge.Unpaired)):
                            await app.online()
                        app.wake.request.assert_not_called()
                finally:
                    await app.close_offline()

    async def test_setup(self):
        import onboarding
        with tempfile.TemporaryDirectory() as base:
            dest = Path(base)/"state"
            app = ui.App(Mock())
            async def run(target, show, confirm):
                self.assertEqual(target, dest)
                show('setup_wait')
                show('setup_match', '1234 5678')
                app.key(ui.A, 1)
                self.assertTrue(await asyncio.wait_for(confirm(), 1))
                show('setup_token')
                show('setup_phone', 'MuseGadget000000')
                return True
            with patch.object(onboarding, 'run', side_effect=run) as pair:
                await app.setup(dest)
                self.assertFalse(app.ready)
                dest.mkdir()
                (dest/'pairing.json').write_bytes(b'{}')
                await app.setup(dest)
                pair.assert_awaited_once()
                self.assertEqual((dest/'pairing.json').read_bytes(), b'{}')
            for key, lines in ui.T.items():
                if key.startswith('setup_'):
                    for line in [lines[0], *lines[1], lines[2]]:
                        line = line.format(value='MuseGadget000000')
                        self.assertLessEqual(len(line), 27)
                        self.assertFalse({c for c in line if not c.isascii()} - app.font.keys(), line)

    def test_activation(self):
        import onboarding
        from musegadget import config, identity
        with tempfile.TemporaryDirectory() as base:
            folder = Path(base)
            dest, stage = folder/'state', folder/'incoming'
            with patch.dict('os.environ', {config.SDK_TOKEN_ENV: ''}):
                with self.assertRaises(ValueError):
                    onboarding.activate(stage, dest)
                self.assertFalse(dest.exists())
                device_id = identity.load_or_create(stage)
                (stage/config.SDK_TOKEN_FILE).write_text('mgst_'+'A'*43)
                config.save_pairing(dict(access_token='synthetic', refresh_token='fixture',
                    node_id=device_id.node_id, sdk_token_hint=config.sdk_token_hint(config.sdk_token(stage))), stage)
                dest.mkdir()
                (dest/'existing').write_bytes(b'keep')
                with self.assertRaises(FileExistsError):
                    onboarding.activate(stage, dest)
                self.assertEqual((dest/'existing').read_bytes(), b'keep')
                (dest/'existing').unlink()
                onboarding.activate(stage, dest)
                self.assertFalse(stage.exists())
                self.assertEqual(config.pairing_state(dest)[0], config.VALID)
                self.assertEqual(identity.load_or_create(dest).node_id, device_id.node_id)

    async def test_unpair_confirmation(self):
        app = ui.App(Mock())
        for key in (ui.START, ui.UP, ui.UP, ui.A):
            await app.handle(None,key)
        self.assertEqual((app.menu,app.cursor),('unpair',0))
        for key in (ui.A, ui.A, ui.DOWN, ui.B):
            await app.handle(None,key)
        self.assertEqual((app.menu,app.cursor),('options',5))
        self.assertFalse(app.stop.is_set())
        self.assertFalse(app.unpair_requested)
        for key in (ui.A, ui.DOWN, ui.A):
            await app.handle(None,key)
        self.assertTrue(app.stop.is_set() and app.unpair_requested)
        for name, text in ui.T.items():
            if name.startswith('unpair'):
                for line in text if isinstance(text, list) else text.splitlines():
                    self.assertLessEqual(len(line),27)
                    self.assertFalse(set(line)-app.font.keys(),line)

    async def test_unpair_offline(self):
        app = ui.App(Mock())
        app.disconnected('pair')
        for key in (ui.UP, ui.A, ui.DOWN, ui.B, ui.A):
            await asyncio.sleep(0)
            app.key(key, 1)
        await asyncio.sleep(0)
        self.assertEqual((app.menu,app.cursor),('unpair',0))
        self.assertFalse(app.resume.is_set())
        self.assertFalse(app.unpair_requested)
        app.disconnected('offline')
        for key in (ui.DOWN, ui.A):
            app.key(key,1)
            await asyncio.sleep(0)
        self.assertTrue(app.stop.is_set() and app.unpair_requested)
        await app.close_offline()

    def test_unpair_interrupt_and_reregister(self):
        import onboarding
        from musegadget import config, identity
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base/'state'
            user = base/'layers.json'
            user.write_text('keep')
            cache = base/'cache'/('a'*64)
            cache.mkdir(parents=True)
            (cache/'current').write_text('old')
            def register():
                stage = base/'stage'
                device_id = identity.load_or_create(stage)
                (stage/config.SDK_TOKEN_FILE).write_text('mgst_'+'A'*43)
                config.save_pairing(dict(access_token='synthetic',refresh_token='fixture',
                    node_id=device_id.node_id,sdk_token_hint=config.sdk_token_hint(config.sdk_token(stage))),stage)
                onboarding.activate(stage,target)
                return device_id.node_id
            with patch.dict('os.environ',{config.STATE_DIR_ENV:str(target),config.SDK_TOKEN_ENV:''}):
                former = register()
                with config.owner_lock(target):
                    with self.assertRaises(BlockingIOError):
                        onboarding.unpair(base)
                self.assertEqual(config.pairing_state(target)[0],config.VALID)
                with patch.object(onboarding.shutil,'rmtree',side_effect=OSError):
                    with self.assertRaises(OSError):
                        onboarding.unpair(base)
                self.assertTrue(onboarding.pending_unpair(base))
                self.assertFalse(target.exists())
                onboarding.unpair(base)
                self.assertFalse(cache.exists())
                self.assertFalse(onboarding.pending_unpair(base))
                self.assertTrue(onboarding.empty_state(target))
                self.assertFalse(config.sdk_token(target))
                self.assertEqual(user.read_text(),'keep')
                self.assertNotEqual(register(),former)
                self.assertEqual(config.pairing_state(target)[0],config.VALID)

    def test_unpair_refuses_other_directory(self):
        import onboarding
        from musegadget import config
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            other = base/'other'
            other.mkdir()
            (other/'test').touch()
            (base/'state').symlink_to(other)
            for path in (other,base/'state'):
                with patch.dict('os.environ',{config.STATE_DIR_ENV:str(path)}):
                    with self.assertRaises(ValueError):
                        onboarding.unpair(base)
            self.assertTrue((other/'test').exists())

    async def test_cancel_setup(self):
        import onboarding
        with tempfile.TemporaryDirectory() as base:
            app = ui.App(Mock())
            async def wait(target, show, confirm):
                show('setup_wait')
                app.key(ui.B, 1)
                await confirm()
            with patch.object(onboarding, 'run', side_effect=wait):
                await asyncio.wait_for(app.setup(Path(base)/'state'), 1)
            self.assertTrue(app.stop.is_set())
            self.assertFalse(list(Path(base).iterdir()))

    @patch.object(ui.App, 'setup', new_callable=AsyncMock)
    async def test_reconnect_after_sleep(self, _):
        app = ui.App(Mock())
        app.change('reply')
        app.cursor = 2
        app.choices = list('abcd')
        app.line = 'test'
        failed, awake = Mock(), Mock()
        failed.run = AsyncMock(return_value=bridge.link_client.Outcome.UNREACHABLE)
        failed.wait_registered = AsyncMock(side_effect=ConnectionError)
        async def run(stop):
            await stop.wait()
            return bridge.link_client.Outcome.STOPPED
        awake.run = run
        awake.wait_registered = AsyncMock()
        async def resumed(session):
            self.assertIs(session, awake)
            self.assertEqual((app.menu, app.cursor, app.line), ('reply', 2, 'test'))
            self.assertEqual(app.choices, list('abcd'))
            app.stop.set()
        app.interact = AsyncMock(side_effect=resumed)
        with patch.object(bridge, 'connect', side_effect=[failed, awake]), \
             patch.object(bridge, 'Cache'), patch.object(bridge, 'WakeGate') as gate:
            gate.return_value.request.return_value = ('wake_phone', 401)
            await asyncio.wait_for(app.serve(), 6)
            app.interact.assert_awaited_once()
            gate.return_value.request.assert_called_once()
            self.assertIsNone(app.reconnect_menu)

    async def test_exit_while_reconnecting(self):
        app = ui.App(Mock())
        app.disconnected('wake_request')
        for key in (ui.B, ui.B, ui.DOWN, ui.A):
            await asyncio.sleep(0)
            app.key(key, 1)
        await asyncio.sleep(0)
        self.assertEqual(app.menu, 'confirm')
        self.assertFalse(app.resume.is_set())
        app.disconnected('wake_phone')
        self.assertFalse(app.stop.is_set())
        for key in (ui.DOWN, ui.A):
            app.key(key, 1)
            await asyncio.sleep(0)
        self.assertTrue(app.stop.is_set())
        await app.close_offline()

    def test_choices(self):
        good = ['読む','遊ぶ','休む','あなたは？']
        self.assertEqual(dialog.suggestions('["読む","遊ぶ","休む","あなたは？"]'), good)
        self.assertEqual(dialog.suggestions('1. 読む\n2. 遊ぶ\n3. 休む\n4. あなたは？'), good)
        for bad in ('[]', 'a\nb\nc', 'a\nb\nc\nc', 'a\nb\nc\n' + '長'*26):
            with self.assertRaises(ValueError):
                dialog.suggestions(bad)
        self.assertEqual(len(dialog.pages('あ'*55)), 2)

    def test_reply_wrapping(self):
        self.assertEqual(dialog.pages("a"*25+" ladder? Because he wanted to take things to the next level!"),
                         ["a"*25+"\nladder? Because he wanted", "to take things to the next\nlevel!"])
        self.assertEqual(dialog.pages('あ'*26+'桜。'), ['あ'*26+'\n桜。'])
        for line in ['あ'*54, 'あ'*55, 'あ'*22+"can't read", 'Ａ'*82, 'あ'*25+'「春」', 'A'*26+' 昼']:
            pages = dialog.pages(line)
            rows = [row for page in pages for row in page.split('\n')]
            self.assertTrue(all(len(page.split('\n')) <= 2 for page in pages))
            self.assertTrue(all(0 < len(row) <= 27 for row in rows))
            self.assertEqual(''.join(rows).replace(' ',''),line.replace(' ',''))

    async def test_reply_arrows(self):
        player = Mock()
        app = ui.App(player)
        app.line = 'あ'*109
        app.change('reply')
        app.cursor = 2
        app.choices = ui.T['fallback']
        app.display()
        def check(n,marker):
            parts = player.stdin.write.call_args.args[0].decode().split()
            self.assertEqual(app.page,n)
            self.assertEqual(parts[-1],marker)
            self.assertEqual(app.cursor,2)
        check(0,'p2')
        for key,n,marker in [(ui.LEFT,0,'p2'),(ui.RIGHT,1,'p3'),(ui.RIGHT,2,'p1'),
                             (ui.RIGHT,2,'p1'),(ui.LEFT,1,'p3')]:
            await app.handle(None,key)
            app.display()
            check(n,marker)
        app.busy = Mock()
        app.show_reply('idle',ui.T['playing'])
        app.key(ui.RIGHT,True)
        check(2,'p1')
        app.busy.cancel.assert_not_called()
        self.assertTrue(app.actions.empty())
        app.line = '短い返事'
        app.display()
        self.assertEqual(app.page,0)
        self.assertEqual(len(player.stdin.write.call_args.args[0].split()),20)

    async def test_scroll_topics(self):
        app = ui.App(Mock())
        app.chat = AsyncMock()
        topics = ui.T['topics']
        self.assertGreater(len(topics), 4)
        self.assertEqual(len(set(topics)), len(topics))
        for line in [*topics, ui.T['choose_hint']]:
            self.assertLessEqual(len(line), dialog.WIDTH)
            self.assertFalse(set(line) - app.font.keys(), line)
        await app.handle(None, ui.A)
        self.assertEqual(app.menu, 'topics')
        for i, topic in enumerate(topics):
            app.display()
            cmd = app.player.stdin.write.call_args.args[0].decode().split()
            selected = int(cmd[1])
            self.assertIn(selected, range(4))
            self.assertEqual(cmd[3], app.render(ui.T['topic_title']+f'　{i+1}/{len(topics)}'))
            self.assertEqual(cmd[5+selected], app.render(topic))
            self.assertEqual(len(cmd), 20)
            await app.handle(None, ui.DOWN)
        self.assertEqual(app.cursor, 0)
        await app.handle(None, ui.UP)
        self.assertEqual(app.cursor, len(topics)-1)
        await app.handle(None, ui.RIGHT)
        self.assertEqual(app.cursor, 3)
        await app.handle(None, ui.LEFT)
        self.assertEqual(app.cursor, len(topics)-1)
        await app.handle(None, ui.B)
        self.assertEqual(app.menu, 'home')
        app.chat.assert_not_awaited()
        await app.handle(None, ui.SELECT)
        await app.handle(None, ui.RIGHT)
        await app.handle(None, ui.A)
        app.chat.assert_awaited_once_with(None, ui.T['first_message'].format(message=topics[4]))
        app.started = True
        await app.handle(None, ui.SELECT)
        await app.handle(None, ui.UP)
        await app.handle(None, ui.A)
        app.chat.assert_awaited_with(None, topics[-1])

    async def test_both_openings(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock
        for first in (0, 1):
            app = ui.App(Mock())
            app.cursor = first
            sent = []
            async def answer(session, **kw):
                sent.append(kw['message'])
                return SimpleNamespace(message_id='one', text='今日は何をする？')
            async def suggest(session, **kw):
                self.assertFalse(kw['voice'])
                return SimpleNamespace(text='["読む","遊ぶ","休む","あなたは？"]')
            app.conversation.ask = answer
            app.speak = AsyncMock()
            with patch.object(bridge.Conversation, 'ask', side_effect=suggest):
                await app.handle(None, ui.A)
                if first == 0:
                    self.assertEqual(sent, [])
                    await app.handle(None, ui.A)
                    self.assertIn(ui.T['topics'][0], sent[0])
                else:
                    self.assertEqual(sent[0], ui.T['first_question'])
                self.assertEqual(app.menu, 'reply')
                self.assertEqual(app.choices[1], '遊ぶ')
                await app.handle(None, ui.DOWN)
                self.assertEqual(len(sent), 1)
                await app.handle(None, ui.A)
                self.assertEqual(sent[1], '遊ぶ')
                self.assertEqual(app.speak.await_count, 2)

    async def test_audio_waits_for_present_and_stale_ack_is_ignored(self):
        import asyncio
        from unittest.mock import AsyncMock, Mock
        player = Mock()
        player.stdout = asyncio.StreamReader()
        player.stdin.drain = AsyncMock()
        app = ui.App(player)
        app.cache = Mock()
        app.cache.clip.side_effect = lambda name: name
        app.conversation.audio = AsyncMock(return_value=b'test')
        with patch.object(device, 'run', new_callable=AsyncMock) as run:
            task = asyncio.create_task(app.speak(None, 'reply'))
            async with asyncio.timeout(2):
                while not player.stdin.drain.await_count:
                    await asyncio.sleep(0)
            self.assertTrue(player.stdin.write.call_args.args[0].startswith(b'idle -1 1 '))
            player.stdout.feed_data(b'0 1\n')
            await asyncio.sleep(0)
            run.assert_not_called()
            player.stdout.feed_data(b'1 1\n')
            await task
            run.assert_awaited_once()

    async def test_late_choices_keep_normal_avatar(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import Mock, AsyncMock
        app = ui.App(Mock())
        app.conversation.ask = AsyncMock(return_value=SimpleNamespace(message_id='one', text='テスト'))
        app.show = Mock()
        async def speak(*args):
            app.show.reset_mock()
        async def delayed(*args):
            await asyncio.sleep(0)
            return ui.T['fallback']
        app.speak = speak
        app.propose = delayed
        await app.chat(None, message='テスト')
        app.show.assert_called_once_with('idle', 'テスト', ui.T['suggesting'])

    async def test_reselect_and_back(self):
        from unittest.mock import Mock, AsyncMock
        app = ui.App(Mock())
        app.line = 'あ'*55
        app.choices = list(ui.T['fallback'])
        app.change('reply')
        app.conversation.ask = AsyncMock()
        await app.handle(None, ui.RIGHT)
        self.assertEqual(app.page, 1)
        await app.handle(None, ui.B)
        self.assertEqual(app.menu, 'home')
        app.cursor = 2
        await app.handle(None, ui.A)
        self.assertEqual(app.menu, 'reply')
        app.propose = AsyncMock(return_value=None)
        with patch('asyncio.sleep', new_callable=AsyncMock):
            await app.handle(None, ui.X)
        self.assertEqual(app.choices, ui.T['fallback'])
        app.conversation.ask.assert_not_called()

    async def test_exit_only_by_menu(self):
        from unittest.mock import Mock
        app = ui.App(Mock())
        app.change('reply')
        for _ in range(6):
            await app.handle(None, ui.B)
        self.assertEqual(app.menu, 'home')
        self.assertFalse(app.stop.is_set())
        for key in [ui.START, ui.UP, ui.A]:
            await app.handle(None, key)
        self.assertEqual((app.menu, app.cursor), ('confirm', 0))
        await app.handle(None, ui.A)
        self.assertEqual(app.menu, 'options')
        self.assertFalse(app.stop.is_set())
        for key in [ui.A, ui.DOWN, ui.B, ui.B, ui.B]:
            await app.handle(None, key)
        self.assertFalse(app.stop.is_set())
        for key in [ui.UP, ui.A, ui.UP, ui.A, ui.DOWN, ui.A]:
            await app.handle(None, key)
        self.assertTrue(app.stop.is_set())

    def test_start_chord(self):
        from unittest.mock import Mock
        app = ui.App(Mock())
        app.ready = True
        app.key(ui.START, 1)
        for key in (ui.LEFT, ui.RIGHT):
            app.key(key, 1)
            app.key(key, 0)
        app.key(ui.START, 0)
        self.assertTrue(app.actions.empty())
        self.assertEqual([app.brightness.get_nowait() for _ in range(2)], ['down', 'up'])
        app.key(ui.START, 1)
        self.assertTrue(app.actions.empty())
        app.key(ui.START, 0)
        self.assertEqual(app.actions.get_nowait(), ui.START)

    def test_language(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'settings.json'
            import json
            for code in (*dialog.LANGUAGES, 'unknown', '../en'):
                path.write_text(json.dumps({'language':code+'.lang'}))
                actual = code if code in dialog.LANGUAGES else 'ja'
                self.assertEqual(dialog.locale(path),actual)
                self.assertEqual(dialog.language(path),json.loads((dialog.LANG/(actual+'.json')).read_bytes()))
            path.write_bytes(b'{')
            self.assertEqual(dialog.locale(path),'ja')

    def test_all_languages(self):
        import json, re
        from onboarding import Discovery, PROBE, OFFER
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            f=root/'config/system/settings.json'
            f.parent.mkdir(parents=True)
            sender=('192.168.1.2',40000)
            discovery=Discovery()
            discovery.connection_made(Mock())
            discovery.datagram_received(PROBE,sender)
            discovery.transport.sendto.assert_called_once_with(OFFER,sender)
            for code in dialog.LANGUAGES:
                f.write_text(json.dumps({'language':code+'.lang'}))
                t=dialog.language(f)
                latin=code not in ('ch','ja')
                with patch.dict('os.environ',{'PLUMOS_ROOT':folder}):
                    discovery.datagram_received(b'plumOS-Muse-discover-2',sender)
                    discovery.transport.sendto.assert_called_with(b'plumOS-Muse-ready-2 '+code.encode(),sender)
                self.assertEqual(ui.T.keys(),t.keys())
                self.assertEqual(len(t['topics']),16)
                self.assertEqual(len(set(t['fallback'])),4)
                self.assertEqual(set(t['theme_names']),set(themes.KEYS))
                for k,v in t.items():
                    self.assertEqual(sorted(re.findall(r'{[a-z]+}',str(v))),
                                     sorted(re.findall(r'{[a-z]+}',str(ui.T[k]))), (code,k))
                with patch.object(ui,'T',t), patch.object(ui,'LATIN',latin):
                    ui.load_font.cache_clear()
                    app=ui.App(Mock())
                    for line in json.dumps(t,ensure_ascii=False).splitlines():
                        self.assertFalse({c for c in line if not c.isascii()}-app.font.keys(),code)
                    for key in ['topics','offline_options','confirm_options','unpair_options','fallback',
                                'choose_hint','response_hint','home_hint','theme_hint','layer_hint','retry',
                                'mic_keys','unpair_hint','setting_hint','layer_menu_hint','confirm_hint']:
                        for item in t[key] if isinstance(t[key],list) else [t[key]]:
                            self.assertLessEqual(len(item),dialog.width(item,latin),(code,key,item))
                    for menu in ['home','topics','options','themes','layers','unpair','confirm']:
                        app.change(menu)
                        app.display()
                        command=app.player.stdin.write.call_args.args[0].decode().split()
                        for row in command[3:10]:
                            self.assertLessEqual(len(row),27*39)
                    for key in ['setup_wait','setup_match','setup_token','setup_phone','setup_retry']:
                        title,rows,hint=t[key]
                        self.assertLessEqual(len(rows),4)
                        for item in [*rows,hint]:
                            line=item.format(value='MuseGadget000000')
                            self.assertLessEqual(len(line),dialog.width(line,latin),(code,key,line))
            ui.load_font.cache_clear()

    def test_meter(self):
        self.assertEqual(device.bars(device.dbfs(40)), 0)
        self.assertLess(device.bars(device.dbfs(1700)), 6)
        self.assertEqual(device.bars(device.dbfs(32767)), 10)
        steady = b'\x00\x02\x00\xfe'*24000
        loud = b'\x00\x0c\x00\xf4'*12000
        with self.assertRaises(ValueError):
            device.wav(steady)
        self.assertFalse(device.calibration(steady)[2])
        self.assertTrue(device.calibration(steady + loud)[2])
        self.assertFalse(device.audible([300]*10, 160))

    def test_voice(self):
        # Ignore an initial click and DC bias on an unconnected codec input.
        with self.assertRaises(ValueError):
            device.wav(b'\x00\x77\x00\x00'*2400 + b'\x11\x22'*24000)
        for raw in [bytes(24000), b'\x00\x70'*128]:
            with self.assertRaises(ValueError):
                device.wav(raw)
        with wave.open(io.BytesIO(device.wav(bytes(24000)+b'\x00\x06\x00\x00'*6000))) as f:
            self.assertEqual((f.getframerate(), f.getnchannels(), f.getnframes()), (24000, 1, 24000))


if __name__ == '__main__':
    unittest.main()
