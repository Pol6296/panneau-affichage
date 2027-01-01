import tempfile
import unittest
from pathlib import Path
from cryptography.exceptions import InvalidTag

from tools.content_backup import backup, restore


class ContentBackupTest(unittest.TestCase):
    def test_round_trip_and_reject_tampering(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            source = root / 'source'
            (source / 'medias').mkdir(parents=True)
            (source / 'auth.json').write_bytes(b'fake credentials')
            (source / 'state.json').write_bytes(b'{"items":[]}')
            (source / 'medias' / 'demo.png').write_bytes(b'Synthetic test media')
            archive = root / 'backup.enc'
            password = 'a synthetic passphrase'
            backup(source, archive, password)
            output = root / 'restored'
            restore(archive, output, password)
            self.assertEqual((output / 'auth.json').read_bytes(), b'fake credentials')
            self.assertEqual((output / 'medias' / 'demo.png').read_bytes(), b'Synthetic test media')
            with self.assertRaises(ValueError):
                restore(archive, output, password)
            target = root / 'invalid'
            raw = bytearray(archive.read_bytes())
            raw[-1] ^= 1
            archive.write_bytes(raw)
            with self.assertRaises(InvalidTag):
                restore(archive, target, password)
            self.assertFalse(target.exists())
