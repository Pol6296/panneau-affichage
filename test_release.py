import tempfile,unittest
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from release import sign,verify,Ed25519PrivateKey

class TestRelease(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)
        k=Ed25519PrivateKey.generate()
        self.pub=k.public_key()
        (self.d/'application.tar').write_bytes(b'test-pack')
        sign(self.d,k,'1.1.0',20,10,'Version de test',1000)

    def test_valid(self):
        self.assertEqual(verify(self.d,self.pub,12,1001)['version'],'1.1.0')

    def test_payload(self):
        (self.d/'application.tar').write_bytes(b'test-pacK')
        with self.assertRaises(ValueError):verify(self.d,self.pub,12,1001)

    def test_signature(self):
        with self.assertRaises(InvalidSignature):verify(self.d,Ed25519PrivateKey.generate().public_key(),12,1001)
        p=self.d/'release.json'
        p.write_bytes(p.read_bytes()+b' ')
        with self.assertRaises(InvalidSignature):verify(self.d,self.pub,12,1001)

    def test_replay(self):
        for current in (0,9,20,21):
            with self.assertRaises(ValueError):verify(self.d,self.pub,current,1001)

    def test_time(self):
        for now in (999,1000+30*86400):
            with self.assertRaises(ValueError):verify(self.d,self.pub,12,now)

if __name__=='__main__':unittest.main()
