import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from build_application_bundle import FILES, build
from release import Ed25519PrivateKey, sign, verify
from prepare_application_release import prepare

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

    def test_prepare_signed_release_and_refuse_overwrite(self):
        target = self.base / 'prepared'
        key = Ed25519PrivateKey.generate()
        prepare(self.source, target, key, '1.2.3', 4, 2, 'Notes', 1000)
        self.assertEqual({p.name for p in target.iterdir()},
                         {'application.tar', 'release.json', 'release.sig'})
        self.assertEqual(verify(target, key.public_key(), 2, 1001)['sequence'], 4)
        original = (target / 'release.json').read_bytes()
        with self.assertRaises(ValueError):
            prepare(self.source, target, key, '1.2.3', 5, 2, 'Notes', 1000)
        self.assertEqual((target / 'release.json').read_bytes(), original)

    def test_failed_prepare_leaves_no_release(self):
        target = self.base / 'prepared'
        with self.assertRaises(ValueError):
            prepare(self.source, target, Ed25519PrivateKey.generate(),
                    'invalid', 4, 2, 'Notes', 1000)
        self.assertFalse(target.exists())
        self.assertFalse(list(self.base.glob('.panneau-lot-*')))

if __name__ == '__main__':
    unittest.main()
