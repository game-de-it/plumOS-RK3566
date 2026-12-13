import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import sd2


class Migration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        settings = patch.multiple(sd2, FE=root/'fe', SD=root/'sd', PART=97,
                                  report=lambda text: None)
        settings.start()
        self.addCleanup(settings.stop)
        self.user = root/'user'
        self.base = sd2.SD/'plumOS-Backup'
        self.base.mkdir(parents=True)
        self.files = {
            sd2.FE/'VERSION': b'0.2.4',
            sd2.FE/'saves/gb/test.srm': b'ram',
            sd2.FE/'state/picoarch/md/.picoarch-game/t.st0': b'pico',
            sd2.FE/'config/frontend/settings.json': b'{"version":1}',
            sd2.FE/'config/standalone/yabasanshiro-pirry/home/.yabasanshiro/test_2.yss': b'saturn',
            sd2.FE/sd2.PSP/'SAVEDATA/TEST/x': b'psp',
            self.user/'Roms/PSP/test.iso': b'test'*500,
        }
        for p, data in self.files.items():
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(data)
        (sd2.FE/'config/frontend/menus.json').write_text('excluded')

    def save(self, mask=0):
        sd2.backup(self.base, mask, self.user)
        return next(self.base.iterdir())

    def test_split_restore_and_delete(self):
        path = self.save(15)
        self.assertTrue((path/'states.tar.gz.0001').exists())
        self.assertNotIn('menus.json', (path/'manifest.json').read_text())
        for p in self.files:
            if p.name != 'VERSION':
                p.write_bytes(b'old')
        sd2.restore(path, self.user)
        for p, data in self.files.items():
            self.assertEqual(p.read_bytes(), data)
        self.assertEqual(next(sd2.FE.glob('.before-*/old/saves/gb/test.srm')).read_bytes(), b'old')
        with patch('sd2.os.path.ismount', return_value=True):
            sd2.main('delete', path.name, '0')
        self.assertFalse(path.exists())

    def test_bad_archive(self):
        path = self.save()
        self.assertNotIn('roms', sd2.verify(path)['groups'])
        (path/'states.tar.gz.0000').write_bytes(b'bad')
        with self.assertRaises(ValueError):
            sd2.restore(path, self.user)
        self.assertFalse(list(sd2.FE.glob('.before-*')))

    def test_unsafe(self):
        self.assertFalse(sd2.allowed('states','states/../../etc/passwd'))
        self.assertFalse(sd2.allowed('frontend','config/system/settings.json'))
        (sd2.FE/'states').symlink_to(self.user)
        with self.assertRaises(ValueError):
            self.save()

    def test_restore_rollback(self):
        path = self.save()
        original = Path.rename
        def fail_states(source, target):
            if 'new' in source.parts and target.suffix == '.yss':
                raise OSError('simulated interrupted write')
            return original(source, target)
        save = sd2.FE/'saves/gb/test.srm'
        save.write_bytes(b'existing')
        with patch.object(Path, 'rename', fail_states), self.assertRaises(OSError):
            sd2.restore(path, self.user)
        self.assertEqual(save.read_bytes(), b'existing')
        for p, data in self.files.items():
            if p != save:
                self.assertEqual(p.read_bytes(), data)

    def test_reject_manifest_traversal_even_with_new_hash(self):
        path = self.save()
        manifest = path/'manifest.json'
        meta = json.loads(manifest.read_text())
        meta['groups']['saves']['files']['saves/../bin/other'] = 1
        manifest.write_text(json.dumps(meta))
        sums = path/'SHA256SUMS'
        sums.write_text(sd2.sha(manifest)+sums.read_text()[64:])
        with self.assertRaises(ValueError):
            sd2.restore(path, self.user)

    def test_no_space(self):
        with patch('sd2.shutil.disk_usage') as usage:
            usage.return_value.free = 0
            with self.assertRaisesRegex(ValueError, 'space'):
                self.save()
        self.assertFalse(list(self.base.iterdir()))


if __name__ == '__main__':
    unittest.main()
