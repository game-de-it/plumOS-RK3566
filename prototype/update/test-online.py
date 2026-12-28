import hashlib
import io
import json
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

import online


class OnlineUpdate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.engine = Mock(USER_ROOT=root, PLUMOS_ROOT=root,
                           REQUEST_FILE=root/'request', RUNTIME_PENDING=root/'pending')
        self.engine.update_lock.return_value = nullcontext()
        self.folder = root / 'updates'
        self.folder.mkdir()
        self.local = self.folder / 'manual.tar.gz'
        self.local.write_bytes(b'manual')
        self.data = b'package'
        self.name = 'plumos-rk3566-runtime-0.2.7.tar.gz'
        self.release = ('0.2.7', self.name, len(self.data))
        self.manifest = dict(version='0.2.7', source_version='0.2.6', package_type='runtime',
                             files=[], payload_uncompressed_bytes=10)
        self.engine.load_package.return_value = self.manifest, None, None

    def test_selection(self):
        assets = [dict(name=self.name + ext, size=len(self.data), state='uploaded')
                  for ext in ('', '.sha256')]
        rows = [dict(tag_name='v0.2.10'), dict(tag_name='v0.2.7', assets=assets),
                dict(tag_name='v0.2.6', prerelease=True), dict(tag_name='v0.2.5', draft=True)]
        with patch.object(online, 'small', return_value=json.dumps(rows)):
            self.assertEqual(online.next_release('0.2.4'), self.release)
            self.assertIsNone(online.next_release('0.2.10'))
        with patch.object(online, 'small', return_value=json.dumps([dict(tag_name='v0.2.6', assets=[])] + rows)):
            with self.assertRaises(online.Problem):
                online.next_release('0.2.5')

    def run_install(self, data):
        checksum = (hashlib.sha256(self.data).hexdigest() + '  ' + self.name).encode()
        with patch.object(online, 'small', return_value=checksum), \
             patch.object(online, 'fetch', return_value=io.BytesIO(data)), \
             patch.object(online, 'report'):
            online.install(self.engine, '0.2.6', self.release)

    def test_separate_inbox(self):
        self.run_install(self.data)
        path = self.folder / '.online/runtime.tar.gz'
        self.engine.request.assert_called_once_with(path)
        self.assertEqual(path.read_bytes(), self.data)
        self.assertEqual(self.local.read_bytes(), b'manual')

    def reject(self, data):
        with self.assertRaises(online.Problem):
            self.run_install(data)
        self.engine.request.assert_not_called()
        self.assertFalse((self.folder/'.online/download.part').exists())
        self.assertEqual(self.local.read_bytes(), b'manual')

    def test_partial_corrupt_oversize(self):
        for data in (b'pack', b'Package', b'packageX'):
            self.reject(data)
        self.engine.load_package.assert_not_called()

    def test_wrong_source(self):
        self.manifest['source_version'] = '0.2.5'
        self.reject(self.data)

    def test_signature_error(self):
        self.engine.load_package.side_effect = online.Problem('bad signature')
        self.reject(self.data)

    def test_no_space(self):
        with patch.object(online.shutil, 'disk_usage', return_value=Mock(free=1)):
            self.reject(self.data)

    def test_pending(self):
        self.engine.REQUEST_FILE.touch()
        self.reject(self.data)

    def test_insecure_redirect(self):
        with self.assertRaises(online.Problem):
            online.HTTPSRedirect().redirect_request(None, None, 302, '', {}, 'http://example.org')


if __name__ == '__main__':
    unittest.main()
