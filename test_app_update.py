import contextlib, importlib.util, io, json, tarfile, tempfile, time, unittest
from pathlib import Path
from unittest import mock
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from build_application_bundle import build, FILES
from release import sign

spec=importlib.util.spec_from_file_location('app_update',Path('root/opt/panneau/app_update.py'))
u=importlib.util.module_from_spec(spec); spec.loader.exec_module(u)

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); source=self.root/'src'; app=source/'root/opt/panneau'
        for name in FILES:
            p=app/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(name)
        self.lot=self.root/'lot'; self.lot.mkdir(); build(source,self.lot/'application.tar')
        key=Ed25519PrivateKey.generate(); self.private=key; self.now=int(time.time())
        sign(self.lot,key,'1.2.3',2,0,'Notes',self.now)
        self.key=self.root/'key'; self.key.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
        self.parts={name:(self.lot/name).read_bytes() for name in ('release.json','release.sig','application.tar')}
        self.patch=mock.patch.object(u,'KEY',self.key); self.patch.start(); self.addCleanup(self.patch.stop)
    def test_signature_digest_replay_expiry(self):
        self.assertEqual(u.validate(self.parts,0,self.now)['sequence'],2)
        with self.assertRaises(ValueError): u.validate(self.parts,2,self.now)
        self.assertEqual(u.validate(self.parts,2,self.now+31*86400,allow_old=True)['sequence'],2)
        self.assertEqual(u.validate(self.parts,0,self.now+365*86400)['sequence'],2)
        old=dict(self.parts); manifest=json.loads(old['release.json']); manifest['expires']=self.now+30*86400
        old['release.json']=json.dumps(manifest).encode(); old['release.sig']=self.private.sign(u.SCOPE+old['release.json'])
        with self.assertRaises(ValueError): u.validate(old,0,self.now+31*86400)
        broken=dict(self.parts); broken['application.tar'] += b'x'
        with self.assertRaises(ValueError): u.validate(broken,0,self.now)
        broken=dict(self.parts); broken['release.json'] += b' '
        with self.assertRaises(Exception): u.validate(broken,0,self.now)
    def test_archive_rejects_traversal_and_duplicates(self):
        for names in [list(FILES)+['../escape'],list(FILES)+[FILES[0]]]:
            buffer=io.BytesIO()
            with tarfile.open(fileobj=buffer,mode='w') as tar:
                for name in names:
                    info=tarfile.TarInfo(name); info.size=1; tar.addfile(info,io.BytesIO(b'x'))
            with self.assertRaises(ValueError): u.unpack(buffer.getvalue())
    def test_discovery_skips_incomplete_release_and_supports_rc(self):
        rows=[{'draft':False,'published_at':'2026-01-03','assets':[]}, {'draft':False,'prerelease':True,'published_at':'2026-01-02','assets':[{'name':n,'browser_download_url':'https://github.com/Pol6296/panneau-affichage/releases/download/v1/'+n} for n in self.parts]}]
        with mock.patch.object(u,'fetch',side_effect=[json.dumps(rows).encode(),b'm',b's',b't']):
            self.assertEqual(u.download(),{'release.json':b'm','release.sig':b's','application.tar':b't'})
        with mock.patch.object(u,'fetch',return_value=b'[]'): self.assertIsNone(u.download())
    def test_engine_must_match_installed(self):
        app=self.root/'app'; app.mkdir(); (app/'app_update.py').write_bytes(b'moteur\n')
        with mock.patch.object(u,'APP',app):
            u.check_engine(b'moteur\n')
            with self.assertRaises(ValueError): u.check_engine(b'nouveau moteur\n')
    def test_bootstrap_rejects_non_root_and_relative_path(self):
        with mock.patch.object(u.os,'geteuid',return_value=1000,create=True), mock.patch.object(u,'bootstrap_locks') as locks:
            with self.assertRaises(ValueError): u.bootstrap('/protected/lot')
            locks.assert_not_called()
        with self.assertRaises(ValueError): u.local_parts('relative/lot')
    def test_bootstrap_verifies_signature_before_install(self):
        root=self.root/'state'; root.mkdir(); (root/'sequence.json').write_text('{"sequence":0}')
        def write(path,data,mode=0o600):
            path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(data)
        def execute(parts):
            with mock.patch.object(u,'ROOT',root), mock.patch.object(u.os,'geteuid',return_value=0,create=True), mock.patch.object(u,'bootstrap_locks',return_value=contextlib.nullcontext()), mock.patch.object(u,'local_parts',return_value=parts), mock.patch.object(u,'atomic',side_effect=write), mock.patch.object(u,'unpack'), mock.patch.object(u,'install',side_effect=lambda parts,m: write(root/'sequence.json',json.dumps({'sequence':m['sequence'],'installed':{'sequence':m['sequence'],'version':m['version'],'at':1}}).encode())) as install:
                try: u.bootstrap('/protected/lot')
                except Exception as exc: return install,exc
                return install,None
        install,error=execute(self.parts)
        self.assertIsNone(error); install.assert_called_once()
        status=json.loads((root/'status.json').read_text(encoding='utf8'))
        self.assertEqual(status['installed']['sequence'],2); self.assertIsNone(status['release'])
        broken=dict(self.parts); broken['release.sig']=b'x'*64
        install,error=execute(broken)
        self.assertIsNotNone(error); install.assert_not_called()
        status=json.loads((root/'status.json').read_text(encoding='utf8'))
        self.assertIsNone(status['release']); self.assertTrue(status['error'])
        (root/'sequence.json').write_text('{"sequence":2}')
        install,error=execute(self.parts)
        self.assertIsNotNone(error); install.assert_not_called()
    def test_missing_sequence_is_not_bootstrapped(self):
        with mock.patch.object(u,'ROOT',self.root):
            with self.assertRaises(ValueError): u.current_sequence()
            self.assertFalse((self.root/'sequence.json').exists())
    def test_http_retries_and_times_out(self):
        conn=mock.MagicMock(); conn.getresponse.side_effect=[mock.Mock(status=503), mock.Mock(status=200)]
        with mock.patch.object(u.http.client,'HTTPConnection',return_value=conn), mock.patch.object(u.time,'sleep'):
            u.check_http()
        self.assertEqual(conn.request.call_count,2)
        conn.getresponse.side_effect=OSError('unavailable')
        with mock.patch.object(u.http.client,'HTTPConnection',return_value=conn), mock.patch.object(u.time,'monotonic',side_effect=[0,0,0,21,21]), mock.patch.object(u.time,'sleep'):
            with self.assertRaises(ValueError): u.check_http()
    def test_http_failure_rolls_back(self):
        root=self.root/'state'; app=self.root/'app'; root.mkdir(); app.mkdir(); (app/'app.py').write_bytes(b'old')
        def write(path,data,mode=0o600):
            path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(data)
        with mock.patch.object(u,'ROOT',root), mock.patch.object(u,'APP',app), mock.patch.object(u,'unpack',return_value={'app.py':b'new'}), mock.patch.object(u,'atomic',side_effect=write), mock.patch.object(u,'write_json'), mock.patch.object(u,'syncdir'), mock.patch.object(u.subprocess,'run'), mock.patch.object(u,'check_http',side_effect=ValueError('échec')), mock.patch.object(u,'current_state',return_value={'sequence':0}), mock.patch.object(u,'recover') as recovery:
            with self.assertRaises(ValueError): u.install({'application.tar':b''},{'sequence':1})
        recovery.assert_called_once()
        self.assertFalse((root/'sequence.json').exists())
    def test_reconcile_after_commit_before_status_write(self):
        root=self.root/'state'; root.mkdir()
        (root/'sequence.json').write_text(json.dumps({'sequence':4,'installed':{'sequence':4,'version':'1.4.0','at':10}}))
        (root/'status.json').write_text(json.dumps({'installed':{'sequence':3,'version':'1.3.0','at':5},'phase':'Installation','checked':10,'release':{'sequence':4}}))
        def write(path,data,mode=0o600): path.write_bytes(data)
        with mock.patch.object(u,'ROOT',root), mock.patch.object(u,'atomic',side_effect=write): u.reconcile_status()
        status=json.loads((root/'status.json').read_text(encoding='utf8'))
        self.assertEqual(status['installed']['version'],'1.4.0')
        self.assertEqual(status['phase'],''); self.assertEqual(status['checked'],0)
        self.assertIsNone(status['release']); self.assertTrue(status['error'])
    def test_reconcile_without_state_does_not_create_one(self):
        with mock.patch.object(u,'ROOT',self.root): u.reconcile_status()
        self.assertFalse((self.root/'sequence.json').exists())
    def test_recovery_can_resume_after_interruption(self):
        root=self.root/'state'; app=self.root/'app'; root.mkdir(); app.mkdir()
        names=[x for x in FILES if x not in ('static/logo.svg','app_update.py')]
        for name in names:
            for base,data in ((app,b'new'),(root/'backup',b'old')):
                p=base/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
        (root/'transaction.json').write_text(json.dumps({'files':names,'previous_state':{'sequence':3,'installed':{'sequence':3,'version':'0.3.0','at':1}}}))
        (root/'sequence.json').write_text(json.dumps({'sequence':4}))
        count=[0]
        def write(path,data,mode=0o600):
            count[0]+=1
            if count[0]==3: raise OSError('coupure simulée')
            path.write_bytes(data)
        with mock.patch.object(u,'ROOT',root), mock.patch.object(u,'APP',app), mock.patch.object(u,'syncdir'), mock.patch.object(u,'atomic',side_effect=write):
            with self.assertRaises(OSError): u.recover()
            self.assertTrue((root/'transaction.json').exists())
            u.recover()
        self.assertEqual(json.loads((root/'sequence.json').read_text())['installed']['version'],'0.3.0')
        self.assertTrue(all((app/name).read_bytes()==b'old' for name in names))
        self.assertFalse((root/'transaction.json').exists())
    def test_interrupted_transaction_restores_files(self):
        root=self.root/'state'; app=self.root/'app'; root.mkdir(); app.mkdir()
        names=[x for x in FILES if x not in ('static/logo.svg','app_update.py')]
        for name in names:
            p=app/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b'new')
            p=root/'backup'/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b'old')
        (root/'transaction.json').write_text(json.dumps({'files':names,'previous_state':{'sequence':3,'installed':{'sequence':3,'version':'0.3.0','at':1}}}))
        (root/'sequence.json').write_text(json.dumps({'sequence':4}))
        (root/'status.json').write_text(json.dumps({'phase':'Installation','installed':{'version':'1.4.0'}}))
        modes={}
        def restore(path,data,mode=0o600):
            if path.is_relative_to(app): modes[path.relative_to(app).as_posix()]=mode
            path.write_bytes(data)
        with mock.patch.object(u,'ROOT',root), mock.patch.object(u,'APP',app), mock.patch.object(u,'syncdir'), mock.patch.object(u,'atomic',side_effect=restore): u.main('recover')
        for name in names: self.assertEqual(modes[name], (root/'backup'/name).stat().st_mode & 0o7777)
        self.assertTrue(all((app/name).read_bytes()==b'old' for name in names))
        self.assertFalse((root/'transaction.json').exists())
        self.assertEqual(json.loads((root/'sequence.json').read_text())['installed']['version'],'0.3.0')
        self.assertEqual(json.loads((root/'status.json').read_text(encoding='utf8'))['installed']['version'],'0.3.0')

if __name__=='__main__': unittest.main()
