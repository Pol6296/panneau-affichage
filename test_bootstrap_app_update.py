import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from build_application_bundle import FILES, build
from release import sign
import bootstrap_app_update as b


class TestBootstrap(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name); self.root=self.base/'system'; self.root.mkdir()
        self.old_app=b'old application\n'; self.old_web=b'old service\n'
        self.template=b'@@HOST@@ @@ZONE@@ @@BRAND@@ #0077ba #007dc4\n'
        for name,data in {'opt/panneau/app.py':self.old_app,
                          'etc/systemd/system/panneau-web.service':self.old_web,
                          'etc/hostname':b'host\n','etc/panneau/zone':b'Europe/Paris',
                          'etc/panneau/brand.json':json.dumps({'name':'A & B','color':'#123456'}).encode(),
                          'opt/panneau/static/index.html':b'host Europe/Paris A &amp; B #123456 #123456\n'}.items():
            p=self.root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
        self.source=self.base/'source'; app=self.source/'root/opt/panneau'
        for name in FILES:
            p=app/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(('new '+name).encode())
        self.lot=self.base/'lot'; self.lot.mkdir(); build(self.source,self.lot/'application.tar')
        self.key=Ed25519PrivateKey.generate()
        self.pub=self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
        der=self.key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
        self.fingerprint=b.digest(der); sign(self.lot,self.key,'1.2.3',7,0,'Test',1000)
        for name,value in [('OLD_APP',b.digest(self.old_app)),('OLD_WEB',b.digest(self.old_web)),('OLD_HTML',b.digest(self.template))]:
            p=patch.object(b,name,value); p.start(); self.addCleanup(p.stop)
        self.commands=[]
        if os.name == 'nt':
            p=patch.object(b,'syncdir'); p.start(); self.addCleanup(p.stop)
            p=patch.object(b,'mode_matches',return_value=True)
            p.start(); self.addCleanup(p.stop)
            def create(path,data,mode):
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('xb') as f: f.write(data)
            p=patch.object(b,'create_once',side_effect=create)
            p.start(); self.addCleanup(p.stop)

    def run_provision(self):
        b.provision(self.root,self.lot,self.pub,self.fingerprint,self.template,1001,self.commands.append)

    def test_prepares_and_delegates_without_touching_data(self):
        data=self.root/'var/lib/panneau/data.json'; data.parent.mkdir(parents=True); data.write_text('keep')
        self.run_provision()
        self.assertEqual(data.read_text(),'keep')
        self.assertEqual((self.root/'opt/panneau/app.py').read_bytes(),self.old_app)
        self.assertEqual(json.loads((self.root/'var/lib/panneau-app-update/sequence.json').read_text()),{'sequence':0})
        nginx=self.root/'etc/systemd/system/panneau-web.service.d/panneau-nginx-restart.conf'
        self.assertEqual(nginx.read_bytes(),b'[Unit]\nWants=panneau-nginx.service\n')
        self.assertEqual(self.commands[-1][3],'bootstrap')
        self.assertIn('panneau-app-update-recovery.service',self.commands[-2])

    def test_refuses_unrecognized_interface_and_existing_state(self):
        (self.root/'opt/panneau/static/index.html').write_text('custom')
        with self.assertRaises(ValueError): self.run_provision()
        self.assertFalse((self.root/'var/lib/panneau-app-bootstrap/plan.json').exists())
        (self.root/'opt/panneau/static/index.html').write_bytes(b'host Europe/Paris A &amp; B #123456 #123456\n')
        (self.root/'var/lib/panneau-app-update').mkdir(parents=True)
        with self.assertRaises(ValueError): self.run_provision()

    def test_exact_legacy_template_remains_unchanged(self):
        page=b'legacy #0077ba #007dc4\n'
        self.template=page
        (self.root/'opt/panneau/static/index.html').write_bytes(page)
        with patch.object(b,'OLD_HTML',b.digest(page)):
            b.provision(self.root,self.lot,self.pub,self.fingerprint,page,1001,self.commands.append,exact_template=True)
        self.assertEqual((self.root/'opt/panneau/static/index.html').read_bytes(),page)

    def test_wrong_key_fingerprint_and_tampered_archive(self):
        with self.assertRaises(ValueError): b.provision(self.root,self.lot,self.pub,'0'*64,self.template,1001,self.commands.append)
        (self.lot/'application.tar').write_bytes(b'tampered')
        with self.assertRaises(ValueError): self.run_provision()

    def test_resume_partial_without_resetting_sequence(self):
        calls=[]
        def fail(cmd): calls.append(cmd); raise RuntimeError('interrupted')
        with self.assertRaises(RuntimeError): b.provision(self.root,self.lot,self.pub,self.fingerprint,self.template,1001,fail)
        seq=self.root/'var/lib/panneau-app-update/sequence.json'
        seq.write_text('{"sequence":5}')
        with self.assertRaises(ValueError): self.run_provision()
        self.assertEqual(json.loads(seq.read_text())['sequence'],5)

    def test_refuses_preexisting_key_even_if_equal(self):
        p=self.root/'etc/panneau-app-update/trusted.pem'; p.parent.mkdir(parents=True); p.write_bytes(self.pub)
        with self.assertRaises(ValueError): self.run_provision()
        self.assertEqual(p.read_bytes(),self.pub)

    def test_missing_initialized_sequence_never_resets(self):
        self.run_provision()
        seq=self.root/'var/lib/panneau-app-update/sequence.json'
        seq.unlink()
        with self.assertRaisesRegex(ValueError,'Séquence perdue'): self.run_provision()
        self.assertFalse(seq.exists())

    def test_interrupted_provision_resumes_and_delegates(self):
        original=b.create_once
        count=0
        def interrupted(path,data,mode):
            nonlocal count
            count+=1
            if count==3: raise RuntimeError('coupure simulée')
            return original(path,data,mode)
        with patch.object(b,'create_once',side_effect=interrupted):
            with self.assertRaises(RuntimeError): self.run_provision()
        self.run_provision()
        self.assertEqual(self.commands[-1][3],'bootstrap')

    def test_pending_transaction_triggers_recovery_before_bootstrap(self):
        self.run_provision()
        self.commands.clear()
        journal=self.root/'var/lib/panneau-app-update/transaction.json'
        journal.write_text('{}')
        self.run_provision()
        self.assertEqual(self.commands[1][1:3],['restart','panneau-app-update-recovery.service'])
        self.assertEqual(self.commands[-1][3],'bootstrap')

    def test_interruption_between_sequence_and_witness_resumes(self):
        original=b.create_once
        def interrupted(path,data,mode):
            if path.name=='sequence-initialized': raise RuntimeError('coupure simulée')
            return original(path,data,mode)
        with patch.object(b,'create_once',side_effect=interrupted):
            with self.assertRaises(RuntimeError): self.run_provision()
        seq=self.root/'var/lib/panneau-app-update/sequence.json'
        self.assertEqual(json.loads(seq.read_text())['sequence'],0)
        self.run_provision()
        self.assertEqual(self.commands[-1][3],'bootstrap')

if __name__=='__main__': unittest.main()
