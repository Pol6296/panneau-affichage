import base64, unittest, tempfile, json
from pathlib import Path
from unittest.mock import patch
import migrate_legacy as m

class SiteTests(unittest.TestCase):
    def test_extracts_only_valid_embedded_logo_and_brand(self):
        data=b'RIFF'+(4).to_bytes(4,'little')+b'WEBP'
        img=base64.b64encode(data).decode()
        page=f'<header class="top"><div class="brand"><img class="km-logo" src="data:image/webp;base64,{img}"><div>A &amp; B<span class="host">host</span></div></div></header>'
        brand,host,logo=m.extract_site(page)
        self.assertEqual((brand,host),('A & B','host'))
        self.assertIn(img,logo.decode())
    def test_rejects_non_webp_logo(self):
        data=base64.b64encode(b'not an image').decode()
        page=f'<header class="top"><div class="brand"><img class="km-logo" src="data:image/webp;base64,{data}"><div>A<span class="host">host</span></div></div></header>'
        with self.assertRaises(ValueError): m.extract_site(page)

class TimezoneTests(unittest.TestCase):
    def test_reads_timezone_without_etc_timezone_file(self):
        with patch.object(m.subprocess,'check_output',return_value='Europe/Paris\n') as cmd:
            self.assertEqual(m.system_zone(),'Europe/Paris')
            self.assertEqual(cmd.call_count,1)

class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        raw=b'RIFF'+(4).to_bytes(4,'little')+b'WEBP'; image=base64.b64encode(raw).decode()
        self.page=f'<header class="top"><div class="brand"><img class="km-logo" src="data:image/webp;base64,{image}"><div>A &amp; B<span class="host">host</span></div></div></header>'.encode()
        self.old=b'old app'; self.web=b'old service'
        for name,data in {'opt/panneau/app.py':self.old,'opt/panneau/static/index.html':self.page,'etc/systemd/system/panneau-web.service':self.web,'etc/hostname':b'host','usr/share/zoneinfo/Europe/Paris':b'tz','var/lib/panneau/auth.json':b'unchanged'}.items():
            p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        self.profile={'app':m.b.digest(self.old),'web':m.b.digest(self.web),'html':m.b.digest(self.page)}
        self.lot=self.root/'lot';self.lot.mkdir()
        p=patch.object(m.b,'verify_lot',return_value=({'sequence':2},{'app.py':b'new app'}));p.start();self.addCleanup(p.stop)
        p=patch.object(m.b,'provision');self.provision=p.start();self.addCleanup(p.stop)
        if __import__('os').name=='nt':
            p=patch.object(m.b,'syncdir');p.start();self.addCleanup(p.stop)
            p=patch.object(m.b,'mode_matches',return_value=True);p.start();self.addCleanup(p.stop)
            def create(path,data,mode):
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('xb') as f:f.write(data)
            p=patch.object(m.b,'create_once',side_effect=create);p.start();self.addCleanup(p.stop)
    def call(self):
        return m.migrate(self.root,self.lot,b'key','0'*64,self.profile,'Europe/Paris',lambda cmd:None)
    def test_prepares_site_without_modifying_auth_and_is_repeatable(self):
        self.call();self.call()
        self.assertEqual((self.root/'var/lib/panneau/auth.json').read_bytes(),b'unchanged')
        self.assertEqual(json.loads((self.root/'etc/panneau/brand.json').read_text())['name'],'A & B')
        self.assertTrue((self.root/'opt/panneau/static/logo.svg').is_file())
        self.assertIn('Wants=panneau-nginx.service',(self.root/'etc/systemd/system/panneau-web.service.d/legacy-nginx.conf').read_text())
        self.assertEqual(self.provision.call_count,2)
    def test_interruption_before_bootstrap_is_repeatable(self):
        self.provision.side_effect=RuntimeError('interrupted')
        with self.assertRaises(RuntimeError): self.call()
        self.assertEqual((self.root/'opt/panneau/app.py').read_bytes(),self.old)
        self.provision.side_effect=None
        self.call()
        self.assertEqual((self.root/'var/lib/panneau/auth.json').read_bytes(),b'unchanged')

    def test_refuses_changed_application_before_writing(self):
        (self.root/'opt/panneau/app.py').write_bytes(b'changed')
        with self.assertRaises(ValueError):self.call()
        self.assertFalse((self.root/'etc/panneau/brand.json').exists())

if __name__=='__main__': unittest.main()
