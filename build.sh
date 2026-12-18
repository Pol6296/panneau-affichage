#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
test "$(id -u)" != 0 || { echo 'Utiliser un compte sans privilèges dans la VM.'; exit 1; }
image=debian-live-13.8.0-amd64-standard.iso
if ! test -f "$image"; then
 for base in https://cdimage.debian.org/debian-cd/current-live/amd64/iso-hybrid https://cdimage.debian.org/mirror/cdimage/archive/13.8.0-live/amd64/iso-hybrid; do
  if curl -fLSs "$base/$image" -o "$image.part"; then mv "$image.part" "$image";break;fi
 done
fi
echo "ad6ecd351993f03a5863f73f0cf5a06a43c230a5fa73d6823fe6d11c8dd2eeb6df43da5153a01c6fa1c4356c5c77a22910a81c8d2e47987df5a20138fd31ebcf  $image" | sha512sum -c
python3 - <<'PY'
import json,concurrent.futures,hashlib,subprocess
from pathlib import Path
folder=Path('debs');folder.mkdir(exist_ok=True)
lock=json.load(open('packages.lock.json'))
def fetch(d):
 path=folder/(d['Package']+'.deb')
 if not path.exists():
  subprocess.run(['curl','-fsSL','--retry','3','-o',str(path),'https://deb.debian.org/debian/'+d['Filename']],check=True)
 if hashlib.sha256(path.read_bytes()).hexdigest()!=d['SHA256']:raise SystemExit('Empreinte invalide '+str(path))
with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(fetch,lock))
assert {p.name for p in folder.iterdir()}=={i['Package']+'.deb' for i in lock}
PY
python3 pack.py
version=$(cat VERSION)
dest=panneau-$version-amd64.iso
test ! -e "$dest"
work=$(mktemp -d)
cp -r debs hook install.py files.tar assemble.sh "$work/"
base=$PWD
(cd "$work"; bash assemble.sh "$base/$image" "$base/$dest")
sha256sum "$dest" > "$dest.sha256"
