"""Amorce un panneau rc3 avec un lot signé, depuis une source authentifiée.

À exécuter uniquement sur le panneau cible, en root, après validation sur VM.
La clé et son empreinte SHA-256 DER doivent venir de canaux indépendants.
"""
import argparse
import hashlib
import html
import io
import json
import os
import platform
import re
import stat
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

OLD_APP = '27379202542dbdca0ef408e35773f8e636bde51578600be0b2078a8cf24ed2e0'
OLD_WEB = 'dd1565fddd8fb745a21ec7d9245d650e9badb539c786a79f4c15fefd02cef09e'
OLD_HTML = 'd1d630f565be656479a7d1dfee28bc93f9306e401ee40a2097dddaf7d3568db4'
FILES = ('app.py','app_update.py','history.py','metrics.py','panneau-kiosk.sh','panneau_planning.py','pointer-corner.py','updates.py','static/index.html','static/logo.svg')
LIMIT = 128 * 1024 * 1024
RECOVERY = b'''[Unit]\nDescription=Reprise d'une mise a jour applicative interrompue\nBefore=panneau-web.service\n[Service]\nType=oneshot\nRemainAfterExit=yes\nStateDirectory=panneau-app-update\nStateDirectoryMode=0755\nExecStart=/usr/bin/flock -n /run/panneau-app-update.lock /usr/bin/python3 -I /opt/panneau/app_update.py recover\n[Install]\nWantedBy=multi-user.target\n'''
UPDATE = b'''[Unit]\nDescription=Affichage - mise a jour applicative\nAfter=network-online.target\n[Service]\nType=oneshot\nTimeoutStartSec=900\nStateDirectory=panneau-app-update\nStateDirectoryMode=0755\nExecStart=/usr/bin/flock -n /run/panneau-app-update.lock /usr/bin/flock -n /run/panneau-updates.lock /usr/bin/python3 -I /opt/panneau/app_update.py %i\n'''
SUDOERS = b'panneau ALL=(root) NOPASSWD: /usr/bin/systemctl start --no-block panneau-app-update@check.service, /usr/bin/systemctl start --no-block panneau-app-update@install.service\n'
DROPIN = b'[Unit]\nRequires=panneau-app-update-recovery.service\nAfter=panneau-app-update-recovery.service\n'
NGINX_RESTART = b'[Unit]\nWants=panneau-nginx.service\n'


def require(ok, message):
    if not ok: raise ValueError(message)


def digest(data): return hashlib.sha256(data).hexdigest()


def normalized(data): return data.replace(b'\r\n', b'\n')


def mode_matches(path, mode): return stat.S_IMODE(path.stat().st_mode) == mode


def secure_input(path, directory=False):
    path = Path(path)
    require(path.is_absolute(), 'Chemin absolu requis')
    for component in (path, *path.parents):
        st = component.lstat()
        require(not stat.S_ISLNK(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022,
                'Chemin non protégé: '+str(component))
    require(path.is_dir() if directory else path.is_file(), 'Type de fichier invalide')


def secure_existing_ancestors(path):
    for component in (Path(path), *Path(path).parents):
        if not component.exists() and not component.is_symlink(): continue
        st=component.lstat()
        require(not stat.S_ISLNK(st.st_mode) and st.st_uid==0 and not st.st_mode & 0o022,
                'Chemin système non protégé: '+str(component))


def read_regular(path, limit):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= limit, 'Fichier absent ou invalide: '+str(path))
    return path.read_bytes()


def verify_lot(lot, key_data, fingerprint, now):
    key = serialization.load_pem_public_key(key_data)
    require(isinstance(key, Ed25519PublicKey), 'Clé Ed25519 requise')
    der = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    require(re.fullmatch('[0-9a-f]{64}', fingerprint) and digest(der) == fingerprint, 'Empreinte de clé incorrecte')
    data = read_regular(lot/'release.json', 32768)
    signature = read_regular(lot/'release.sig', 64)
    archive = read_regular(lot/'application.tar', LIMIT)
    require(len(signature)==64, 'Signature invalide')
    key.verify(signature, b'panneau.release.v1\0'+data)
    m = json.loads(data)
    require(isinstance(m,dict) and set(m)=={'product','format','platform','version','sequence','minimum','schema','created','expires','notes','size','sha256'}, 'Manifeste invalide')
    require((m['product'],m['format'],m['platform'],m['schema'])==('panneau',1,'debian13-amd64',1), 'Cible invalide')
    require(all(type(m[k]) is int for k in ('format','schema','sequence','minimum','created','expires','size')), 'Types invalides')
    require(m['minimum']==0 and m['sequence']>0, 'Lot incompatible avec rc3')
    require(0<=m['created']<=now and (m['expires']==0 or now<m['expires']<=m['created']+90*86400), 'Validité incorrecte')
    require(isinstance(m['version'],str) and re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-rc[0-9]+)?',m['version']), 'Version invalide')
    require(isinstance(m['notes'],str) and 0<len(m['notes'])<=4000 and m['size']==len(archive)>0 and digest(archive)==m['sha256'], 'Archive invalide')
    found = {}
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:') as tar:
        for item in tar:
            require(item.name in FILES and item.name not in found and item.isfile() and item.size<=LIMIT, 'Archive interdite')
            found[item.name]=tar.extractfile(item).read()
    require(set(found)==set(FILES), 'Archive incomplete')
    return m, found


