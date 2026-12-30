import json,tempfile,unittest
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from release import sign,verify,validate,Ed25519PrivateKey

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
        with self.assertRaises(ValueError):verify(self.d,self.pub,12,999)
        self.assertEqual(verify(self.d,self.pub,12,1000+10*365*86400)['expires'],0)

    def test_legacy_expiry_is_still_enforced(self):
        manifest=json.loads((self.d/'release.json').read_bytes())
        manifest['expires']=1000+30*86400
        validate(manifest,12,manifest['expires']-1)
        with self.assertRaises(ValueError):validate(manifest,12,manifest['expires'])
        manifest['expires']=1000+91*86400
        with self.assertRaises(ValueError):validate(manifest,12,1001)

    def test_sign_collision_does_not_leave_partial_manifest(self):
        (self.d/'release.json').unlink()
        original = (self.d/'release.sig').read_bytes()
        with self.assertRaises(FileExistsError):
            sign(self.d,Ed25519PrivateKey.generate(),'1.1.0',20,10,'Test',1000)
        self.assertFalse((self.d/'release.json').exists())
        self.assertEqual((self.d/'release.sig').read_bytes(), original)

if __name__=='__main__':unittest.main()
