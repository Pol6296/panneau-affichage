import pathlib,tarfile,io,sys
from pathlib import Path as P
def add(t,file,name):
 b=file.read_bytes().replace(b'\r\n',b'\n')
 if file.suffix=='.py' or 'sbin' in file.parts and b.startswith(b'#!/usr/bin/python3'):compile(b,name,'exec')
 i=tarfile.TarInfo(name);i.mode=0o755 if b.startswith(b'#!') else 0o644;i.size=len(b)
 t.addfile(i,io.BytesIO(b))
if not __debug__:raise SystemExit('Les contrôles Python doivent être actifs')
paths=list(P('root').rglob('*'))
if P('root').is_symlink() or any(p.is_symlink() or not (p.is_dir() or p.is_file()) for p in paths):
 raise SystemExit('Liens ou fichiers spéciaux interdits')
expected=P('payload.list').read_text(encoding='utf8').splitlines()
if sorted(p.as_posix() for p in paths if p.is_file())!=expected:
 raise SystemExit('Liste des fichiers applicatifs différente de payload.list')
with tarfile.open('files.tar','w') as t:
 for f in sorted(P('root').rglob('*')):
  if f.is_file():add(t,f,f.as_posix())
assert not any(k in P('files.tar').read_bytes().lower() for k in (b'192.168.88.',b'srv-supervision',b'dorchies',b'sainghin',b'konica minolta',b'begin private key',b'begin openssh private',b'km.webp'))
compile(P('install.py').read_bytes(),'install.py','exec')
