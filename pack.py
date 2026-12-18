import pathlib,tarfile,io,sys
from pathlib import Path as P
def add(t,file,name):
 b=file.read_bytes().replace(b'\r\n',b'\n')
 if file.suffix=='.py' or 'sbin' in file.parts and b.startswith(b'#!/usr/bin/python3'):compile(b,name,'exec')
 i=tarfile.TarInfo(name);i.mode=0o755 if b.startswith(b'#!') else 0o644;i.size=len(b)
 t.addfile(i,io.BytesIO(b))
with tarfile.open('files.tar','w') as t:
 for f in sorted(P('root').rglob('*')):
  if f.is_file():add(t,f,f.as_posix())
assert not any(k in P('files.tar').read_bytes().lower() for k in (b'192.168.88.',b'srv-supervision',b'dorchies',b'sainghin',b'konica minolta',b'begin private key',b'begin openssh private',b'km.webp'))
compile(P('install.py').read_bytes(),'install.py','exec')
