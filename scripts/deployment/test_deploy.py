import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import deploy as d


class Activation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.original = b"""import sys
from pathlib import Path
home = Path('/home/Dcomforter')
sys.path.insert(0, str(home / 'kitchen-release' / 'secondproject'))
application = None
"""
        self.files = {d.WSGI: self.original}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as package:
            package.writestr('manage.py', 'pass')
        self.package = buf.getvalue()
        self.broken = None
        def write(path, data):
            self.files[path] = data
            if path.startswith(d.ROOT):
                (self.root / Path(path).name).write_bytes(data)

        mocks = patch.multiple(d, ORIGINAL=d.digest(self.original), read=self.files.get,
                               write=write, remove=self.files.pop, health=lambda revision: None,
                               reload_and_verify=self.reload)
        mocks.start()
        self.addCleanup(mocks.stop)

    def reload(self, revision):
        if revision is None:
            self.assertEqual(self.files[d.WSGI], self.original)
            return
        loader = self.files[d.WSGI].replace(d.ROOT.rstrip('/').encode(), str(self.root).encode())
        with patch.object(sys, 'path', sys.path.copy()):
            exec(loader, {})
            self.assertEqual(sys.path[0], str(self.root / revision))
        if revision == self.broken:
            raise RuntimeError('unhealthy')

    def test_first_failure(self):
        self.broken = 'a' * 40
        with self.assertRaisesRegex(RuntimeError, 'unhealthy'):
            d.deploy(self.package, self.broken)
        self.assertNotIn(d.ACTIVE, self.files)
        self.assertEqual(self.files[d.WSGI], self.original)

    def test_upgrade_rollback_and_retention(self):
        for letter in 'abc':
            d.deploy(self.package, letter * 40)
        self.assertFalse((self.root / ('a' * 40)).exists())
        self.assertTrue((self.root / ('b' * 40)).is_dir())
        self.broken = 'd' * 40
        with self.assertRaisesRegex(RuntimeError, 'unhealthy'):
            d.deploy(self.package, self.broken)
        self.assertEqual(json.loads(self.files[d.ACTIVE])['revision'], 'c' * 40)
        self.assertEqual(self.files[d.BACKUP], self.original)
        self.assertFalse(any(path.endswith('.zip') for path in self.files))

    def test_drift(self):
        d.deploy(self.package, 'a' * 40)
        self.files[d.WSGI] += b'# changed'
        with self.assertRaisesRegex(RuntimeError, 'drift'):
            d.deploy(self.package, 'b' * 40)
