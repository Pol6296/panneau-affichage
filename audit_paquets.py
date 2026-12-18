"""Inventaire à exécuter sur une installation de laboratoire, jamais sur une machine client."""
import csv,hashlib,subprocess,re
from pathlib import Path
lines=subprocess.check_output(['dpkg-query','-W','-f','${db:Status-Status}\\t${Package}\\t${Version}\\t${Architecture}\\t${source:Package}\\t${source:Version}\\n'],text=True)
with Path('paquets-installation.csv').open('x',encoding='utf-8-sig',newline='') as f:
 out=csv.writer(f,delimiter=';')
 out.writerow(['Paquet','Version','Architecture','Source','Version source','Empreinte de la notice','Mentions License à examiner'])
 for line in lines.splitlines():
  state,n,v,arch,src,sv=line.split('\t')
  if state!='installed':continue
  p=Path('/usr/share/doc')/n/'copyright'
  data=p.read_bytes() if p.is_file() else b''
  labels=sorted(set(re.findall(r'^License:\s*([^\n]+)',data.decode(errors='replace'),re.M)))
  out.writerow([n,v,arch,src,sv,hashlib.sha256(data).hexdigest() if data else 'ABSENTE',' | '.join(labels) or 'Lecture manuelle'])
