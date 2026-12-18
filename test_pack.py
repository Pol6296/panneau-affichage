"""Contrôle du périmètre de l'archive dans une copie temporaire."""
import shutil,sys,subprocess,tempfile,tarfile,unittest
from pathlib import Path
src=Path(__file__).resolve().parent
class TestPack(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work=Path(tmp.name)
        for f in ('pack.py','payload.list','install.py'):
            shutil.copyfile(src/f,self.work/f)
        shutil.copytree(src/'root',self.work/'root',symlinks=True)
    def pack(self):
        return subprocess.run([sys.executable,'-B','pack.py'],cwd=self.work,capture_output=True)
    def test_allowed(self):
        self.assertEqual(self.pack().returncode,0)
        with tarfile.open(self.work/'files.tar') as arc:
            self.assertEqual(sorted(arc.getnames()),(self.work/'payload.list').read_text().splitlines())
    def test_extra(self):
        (self.work/'root/var/lib/panneau/auth.json').write_text('{}')
        self.assertNotEqual(self.pack().returncode,0)
        self.assertFalse((self.work/'files.tar').exists())
    def test_missing(self):
        (self.work/'root/opt/panneau/app.py').unlink()
        self.assertNotEqual(self.pack().returncode,0)
if __name__=='__main__':unittest.main()