def no_symlink_path(root, relative):
    p = root
    for part in Path(relative).parts:
        p = p / part
        require(not p.is_symlink(), 'Lien interdit: '+str(p))
    return p


def syncdir(path):
    fd=os.open(path, os.O_RDONLY | getattr(os,'O_DIRECTORY',0))
    try: os.fsync(fd)
    finally: os.close(fd)


def create_once(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.bootstrap-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),mode); f.write(data); f.flush(); os.fsync(f.fileno())
        os.link(tmp,path)
        syncdir(path.parent)
    finally:
        os.unlink(tmp)


def provision(root, lot, key_data, fingerprint, old_template, now, run, exact_template=False):
    """Prépare un système rc3 ; root et run sont injectables pour les tests."""
    root,lot=Path(root),Path(lot)
    m, files = verify_lot(lot,key_data,fingerprint,now)
    old_app=no_symlink_path(root,'opt/panneau/app.py')
    web=no_symlink_path(root,'etc/systemd/system/panneau-web.service')
    require(digest(normalized(read_regular(web,65536)))==OLD_WEB, 'Service rc3 non reconnu')
    require(digest(normalized(old_template))==OLD_HTML, 'Modèle rc3 non reconnu')
    marker=no_symlink_path(root,'var/lib/panneau-app-bootstrap/plan.json')
    sequence=no_symlink_path(root,'var/lib/panneau-app-update/sequence.json')
    targets={
      'opt/panneau/app_update.py':(files['app_update.py'],0o644),
      'etc/panneau-app-update/trusted.pem':(key_data,0o644),
      'etc/systemd/system/panneau-app-update-recovery.service':(RECOVERY,0o644),
      'etc/systemd/system/panneau-app-update@.service':(UPDATE,0o644),
      'etc/sudoers.d/panneau-app-update':(SUDOERS,0o440),
      'etc/systemd/system/panneau-web.service.d/panneau-app-update.conf':(DROPIN,0o644),
      'etc/systemd/system/panneau-web.service.d/panneau-nginx-restart.conf':(NGINX_RESTART,0o644),
    }
    paths={name:no_symlink_path(root,name) for name in targets}
    plan={'archive':m['sha256'],'key':fingerprint,'targets':{name:digest(v[0]) for name,v in targets.items()}}
    if marker.exists():
        require(json.loads(read_regular(marker,32768))==plan, 'Amorçage différent déjà commencé')
        app_hash=digest(normalized(read_regular(old_app,LIMIT)))
        require(app_hash in (OLD_APP,digest(normalized(files['app.py']))), 'Application inconnue')
    else:
        require(digest(normalized(read_regular(old_app,LIMIT)))==OLD_APP, 'Application rc3 non reconnue')
        require(not no_symlink_path(root,'var/lib/panneau-app-update').exists()
                and not no_symlink_path(root,'etc/panneau-app-update').exists()
                and not any(p.exists() for p in paths.values()), 'Canal ou état existant')
        # Only overwrite a page identical to the initially provisioned template.
        brand=json.loads(read_regular(no_symlink_path(root,'etc/panneau/brand.json'),32768))
        require(isinstance(brand.get('name'),str) and re.fullmatch(r'#[0-9A-Fa-f]{6}',brand.get('color','')), 'Marque invalide')
        host=read_regular(no_symlink_path(root,'etc/hostname'),4096).decode().strip()
        zone=read_regular(no_symlink_path(root,'etc/panneau/zone'),4096).decode().strip()
        page=old_template.decode('utf8')
        if not exact_template:
            page=page.replace('@@HOST@@',host).replace('@@ZONE@@',zone).replace('@@BRAND@@',html.escape(brand['name'])).replace('#0077ba',brand['color']).replace('#007dc4',brand['color'])
        require(normalized(read_regular(no_symlink_path(root,'opt/panneau/static/index.html'),LIMIT))==normalized(page.encode()), 'Interface personnalisée non reconnue')
        create_once(marker,json.dumps(plan,sort_keys=True).encode(),0o600)
    # The marker makes partial provisioning resumable; never replace existing state.
    for name,(data,mode) in targets.items():
        p=paths[name]
        if p.exists():
            require(read_regular(p,LIMIT)==data and mode_matches(p,mode), 'Fichier existant différent: '+name)
        else: create_once(p,data,mode)
    witness=no_symlink_path(root,'var/lib/panneau-app-bootstrap/sequence-initialized')
    if sequence.exists():
        state=json.loads(read_regular(sequence,32768))
        require(type(state.get('sequence')) is int and state['sequence']>=0, 'Séquence invalide')
        if not witness.exists():
            require(state['sequence']==0, 'Séquence non initialisée incohérente')
            create_once(witness,b'initialized\n',0o600)
    else:
        require(not witness.exists(), 'Séquence perdue : intervention requise')
        create_once(sequence,b'{"sequence":0}',0o600)
        create_once(witness,b'initialized\n',0o600)
    run(['/usr/bin/systemctl','daemon-reload'])
    if no_symlink_path(root,'var/lib/panneau-app-update/transaction.json').exists():
        run(['/usr/bin/systemctl','restart','panneau-app-update-recovery.service'])
        run(['/usr/bin/systemctl','start','panneau-web.service'])
    else:
        run(['/usr/bin/systemctl','start','panneau-app-update-recovery.service'])
    current=json.loads(read_regular(sequence,32768))['sequence']
    if current == m['sequence']:
        require(digest(normalized(read_regular(old_app,LIMIT)))==digest(normalized(files['app.py'])), 'État installé incohérent')
        status=read_regular(no_symlink_path(root,'var/lib/panneau-app-update/status.json'),32768)
        installed=json.loads(status).get('installed',{})
        require(installed.get('sequence')==current and installed.get('version')==m['version'],
                'Installation terminée mais statut interrompu : contrôle manuel requis')
        return
    require(current==0, 'Séquence existante incompatible')
    run(['/usr/bin/python3','-I','/opt/panneau/app_update.py','bootstrap',str(lot.resolve())])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lot',type=Path); p.add_argument('key',type=Path)
    p.add_argument('key_sha256',help='empreinte SHA-256 de la clé publique DER, vérifiée indépendamment')
    p.add_argument('old_template',type=Path,help='modèle index.html rc3 original')
    a=p.parse_args()
    require(os.geteuid()==0 and platform.machine()=='x86_64', 'Root et amd64 requis')
    osrelease=Path('/etc/os-release').read_text()
    require(re.search(r'^ID=debian$',osrelease,re.M) and re.search(r'^VERSION_ID="?13"?$',osrelease,re.M), 'Debian 13 requis')
    for path in (a.key,a.old_template): secure_input(path)
    secure_input(a.lot, directory=True)
    for name in ('release.json','release.sig','application.tar'): secure_input(a.lot/name)
    for name in ('/opt/panneau/app.py','/opt/panneau/static/index.html',
                 '/etc/panneau/brand.json','/etc/panneau/zone','/etc/hostname',
                 '/etc/systemd/system/panneau-web.service','/etc/sudoers.d/panneau-app-update',
                 '/etc/systemd/system/panneau-web.service.d/panneau-app-update.conf',
                 '/etc/systemd/system/panneau-web.service.d/panneau-nginx-restart.conf',
                 '/etc/systemd/system/panneau-app-update@.service',
                 '/etc/systemd/system/panneau-app-update-recovery.service',
                 '/etc/panneau-app-update/trusted.pem','/opt/panneau/app_update.py',
                 '/var/lib/panneau-app-update/sequence.json','/var/lib/panneau-app-bootstrap/plan.json'):
        secure_existing_ancestors(name)
    import fcntl
    with open('/run/panneau-app-bootstrap.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        provision(Path('/'),a.lot,read_regular(a.key,32768),a.key_sha256,read_regular(a.old_template,LIMIT),int(time.time()),lambda cmd: subprocess.run(cmd,check=True,timeout=900))


if __name__=='__main__':
    try: main()
    except Exception as exc:
        raise SystemExit('Amorçage refusé ou interrompu ('+type(exc).__name__+'): '+str(exc))
