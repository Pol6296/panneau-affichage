import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from build_application_bundle import FILES, build
from release import Ed25519PrivateKey, sign, verify

class TestApplicationBundle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.source = self.base / 'source'
        self.app = self.source / 'root/opt/panneau'
        for name in FILES:
            p = self.app / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(name, encoding='utf8')
        (self.app / 'secret.key').write_text('secret')
        self.lot = self.base / 'lot'
        self.lot.mkdir()
        self.tar = self.lot / 'application.tar'

    def test_allowlist_and_signature(self):
        build(self.source, self.tar)
        with tarfile.open(self.tar) as archive:
            self.assertEqual(archive.getnames(), list(FILES))
            self.assertTrue(all(x.isfile() for x in archive.getmembers()))
            self.assertEqual(archive.extractfile('app.py').read(), b'app.py')
        key = Ed25519PrivateKey.generate()
        sign(self.lot, key, '1.0.0', 2, 1, 'Test', 1000)
        self.assertEqual(verify(self.lot, key.public_key(), 1, 1001)['version'], '1.0.0')

    def test_reproducible_and_no_overwrite(self):
        build(self.source, self.tar)
        other = self.base / 'other.tar'
        build(self.source, other)
        self.assertEqual(self.tar.read_bytes(), other.read_bytes())
        with self.assertRaises(ValueError):
            build(self.source, self.tar)

    def test_crlf_normalized_and_executable_shebang(self):
        (self.app / 'panneau-kiosk.sh').write_bytes(b'#!/bin/sh\r\necho ok\r\n')
        (self.app / 'app.py').write_bytes(b'#!/usr/bin/python3\r\nprint(1)\r\n')
        build(self.source, self.tar)
        with tarfile.open(self.tar) as archive:
            self.assertEqual(archive.extractfile('panneau-kiosk.sh').read(), b'#!/bin/sh\necho ok\n')
            self.assertEqual(archive.extractfile('app.py').read(), b'#!/usr/bin/python3\nprint(1)\n')
            self.assertEqual(archive.getmember('panneau-kiosk.sh').mode, 0o755)
            self.assertEqual(archive.getmember('app.py').mode, 0o755)

    def test_missing_file(self):
        (self.app / 'app.py').unlink()
        with self.assertRaises(ValueError):
            build(self.source, self.tar)
        self.assertFalse(self.tar.exists())

if __name__ == '__main__':
    unittest.main()
