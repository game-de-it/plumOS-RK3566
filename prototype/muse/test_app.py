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
import desk
import time
import downloads
import dialog
import bridge
import ui
import layers
import themes
import game as scene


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
    async def test_scene(self):
        info=scene.game_info(['/bin/plumos-text-ui','launch','saturn',
                              'private/dir/Title (JP).cue','--execute'])
        self.assertEqual(info,('Sega Saturn','Title'))
        self.assertNotIn('private',scene.question(info,0))
        with self.assertRaises(ValueError):
            scene.game_info(['sh','launch','saturn','file.cue','--execute'])
        guide=scene.Guide(Mock())
        guide.show=Mock()
        guide.request=AsyncMock(return_value='ok')
        guide.press=AsyncMock(side_effect=[ui.A,ui.A,ui.A,ui.DOWN,ui.B,ui.B])
        await guide.run_guide(info,b'png')
        guide.request.assert_not_awaited()
        guide.press=AsyncMock(side_effect=[ui.A,ui.DOWN,ui.A,ui.RIGHT,ui.A,ui.B])
        await guide.run_guide(info,b'png')
        self.assertEqual(guide.request.await_count,2)
        first,second=guide.request.await_args_list
        self.assertEqual(first.args,(scene.question(info,0),b'png'))
        self.assertEqual(second.args,(ui.T['scene_more'][0],None))

    async def test_guide_voice_preference(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(device,'DATA',Path(directory)):
            self.assertTrue(scene.voice_enabled())
            for value in [False,True]:
                guide=scene.Guide(Mock())
                guide.show=Mock()
                guide.press=AsyncMock(side_effect=[ui.X,ui.B])
                await guide.run_guide(('GB','Test'),b'png')
                self.assertEqual(scene.voice_enabled(),value)

    async def test_guide_voice_modes(self):
        session=Mock(run=AsyncMock(),wait_registered=AsyncMock())
        msg=Mock(text='Hint',message_id='turn')
        channel=Mock(ask=AsyncMock(return_value=msg))
        with patch.object(bridge,'connect',return_value=session), patch.object(ui,'stream_voice',new_callable=AsyncMock) as play:
            reply=asyncio.get_running_loop().create_future()
            await scene.ask(channel,'question',b'img',False,reply)
            self.assertEqual(reply.result(),'Hint')
            self.assertFalse(channel.ask.await_args.kwargs['voice'])
            play.assert_not_awaited()
            reply=asyncio.get_running_loop().create_future()
            await scene.ask(channel,'follow-up',None,True,reply)
            play.assert_awaited_once_with(session,'turn',primed=None,source='scene',first_limit=90)
            self.assertTrue(channel.ask.await_args.kwargs['voice'])
            self.assertIsNone(channel.ask.await_args.kwargs['image'])
            play.side_effect=ConnectionError()
            reply=asyncio.get_running_loop().create_future()
            with self.assertRaises(ConnectionError):
                await scene.ask(channel,'question',b'img',True,reply)
            self.assertEqual(reply.result(),'Hint')

    async def test_guide_audio_starts_before_end_of_stream(self):
        primed=asyncio.get_running_loop().create_future()
        reader=asyncio.StreamReader()
        data=bytearray()
        async def chunks(mid):
            self.assertEqual(mid,'turn')
            yield b''
            yield b'first'
            await primed  # EOS must not be required to start playback.
            yield b'last'

        def write(chunk):
            data.extend(chunk)
            if chunk==b'first':
                reader.feed_data(b'primed\n')

        @asynccontextmanager
        async def fake_player(mode,**kwargs):
            self.assertEqual(mode,'speech')
            writer=Mock(write=write,drain=AsyncMock(),
                        close=lambda:reader.feed_data(b'48000 0\n'))
            yield Mock(stdin=writer,stdout=reader,wait=AsyncMock(return_value=0))

        with patch.object(device,'process',fake_player):
            await asyncio.wait_for(ui.stream_voice(Mock(stream_tts=chunks),'turn',primed=primed),2)
        self.assertEqual(data,b'firstlast')

    async def test_mic_uses_same_voice_and_output_as_choices(self):
        app = ui.App(Mock())
        app.microphone = AsyncMock(return_value=b'fake')
        app.propose = AsyncMock(return_value=list('abcd'))
        app.conversation.ask = AsyncMock(return_value=Mock(message_id='mic',text='Hello'))
        session = Mock()
        with patch.object(ui,'stream_voice',new_callable=AsyncMock) as play:
            for internal in (False,True):
                app.internal = internal
                await app.handle(session,ui.Y)
                self.assertEqual(app.conversation.ask.await_args.kwargs['wav'],b'fake')
                play.assert_awaited_with(session,'mic',internal=internal,present=app.show_speaker)
            self.assertEqual(play.await_count,2)

    @unittest.skipUnless((device.HOME/'native').is_file() and Path('/lib/ld-linux-aarch64.so.1').exists(),
                         'Requires the ARM64 app bundle in the build container')
    async def test_native_stream_before_eof(self):
        # Silent MPEG-2 Layer III frames at 24 kHz, 128 kb/s. Deliberately
        # withhold the last part until the real decoder reports PCM output.
        frame = bytes.fromhex('fff3c4c0') + bytes(380)
        primed = asyncio.get_running_loop().create_future()
        async def chunks(mid):
            yield frame*10
            await primed
            yield frame*4
        command = ['/lib/ld-linux-aarch64.so.1','--library-path',device.HOME/'av',device.HOME/'native']
        with tempfile.TemporaryDirectory() as tmp, patch.object(device,'COMMAND',command):
            cfg = Path(tmp)/'alsa.conf'
            cfg.write_text('pcm.plumos_output { type null }\n')
            with patch.dict(device.os.environ,ALSA_CONFIG_PATH=str(cfg)):
                await asyncio.wait_for(ui.stream_voice(Mock(stream_tts=chunks),'test',
                        primed=primed,present=AsyncMock(return_value=True)),5)
        self.assertTrue(primed.result())

    async def test_voice_short_empty_and_too_large(self):
        reader = asyncio.StreamReader()
        writer = Mock(drain=AsyncMock(), close=lambda:reader.feed_data(b'2400 0\n'))
        @asynccontextmanager
        async def player(*args,**kwargs):
            yield Mock(stdin=writer,stdout=reader,wait=AsyncMock(return_value=0))
        async def chunks(data):
            yield data
        session = Mock(stream_tts=chunks)
        present = AsyncMock(return_value=True)
        with patch.object(device,'process',player):
            for data in (b'',bytes((4<<20)+1)):
                with self.assertRaises(ValueError):
                    await ui.stream_voice(session,data,present=present)
            present.assert_not_awaited()
            await ui.stream_voice(session,b'short',present=present)
            present.assert_awaited_once()
            writer.write.assert_called_once_with(b'short')

    async def test_guide_stop_on_resume(self):
        session=Mock(run=AsyncMock(),wait_registered=AsyncMock())
        guide=scene.Guide(Mock())
        guide.show=Mock()
        guide.conversation=Mock(ask=AsyncMock(return_value=Mock(text='Hint',message_id='turn')))
        started=asyncio.Event()
        stopped=asyncio.Event()
        async def speak(session,mid,primed,**kwargs):
            started.set()
            try:
                await asyncio.Future()
            finally:
                stopped.set()
        commands=iter([ui.A,ui.DOWN,ui.A])
        async def press():
            key=next(commands,None)
            if key: return key
            if not guide.reading:
                await asyncio.Future()
            await started.wait()
            return ui.B
        guide.press=press
        with patch.object(bridge,'connect',return_value=session), patch.object(ui,'stream_voice',speak), patch.object(scene,'voice_enabled',return_value=True):
            await asyncio.wait_for(guide.run_guide(('GB','Test'),b'png'),2)
        self.assertTrue(stopped.is_set())
        self.assertIsNone(guide.speech)

    async def test_scene_empty_first_message(self):
        session=Mock()
        session.send_image=AsyncMock(return_value={'ok':True,'response':{}})
        async def events(sid):
            yield None
            yield None
        session.subscribe_chat=events
        msg=Mock(bound=True,done=True,message_id='one',text='')
        answer=Mock(bound=True,done=True,message_id='two',text='Hint')
        with patch('bridge.MuseTurn') as fake:
            turn=fake.return_value
            turn.replies={'one':msg}
            turn.feed.side_effect=[None, None]
            def feed(event):
                if turn.feed.call_count==2: turn.replies['two']=answer
            turn.feed.side_effect=feed
            result=await bridge.Conversation().ask(session,message='hint',voice=False,
                                                   image=b'png',require_text=True)
            self.assertEqual(result.text,'Hint')
            session.send_image.assert_awaited_once()
            session.send_chat.assert_not_called()

    async def test_guide_requires_confirmation(self):
        env={'PLUMOS_MUSE_GAME':"A & B's Game (JP).cue", 'PLUMOS_MUSE_SYSTEM':'Saturn'}
        with patch.dict('os.environ',env):
            app=ui.App(Mock())
            self.assertEqual(ui.App(Mock()).menu,'home')
        app.chat=AsyncMock()
        app.show=Mock()
        app.display()
        self.assertEqual(app.show.call_args.args[1],"Saturn\nA & B's Game")
        session=Session()
        for key in (ui.DOWN,ui.A,ui.A,ui.A,ui.DOWN,ui.B):
            await app.handle(session,key)
        app.chat.assert_not_awaited()
        self.assertEqual((app.menu,app.cursor),('guide',1))
        for key in (ui.A,ui.DOWN,ui.A):
            await app.handle(session,key)
        app.chat.assert_awaited_once()
        prompt=app.chat.await_args.args[1]
        self.assertIn("A & B's Game",prompt)
        self.assertIn("Saturn",prompt)
        self.assertIn("hint",prompt)
        self.assertNotIn(".cue",prompt)
        self.assertNotIn("(JP)",prompt)
        await app.handle(session,ui.B)
        self.assertTrue(app.stop.is_set())

    async def test_guide_no_path_or_offline_send(self):
        for name in ('/storage/foo.cue','sub/game.chd',r'sub\game',''):
            self.assertIsNone(ui.activities.selected_game({'PLUMOS_MUSE_GAME':name,
                                                        'PLUMOS_MUSE_SYSTEM':'Test'}))
        with patch.dict('os.environ',PLUMOS_MUSE_GAME='Test',PLUMOS_MUSE_SYSTEM='Console'):
            app=ui.App(Mock())
        app.show=Mock()
        app.chat=AsyncMock()
        app.actions.put_nowait(ui.B)
        await asyncio.wait_for(app.offline(),1)
        self.assertTrue(app.stop.is_set())
        app.chat.assert_not_awaited()
        self.assertEqual(app.menu,'guide')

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
            app.push('talk')
            app.display()
            self.assertEqual(app.show.call_args.args[3][1], 'みかんから質問してもらう')
            session.name = '  ゆず\nちゃん  '
            self.assertEqual(await app.cache.sync(session, check), 'cached')
            self.assertEqual(session.downloads, 2)
            app.line = 'hello'
            app.display()
            self.assertEqual(app.show.call_args.args[3][2], 'ゆず ちゃんに次の質問を頼む')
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
            await press(ui.START,ui.DOWN,ui.A,ui.DOWN,ui.A)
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
            await press(ui.B,ui.B,ui.B)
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

    def test_saved_files(self):
        with tempfile.TemporaryDirectory() as tmp, patch('os.path.ismount',return_value=True):
            root=Path(tmp)
            self.assertEqual(device.saved_media(root),[])
            folder=root/'Roms/MUSE/Downloads/Images'
            folder.mkdir(parents=True)
            names=['my photo.JPEG','clip.MP4','夕方 の空.png','a.jpg']
            videos=folder.parent/'Videos'
            videos.mkdir()
            for name in names+['.hidden.mp4','file.mp4.part','other.csv']:
                target=videos if name.lower().endswith('.mp4') else folder
                (target/name).write_bytes(b'read only')
            for other in [folder.parent.parent,folder.parent,folder.parent/'Files',videos]:
                other.mkdir(exist_ok=True)
                (other/'background.png').write_bytes(b'not a preview')
            (folder/'misplaced.mp4').write_bytes(b'not a preview')
            import os
            os.utime(videos/'clip.MP4',(1,1))
            self.assertEqual(device.saved_media(root)[-1],'clip.MP4')
            (folder/'dir.jpg').mkdir()
            (videos/'empty.mp4').touch()
            (folder/'link.jpg').symlink_to(folder/names[0])
            self.assertCountEqual(device.saved_media(root),names)
            for name in names:
                with device.local_media(root,name) as link:
                    self.assertTrue(link.is_symlink())
                    self.assertEqual(link.read_bytes(),b'read only')
                    self.assertNotIn(' ',str(link))
                self.assertFalse(link.is_symlink())
            for name in ('../a.jpg','link.jpg','empty.mp4','dir.jpg','other.csv'):
                with self.assertRaises((ValueError,OSError)),device.local_media(root,name):
                    self.fail('unexpected source')

    async def test_download_path_protection(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,'USER_VOLUME',Path(tmp)):
            root=Path(tmp)
            item=('sandbox://workspace/your_files/test.png',None,10)
            with patch('os.path.ismount',return_value=False), self.assertRaises(OSError):
                await bridge.save_attachment(None,root,'key',item)
            self.assertFalse((root/'Roms').exists())
            with patch('os.path.ismount',return_value=True):
                parent=root/'Roms/MUSE'
                parent.mkdir(parents=True)
                (parent/'Downloads').symlink_to(root)
                with self.assertRaises(OSError):
                    await bridge.save_attachment(None,root,'key',item)
                with self.assertRaises(OSError):
                    device.saved_media(root)
                self.assertFalse((root/'Images').exists())

    async def test_saved_picture_background(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,'USER_VOLUME',Path(tmp)), \
                patch('os.path.ismount',return_value=True):
            root=Path(tmp)
            name='夜の 城.JPG'
            source=downloads.folder(root,'Images',create=True)/name
            source.write_bytes(b'image data')
            app=ui.App(Mock())
            app.cache=Mock(current=root,clip=Mock(return_value='idle'))
            (root/'idle.mp4.mask').touch()
            app.layers=layers.Layers(root/'Images/Muse', root/'settings.json')
            app.layers.save({'foreground':'stars.png','background':None},theme='sakura')
            before=app.layers.settings.read_bytes()
            dest=app.layers.root/'background'
            (dest/name).write_bytes(b'keep')
            app.saved=[name]
            app.presented=AsyncMock(return_value=1)
            async def choose(key):
                app.actions.put_nowait(key)
                with patch('asyncio.sleep',new_callable=AsyncMock):
                    await app.preview_background(None)
                self.assertEqual(app.menu,'saved')
                self.assertFalse(app.ready)
            await choose(ui.B)
            self.assertEqual(len(list(dest.iterdir())),1)
            self.assertEqual(app.layers.settings.read_bytes(),before)
            token=b'@'+name.encode().hex().encode()
            self.assertIn(token,app.player.stdin.write.call_args.args[0].split())
            with patch.object(app.layers,'save',side_effect=OSError):
                await choose(ui.A)
            self.assertEqual(len(list(dest.iterdir())),1)
            self.assertEqual(before,app.layers.settings.read_bytes())
            await choose(ui.A)
            await choose(ui.A)
            self.assertEqual(len(list(dest.iterdir())),2)
            self.assertEqual((dest/name).read_bytes(),b'keep')
            self.assertEqual(source.read_bytes(),b'image data')
            source.unlink()
            saved=layers.Layers(app.layers.root,app.layers.settings)
            self.assertEqual(saved.theme,'sakura')
            self.assertEqual(saved.selected['foreground'],'stars.png')
            self.assertEqual((dest/saved.selected['background']).read_bytes(),b'image data')

    async def test_background_needs_visible_preview(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,'USER_VOLUME',Path(tmp)), \
                patch('os.path.ismount',return_value=True), patch('asyncio.sleep',new_callable=AsyncMock):
            root=Path(tmp)
            image=downloads.folder(root,'Images',create=True)/'test.png'
            image.write_bytes(b'unreadable')
            app=ui.App(Mock())
            app.cache=Mock(current=root,clip=Mock(return_value='idle'))
            app.layers=layers.Layers(root/'Images/Muse',root/'settings.json')
            app.saved=[image.name]
            app.presented=AsyncMock(side_effect=RuntimeError('no overlay'))
            await app.preview_background(None)
            app.presented.assert_not_awaited()
            (root/'idle.mp4.mask').touch()
            await app.preview_background(None)
            app.presented.assert_awaited_once()
            self.assertFalse(app.layers.settings.exists())
            self.assertEqual(app.menu,'saved')
            self.assertFalse(list((app.layers.root/'background').iterdir()))

    async def test_offline_gallery(self):
        app=ui.App(Mock())
        shown=asyncio.Event()
        async def present(file):
            self.assertEqual(file.read_bytes(),b'png')
            shown.set()
            await asyncio.Event().wait()
        app.present_file=present
        async def wait_ready():
            while not app.ready:
                await asyncio.sleep(0)
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,'USER_VOLUME',Path(tmp)), \
                patch('os.path.ismount',return_value=True), patch.object(bridge,'fetch_media') as fetch:
            async with asyncio.timeout(3):
                app.disconnected('offline')
                try:
                    for key in (ui.LEFT,ui.A,ui.A):
                        await wait_ready()
                        app.key(key,True)
                    await wait_ready()
                    self.assertEqual((app.menu,app.saved),('saved',[]))
                    self.assertFalse(app.resume.is_set())
                    folder=Path(tmp)/'Roms/MUSE/Downloads/Images'
                    folder.mkdir(parents=True)
                    (folder/'image.png').write_bytes(b'png')
                    app.key(ui.X,True)
                    await wait_ready()
                    app.key(ui.A,True)
                    await shown.wait()
                    app.disconnected('wake_phone')
                    self.assertFalse(app.resume.is_set())
                    app.key(ui.B,True)
                    await wait_ready()
                    self.assertEqual(app.menu,'saved')
                    app.key(ui.B,True)
                    await wait_ready()
                    self.assertEqual((app.menu,app.cursor),('library',0))
                    self.assertFalse(app.resume.is_set())
                    app.key(ui.B,True)
                    await wait_ready()
                    self.assertEqual((app.menu,app.cursor),('offline',3))
                    self.assertTrue(app.resume.is_set())
                    fetch.assert_not_called()
                finally:
                    await app.close_offline()

    async def test_offline_audio(self):
        app=ui.App(Mock())
        started=asyncio.Event()
        played=[]
        async def play(mode,path,*,internal):
            self.assertEqual((mode,path.suffix,path.read_bytes()),('play','.wav',b'local'))
            played.append((path,internal))
            started.set()
            if len(played)==1:
                await asyncio.Event().wait()
        async def ready():
            while not app.ready:
                await asyncio.sleep(0)
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,'USER_VOLUME',Path(tmp)), \
                patch('os.path.ismount',return_value=True), patch.object(device,'run',side_effect=play), \
                patch.object(bridge,'fetch_media') as fetch:
            async with asyncio.timeout(3):
                folder=Path(tmp)/'Roms/MUSE/Downloads/Audio'
                folder.mkdir(parents=True)
                name='長いファイル名 '*8+'test.WAV'
                (folder/name).write_bytes(b'local')
                self.assertTrue(app.saved_label(name).endswith('.WAV'))
                for other in ['.hidden.wav','empty.mp3','wrong.mp4','music.mid','a.wav.part','data.csv']:
                    (folder/other).write_bytes(b'' if other=='empty.mp3' else b'x')
                (folder/'link.mp3').symlink_to(folder/name)
                app.disconnected('offline')
                try:
                    for key in (ui.LEFT,ui.A,ui.A):
                        await ready()
                        app.key(key,True)
                    await ready()
                    self.assertEqual(app.saved,[name])
                    app.key(ui.A,True)
                    await started.wait()
                    app.key(ui.B,True)
                    await ready()
                    self.assertEqual((app.menu,app.cursor),('saved',0))
                    self.assertFalse(played[0][0].is_symlink())
                    app.internal=False
                    app.key(ui.A,True)
                    await ready()
                    self.assertEqual([internal for _,internal in played],[True,False])
                    self.assertFalse(played[1][0].is_symlink())
                    self.assertEqual(app.menu,'saved')
                    fetch.assert_not_called()
                finally:
                    await app.close_offline()

    async def test_saved_before_pairing(self):
        import onboarding
        app=ui.App(Mock())
        seen=[]
        async def setup(target,show,confirm):
            show('setup_wait')
            app.key(ui.B if seen else ui.X,True)
            await confirm()
        def select_back():
            seen.append(app.menu)
            app.actions.put_nowait(ui.B)
        app.display=select_back
        with tempfile.TemporaryDirectory() as tmp,patch.object(onboarding,'run',side_effect=setup):
            await asyncio.wait_for(app.setup(Path(tmp)/'state'),2)
        self.assertEqual(seen,['saved'])
        self.assertTrue(app.stop.is_set())

    async def test_late_attachment(self):
        session = Session()
        session.stream_http = Mock(side_effect=session.gadget_stream)
        session.request = AsyncMock()
        app = ui.App(Mock())
        sid = app.conversation.sid
        path = 'sandbox://workspace/your_files/blue sky.mp4'
        video = {'mime':'video/mp4', 'byte_len':9, 'path':path}
        payload = {'session_id':sid, 'data':{'videos':[video]}}
        event = {'event_name':'delta.presentation','role':'assistant','payload':payload}
        events = [event, event, dict(event, role='user')]
        session.request.return_value = {'status':200, 'response':{'result':{'chat_events':events}}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app.cache = Mock(root=root, clip=Mock(return_value='-'))
            for key in (ui.LEFT,ui.A,ui.UP,ui.UP,ui.A):
                await app.handle(session,key)
            self.assertEqual((app.menu,app.media),('media',[]))
            session.request.assert_not_called()
            bridge.remember_chat(root,sid)
            await app.handle(session,ui.X)
            app.display()
            self.assertEqual(app.media,[(path,'.mp4',9)])
            file = await bridge.fetch_media(session,app.media[0],root)
            self.assertEqual(file.stat().st_size,9)
            session.stream_http.assert_called_once_with('GET','/fs/raw/workspace/your_files/blue%20sky.mp4')
            file.unlink()
            for size in (8,10):
                with self.assertRaises(ValueError):
                    await bridge.fetch_media(session,(path,'.mp4',size),root)
                file.unlink()
            await app.handle(session,ui.B)
            self.assertEqual((app.menu,app.cursor),('library',4))

    async def test_video_with_sound(self):
        for internal, prefix in [(True, b'sound:'), (False, b'media:')]:
            player = Mock()
            player.stdin.drain = AsyncMock()
            # An acknowledgement for an earlier cancelled clip must be ignored.
            player.stdout.readline = AsyncMock(side_effect=[
                b'0 1 1024 7 0 1\n', b'1 2\n', b'1 1 720000 900 0 360\n'])
            app = ui.App(player)
            app.internal = internal
            app.change('media')
            app.media = [('sandbox://workspace/your_files/test.mp4','.mp4',9)]
            session = Session()
            session.stream_http = session.gadget_stream
            await asyncio.wait_for(app.handle(session,ui.A),1)
            self.assertEqual(app.menu,'media')
            self.assertEqual(player.stdout.readline.await_count,3)
            path = player.stdin.write.call_args.args[0].split()[0]
            self.assertTrue(path.startswith(prefix))
            self.assertFalse(Path(path[len(prefix):].decode()).exists())

    async def test_project_video(self):
        folder = 'sandbox://workspace/video-projects/'
        path = folder+'project id/clip.mp4'
        item = {'mime':'video/mp4','byte_len':9,'path':path}
        event = {'role':'assistant','event_name':'delta.presentation',
                 'payload':{'session_id':'one','data':{'videos':[item]}}}
        self.assertFalse(bridge.media_items([event],'other'))
        items = bridge.media_items([event],'one')
        self.assertEqual(items,[(path,'.mp4',9)])
        session = Session()
        session.stream_http = Mock(side_effect=session.gadget_stream)
        with tempfile.TemporaryDirectory() as tmp:
            await bridge.fetch_media(session,items[0],Path(tmp))
        session.stream_http.assert_called_once_with('GET','/fs/raw/workspace/video-projects/project%20id/clip.mp4')
        for bad in ('../file.mp4','id/%2e%2e/file.mp4','id/data.json','id/a?f.mp4','id//file.mp4'):
            item['path'] = folder+bad
            self.assertFalse(bridge.media_items([event],'one'))
        item.update(path=path,mime='image/png')
        self.assertFalse(bridge.media_items([event],'one'))

    async def test_all_files_automatic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = ui.App(Mock())
            app.cache = Mock(root=root)
            sid = app.conversation.sid
            session = Session()
            session.stream_http = Mock(side_effect=session.gadget_stream)
            events = []
            session.request = AsyncMock(return_value={'status':200,'response':{'result':{'chat_events':events}}})
            def add(name, mime, length=9):
                item = {'path':'sandbox://workspace/your_files/'+name,'mime':mime,'byte_len':length}
                events.append({'event_name':'delta.presentation','role':'assistant',
                               'payload':{'session_id':sid,'data':{'files':[item]}}})
            with patch.object(bridge,'USER_VOLUME',root), patch('os.path.ismount',return_value=True):
                app.track_request()
                worker = asyncio.create_task(app.export_loop(session))
                try:
                    await asyncio.sleep(.02)
                    self.assertEqual(session.downloads,0)
                    folder = root/'Roms/MUSE/Downloads/Files'
                    folder.mkdir(parents=True)
                    (folder/'data.csv').write_text('original')
                    for args in [('data.csv','text/csv'),('音声.wav','audio/wav'),
                                 ('notes.pdf','application/pdf'),('CON.zip','application/zip'),
                                 ('unknown.xyz',None),('other/data.csv','text/csv'),
                                 ('photo.PNG',None),('movie.mp4','video/mp4')]:
                        add(*args)
                    app.files_now.set()
                    async with asyncio.timeout(4):
                        while session.downloads < 8 or not (folder/'data (3).csv').exists():
                            await asyncio.sleep(.01)
                    self.assertEqual((folder/'data.csv').read_text(),'original')
                    self.assertEqual({p.name for p in folder.iterdir()},
                        {'data.csv','data (2).csv','data (3).csv','notes.pdf','_CON.zip','unknown.xyz'})
                    self.assertEqual({p.name for p in folder.parent.iterdir()},
                                     {'Images','Videos','Audio','Files'})
                    self.assertTrue((folder.parent/'Audio/音声.wav').is_file())
                    self.assertCountEqual(device.saved_media(root),['photo.PNG','movie.mp4','音声.wav'])
                    self.assertEqual(app.menu,'home')
                    self.assertEqual(session.downloads,8)
                    app.files_now.set()
                    await asyncio.sleep(.05)
                    self.assertEqual(session.downloads,8)
                finally:
                    worker.cancel()
                    await asyncio.gather(worker,return_exceptions=True)

    async def test_incomplete_attachment_and_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/'Roms/MUSE/Downloads/Files'
            session=Session()
            session.stream_http=Mock(side_effect=session.gadget_stream)
            path='sandbox://workspace/your_files/file.bin'
            with patch.object(bridge,'USER_VOLUME',root),patch('os.path.ismount',return_value=True):
                for n in (1,10):
                    with self.assertRaises(ValueError):
                        await bridge.save_attachment(session,root,'key',(path,None,n))
                with self.assertRaises(OSError):
                    await bridge.save_attachment(session,root,'key',(path,None,1<<32))
                self.assertFalse(list(folder.iterdir()))
                self.assertFalse((root/'saved-files/key').exists())
                out=await bridge.save_attachment(session,root,'key',(path,None,None))
                self.assertEqual(out.read_bytes(),b'\0\0\0\x18ftyp\x01')
                self.assertIsNone(await bridge.save_attachment(session,root,'key',(path,None,None)))

    def test_media_scope(self):
        path = 'sandbox://workspace/your_files/'
        image = {'mime':'image/png','byte_len':1024,'path':path+'image.png'}
        def items(**props):
            obj = dict(image,**props)
            event = {'role':'assistant','event_name':'delta.presentation',
                     'payload':{'session_id':'one','data':{'images':[obj]}}}
            self.assertFalse(bridge.media_items([event],'two'))
            return bridge.media_items([event],'one')
        self.assertEqual(items(),[(image['path'],'.png',1024)])
        for other in ('https://example.org/img',path+'../hidden',path+'%2e%2e/a',path+'a?x'):
            self.assertFalse(items(path=other))
        self.assertFalse(items(byte_len=17<<20))
        self.assertFalse(items(mime='text/html'))
        self.assertFalse(items(missing=True))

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
            await press(ui.START,ui.DOWN,ui.A,ui.A)
            self.assertEqual(app.menu,'themes')
            for i,key in enumerate(themes.KEYS):
                self.assertEqual(app.cursor,i)
                command = app.player.stdin.write.call_args.args[0].decode().split()
                self.assertEqual(command[-24:-16],themes.colors(key).split())
                await press(ui.DOWN)
            await press(ui.UP,ui.B)
            self.assertEqual(app.menu,'look')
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
            self.assertEqual((app.menu,app.cursor),('look',0))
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
        for char in ui.T['accept'] + ui.BACK:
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
        for key in (ui.START, ui.UP, ui.UP, ui.A, ui.DOWN, ui.A):
            await app.handle(None,key)
        self.assertEqual((app.menu,app.cursor),('unpair',0))
        for key in (ui.A, ui.A, ui.DOWN, ui.B):
            await app.handle(None,key)
        self.assertEqual((app.menu,app.cursor),('account',1))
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
        for key in (ui.START, ui.UP, ui.UP, ui.A, ui.DOWN, ui.A, ui.DOWN, ui.B, ui.A):
            await asyncio.sleep(0)
            app.key(key, 1)
            if key==ui.START: app.key(key,0)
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
            desk.Settings(base/'desk.json').save('minutes',30)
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
                self.assertFalse((base/'desk.json').exists())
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
        for key in (ui.B, ui.B, ui.START, ui.UP, ui.A):
            await asyncio.sleep(0)
            app.key(key, 1)
            if key==ui.START: app.key(key,0)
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

    def test_scroll_filenames(self):
        app=ui.App(Mock())
        def rows():
            app.display()
            return app.player.stdin.write.call_args.args[0].decode().split()[5:9]
        for latin in (False,True):
            with patch.object(ui,'LATIN',latin):
                app.change('saved')
                name='same-prefix-'*5+'20261230-1910.mp3'
                other=name.replace('1910','1920')
                app.saved=[name,other,'short.wav']
                first=rows()
                self.assertGreater(len(first[0]),27*39)
                self.assertEqual(first[0],app.render(name,scroll=True))
                self.assertEqual(first[1],app.render(app.saved_label(other)))
                self.assertEqual(first[2],app.render('short.wav'))
                app.cursor=1
                second=rows()
                self.assertLessEqual(len(second[0]),27*39)
                self.assertNotEqual(first[0],second[1])
                self.assertEqual(second[1],app.render(other,scroll=True))
                app.change('media')
                app.media=[('folder/'+name,None,None)]
                self.assertEqual(rows()[0],first[0])
                app.change('saved')
                app.saved=['あ'*27,'あ'*28+'.mp3']
                self.assertEqual(len(rows()[0]),27*39)
                app.cursor=1
                self.assertGreater(len(rows()[1]),27*39)

    def test_desk_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'desk.json'
            cfg=desk.Settings(path)
            self.assertEqual((cfg.minutes,cfg.hourly,cfg.window),(0,0,0))
            cfg.save('minutes',30)
            cfg.save('hourly',1)
            cfg.save('window',2)
            cfg=desk.Settings(path)
            self.assertEqual((cfg.minutes,cfg.hourly,cfg.window),(30,1,2))
            self.assertTrue(cfg.allowed(18))
            self.assertFalse(cfg.allowed(23))
            with self.assertRaises(ValueError):
                cfg.save('minutes',1)
            path.write_text('{"minutes":30,"hourly":1,"window":-1}')
            cfg=desk.Settings(path)
            self.assertFalse(cfg.minutes or cfg.hourly)

    def test_desk_clock_boundaries(self):
        cfg=desk.Settings(Path('/nonexistent/desk.json'))
        timer=desk.Schedule()
        # Build times in the test process's own time zone, just like the UI.
        def stamp(hour,minute,sec=0):
            return time.mktime((2026,1,12,hour,minute,sec,0,0,-1))
        def poll(wall,online=True):
            return timer.poll(cfg,(wall,wall,wall),online)
        start=stamp(9,55)
        self.assertFalse(any(poll(start+i) for i in range(302)))
        cfg.minutes=5
        cfg.hourly=1
        timer.reset()
        self.assertFalse(any(poll(start+i) for i in range(300)))
        self.assertEqual(poll(start+300),'hourly')
        self.assertFalse(any(poll(start+i) for i in range(301,360)))
        self.assertEqual(poll(start+360),'talk')
        # Re-entering the same local hour, including a fall-back, must not repeat.
        timer.reset()
        self.assertIsNone(poll(start+299))
        self.assertIsNone(poll(start+300))
        for h,online in [(6,True),(11,False),(22,True)]:
            timer.reset()
            self.assertIsNone(poll(stamp(h,0)-1,online))
            self.assertIsNone(poll(stamp(h,0),online))
            self.assertIsNone(poll(stamp(h,0)+1,True))
        timer.reset()
        self.assertIsNone(poll(stamp(8,0)-1))
        self.assertEqual(poll(stamp(8,0)),'hourly')
        timer.reset()
        self.assertIsNone(poll(stamp(16,0)))

    def test_desk_suspend_and_clock_correction(self):
        cfg=desk.Settings(Path('/nonexistent/desk.json'))
        cfg.minutes,cfg.hourly=5,1
        base=time.mktime((2026,1,12,11,59,58,0,0,-1))
        for advance in [(2,0,2),(2,0,0),(3602,3602,3602)]:
            timer=desk.Schedule()
            timer.poll(cfg,(base,0,0),True)
            w,m,b=advance
            self.assertFalse(any(timer.poll(cfg,(base+w+i,m+i,b+i),True) for i in range(300)))
            self.assertEqual(timer.poll(cfg,(base+w+300,m+300,b+300),True),'talk')

    async def test_desk_voice_and_isolation(self):
        app=ui.App(Mock())
        app.line='not sent'
        app.choices=list('abcd')
        app.presented=AsyncMock()
        app.desk_cfg.window=3
        app.desk_cfg.minutes=5
        app.desk_cfg.hourly=1
        session=Mock()
        async def play(client,mid,**kw):
            self.assertIs(client,session)
            self.assertEqual(mid,'1')
            self.assertTrue(kw['internal'])
            self.assertTrue(await kw['present']())
        with patch.object(bridge.Conversation,'ask',return_value=Mock(text='Hello',message_id='1')) as ask, \
             patch.object(ui,'stream_voice',side_effect=play) as run:
            for menu in ('reply','game','home','desk_settings','saved','options','check_help'):
                app.change(menu)
                await app.desk_event(session,'talk')
            app.change('desk')
            await app.desk_event(None,'talk')
            await app.desk_event(None,'hourly')
            ask.assert_not_awaited()
            await app.desk_event(session,'talk')
            self.assertNotIn(app.line,ask.call_args.kwargs['message'])
            await app.desk_event(session,'hourly')
            self.assertIn(time.strftime('%H:%M'),ask.call_args.kwargs['message'])
            self.assertEqual([c.kwargs['source'] for c in run.await_args_list],['desk talk','desk hourly'])
            self.assertEqual(app.presented.await_count,2)
            self.assertEqual(app.line,'not sent')
            self.assertEqual(app.choices,list('abcd'))
            self.assertFalse(app.recent_requests)

    async def test_desk_settings_and_reconnect(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'desk.json'
            app = ui.App(Mock())
            app.desk_cfg = desk.Settings(path)
            for key in [ui.X,ui.A, ui.A,ui.DOWN,ui.A, ui.DOWN,ui.A,ui.DOWN,ui.A,ui.B]:
                await app.handle(None,key)
                app.display()
            self.assertEqual(app.menu,'desk')
            cfg = desk.Settings(path)
            self.assertEqual((cfg.minutes,cfg.hourly),(5,1))
            app.disconnected('offline')
            await asyncio.sleep(0)
            self.assertEqual(app.menu,'desk')
            await app.close_offline()
            self.assertEqual(app.menu,'desk')
            await app.handle(None,ui.B)
            self.assertEqual(app.menu,'home')
            app.disconnected('offline')
            await asyncio.sleep(0)
            app.key(ui.X,1)
            async with asyncio.timeout(2):
                while app.menu!='desk':
                    await asyncio.sleep(0)
            await app.close_offline()
            self.assertEqual(app.menu,'desk')
            await app.handle(None,ui.B)
            self.assertEqual(app.menu,'home')
            self.assertFalse(app.parents)

    async def test_desk_discards_late_time(self):
        app = ui.App(Mock())
        app.change('desk')
        app.desk_cfg.window=3
        app.desk_cfg.hourly=1
        t=time.mktime((2026,1,12,9,0,0,0,0,-1))
        old,late=time.localtime(t),time.localtime(t+60)
        with patch.object(bridge.Conversation,'ask',return_value=Mock(text='09:00',message_id='m')), \
             patch.object(ui,'stream_voice',new_callable=AsyncMock) as audio, \
             patch.object(time,'localtime',side_effect=[old,late]):
            await app.desk_event(Mock(),'hourly')
            audio.assert_not_awaited()

    async def test_desk_stop(self):
        app=ui.App(Mock())
        app.change('desk')
        app.desk_cfg.window=3
        app.desk_cfg.minutes=5
        started=asyncio.Event()
        async def wait(*a,**kw):
            started.set()
            await asyncio.Event().wait()
        app.desk_chat.ask=wait
        app.desk_timer.poll=Mock(side_effect=['talk',None,None,None])
        task=asyncio.create_task(app.controls(Mock()))
        try:
            await asyncio.wait_for(started.wait(),2)
            app.key(ui.B,True)
            async with asyncio.timeout(2):
                while not app.ready:
                    await asyncio.sleep(0)
            self.assertEqual(app.menu,'desk')
            app.key(ui.B,True)
            async with asyncio.timeout(2):
                while app.menu=='desk':
                    await asyncio.sleep(0)
            self.assertEqual(app.menu,'home')
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def test_dashboard(self):
        app=ui.App(Mock())
        for split,keys in [(False,[ui.RIGHT,ui.RIGHT,ui.RIGHT]),(True,[ui.DOWN,ui.RIGHT])]:
            app.split=split
            app.change('home')
            for key in keys: await app.handle(None,key)
            self.assertEqual(app.cursor,3)
            await app.handle(None,ui.X)
            self.assertEqual(app.menu,'desk')
            app.display()
            await app.handle(None,ui.B)
            self.assertEqual((app.menu,app.cursor),('home',3))
        self.assertFalse(app.parents)

    async def test_activities(self):
        app=ui.App(Mock())
        async def press(*keys):
            for key in keys:
                await app.handle(None,key)
                app.display()
        scene=Mock(text='{"scene":"Next?", "choices":["red","blue","green","yellow"],"correct":1}')
        with patch.object(bridge.Conversation,'ask',return_value=scene) as ask:
            await press(ui.RIGHT,ui.A,ui.A)
            self.assertEqual(app.menu,'game')
            await press(ui.B,ui.A,ui.A)
            self.assertEqual(ask.await_count,1)
            await press(ui.A)
            self.assertIn('red',ask.call_args.kwargs['message'])
            await press(ui.B,ui.DOWN,ui.A,ui.A,ui.A)
            self.assertEqual(app.menu,'game')
            self.assertEqual(app.rounds[1]['scene'],'Next?')
            await press(ui.DOWN,ui.A)
            self.assertIn(ui.T['correct'],app.rounds[1]['scene'])
            self.assertEqual(ask.await_count,3)
            await press(ui.A)
            self.assertEqual(ask.await_count,4)
            self.assertFalse(app.started)
        for text in ('{}','not a scene',scene.text.replace(':1}',':true}'),scene.text.replace('red','blue')):
            with self.assertRaises(ValueError):
                ui.activities.parse_turn(text,True)

    async def test_create_confirmation(self):
        app=ui.App(Mock())
        app.track_request=Mock()
        session=Mock()
        session.send_chat=AsyncMock(return_value={'ok':True})
        for key in [ui.RIGHT,ui.RIGHT,ui.A,ui.DOWN,ui.DOWN,ui.A,ui.DOWN,ui.A,ui.A,ui.A,ui.A]:
            await app.handle(session,key)
        self.assertEqual((app.menu,app.cursor),('request',0))
        session.send_chat.assert_not_awaited()
        await app.handle(session,ui.DOWN)
        await app.handle(session,ui.A)
        self.assertEqual(app.menu,'queued')
        self.assertIn('MP3',session.send_chat.call_args.args[0])
        app.track_request.assert_called_once_with(session.send_chat.call_args.kwargs['session_id'])
        self.assertNotEqual(app.track_request.call_args.args[0],app.conversation.sid)
        await app.handle(session,ui.B)
        self.assertEqual(app.menu,'moods')
        session.send_chat.assert_awaited_once()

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
        self.assertEqual(app.menu, 'talk')
        await app.handle(None, ui.B)
        self.assertEqual(app.menu, 'home')
        app.chat.assert_not_awaited()
        await app.handle(None, ui.SELECT)
        await app.handle(None, ui.RIGHT)
        await app.handle(None, ui.A)
        app.chat.assert_awaited_once_with(None, ui.T['first_message'].format(message=topics[4]))
        app.started = True
        await app.handle(None, ui.B)
        await app.handle(None, ui.SELECT)
        await app.handle(None, ui.UP)
        await app.handle(None, ui.A)
        app.chat.assert_awaited_with(None, topics[-1])

    async def test_both_openings(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock
        for first in (0, 1):
            app = ui.App(Mock())
            await app.handle(None, ui.A)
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
        reader = asyncio.StreamReader()
        synced = asyncio.Event()
        writer = Mock(drain=AsyncMock(), close=lambda:reader.feed_data(b'48000 0\n'))
        def first(chunk):
            if not synced.is_set():
                reader.feed_data(b'primed\n')
                synced.set()
        writer.write.side_effect = first
        async def chunks(mid):
            yield b'1'*1024
            yield b'2'*2048
            await synced.wait()
            yield b'last'
        @asynccontextmanager
        async def fake_player(mode,**kwargs):
            self.assertEqual(mode,'speech')
            self.assertTrue(kwargs['env']['ALSA_CONFIG_PATH'].endswith('/internal.conf'))
            yield Mock(stdin=writer,stdout=reader,wait=AsyncMock(return_value=0))

        with patch.object(device,'process',fake_player):
            task = asyncio.create_task(app.speak(Mock(stream_tts=chunks), 'reply'))
            async with asyncio.timeout(2):
                while not player.stdin.drain.await_count:
                    await asyncio.sleep(0)
            self.assertTrue(player.stdin.write.call_args.args[0].startswith(b'idle -1 1 '))
            player.stdout.feed_data(b'0 1\n')
            await asyncio.sleep(0)
            writer.write.assert_not_called()
            player.stdout.feed_data(b'1 1\n')
            await asyncio.wait_for(task,2)
            self.assertEqual([c.args[0] for c in writer.write.call_args_list],[b'1'*1024+b'2'*2048,b'last'])

    async def test_voice_cancel_and_expired_announcement(self):
        started = asyncio.Event()
        closed = []
        async def chunks(mid):
            try:
                yield b'x'*3072
                started.set()
                await asyncio.Future()
            finally:
                closed.append('sdk')
        writer = Mock(drain=AsyncMock())
        @asynccontextmanager
        async def player(*args,**kwargs):
            try:
                yield Mock(stdin=writer,stdout=asyncio.StreamReader())
            finally:
                closed.append('player')
        session = Mock(stream_tts=chunks)
        with patch.object(device,'process',player):
            await ui.stream_voice(session,'old',present=AsyncMock(return_value=False))
            writer.write.assert_not_called()
            self.assertCountEqual(closed,['player','sdk'])
            closed.clear()
            task = asyncio.create_task(ui.stream_voice(session,'new',present=AsyncMock(return_value=True)))
            await asyncio.wait_for(started.wait(),2)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertCountEqual(closed,['player','sdk'])
            writer.write.assert_called_once()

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
        await app.handle(None, ui.A)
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
        for key in [ui.START, ui.UP, ui.A, ui.DOWN, ui.A]:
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
                    for menu in ['home','offline','talk','desk','desk_settings','desk_minutes','desk_hourly','desk_window','play','library','make','products','moods','request','need_net','look','sound','account','genres','difficulties','topics','options','themes','layers','unpair','confirm']:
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
