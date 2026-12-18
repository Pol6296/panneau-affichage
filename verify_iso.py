"""Audit hors ligne d'une image finale avec xorriso dans une VM sans privilèges."""
import hashlib,io,json,subprocess,sys,tarfile,tempfile
from pathlib import Path as P
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
iso=P(sys.argv[1]).resolve()
if digest(iso)!=P(str(iso)+'.sha256').read_text().split()[0]:raise SystemExit('Empreinte ISO incohérente')
base=P(__file__).resolve().parent
with tempfile.TemporaryDirectory() as work:
 dest=P(work)
 args=['xorriso','-osirrox','on','-indev',str(iso),'-report_el_torito','plain']
 for n in ('panel','live/config-hooks/panel','boot/grub/grub.cfg','isolinux/isolinux.cfg'):
  args+=['-extract','/'+n,str(dest/n.replace('/','_'))]
 report=subprocess.check_output(args,text=True)
 assert 'UEFI' in report and 'BIOS' in report,report
 for n in ('boot_grub_grub.cfg','isolinux_isolinux.cfg'):
  assert 'hooks=file:///run/live/medium/live/config-hooks/panel' in (dest/n).read_text()
 assert digest(dest/'live_config-hooks_panel')==digest(base/'hook')
 folder=dest/'panel'
 assert digest(folder/'install.py')==digest(base/'install.py')
 for line in (folder/'SHA256SUMS').read_text().splitlines():
  value,path=line.split()
  assert (folder/path).resolve().is_relative_to(folder)
  assert digest(folder/path)==value,path
 lock=json.loads((base/'packages.lock.json').read_text())
 assert {p.name:digest(p) for p in (folder/'debs').iterdir()}=={d['Package']+'.deb':d['SHA256'] for d in lock}
 with tarfile.open(folder/'files.tar') as arc:
  expected={p.relative_to(base).as_posix() for p in (base/'root').rglob('*') if p.is_file()}
  assert set(arc.getnames())==expected
  for m in arc:
   assert m.isfile() and m.uid==m.gid==0
   data=arc.extractfile(m).read()
   assert data==(base/m.name).read_bytes().replace(b'\r\n',b'\n'),m.name
   assert not any(token in data for token in [b'BEGIN PRIVATE KEY',b'BEGIN OPENSSH PRIVATE KEY',b'BEGIN RSA PRIVATE KEY',b'BEGIN EC PRIVATE KEY',b'BEGIN CERTIFICATE-----\nMI'])
print('Contrôles structurels réussis. Vérifier séparément la provenance et les signatures.')
