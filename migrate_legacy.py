"""Prépare un panneau historique identifié pour l'amorçage applicatif signé.

Le profil d'empreintes est privé et doit être établi par un administrateur à
partir d'une sauvegarde vérifiée. Aucune valeur propre à un site n'est fournie.
"""
import argparse
import base64
import html
import importlib.util
import json
import os
import platform
import re
import stat
import subprocess
import time
from pathlib import Path
_spec=importlib.util.spec_from_file_location('bootstrap_app_update',Path(__file__).with_name('bootstrap_app_update.py'))
b=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)

HEADER = re.compile(r'<header class="top">.*?</header>', re.S)
SITE = re.compile(r'<img\b[^>]*class="km-logo"[^>]*src="data:image/webp;base64,([A-Za-z0-9+/=]+)"[^>]*>\s*<div>([^<]+)<span class="host">([^<]+)</span></div>')

def extract_site(page):
    headers=HEADER.findall(page)
    b.require(len(headers)==1, 'En-tête historique non reconnu')
    matches=SITE.findall(headers[0])
    b.require(len(matches)==1, 'Logo ou marque historiques non reconnus')
    image,name,host=matches[0]
    try: raw=base64.b64decode(image,validate=True)
    except Exception: raise ValueError('Logo invalide')
    b.require(12<=len(raw)<=1024*1024 and raw[:4]==b'RIFF' and raw[8:12]==b'WEBP', 'Logo WebP invalide')
    name,host=html.unescape(name).strip(),html.unescape(host).strip()
    b.require(0<len(name)<=150 and 0<len(host)<=253 and not any(ord(c)<32 for c in name+host), 'Nom invalide')
    logo=('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="58" viewBox="0 0 100 58"><image width="100" height="58" preserveAspectRatio="xMidYMid meet" href="data:image/webp;base64,'+image+'"/></svg>\n').encode()
    return name,host,logo

def same_or_create(path,data,mode):
    if path.exists():
        b.require(b.read_regular(path,2*1024*1024)==data and b.mode_matches(path,mode), 'Fichier existant différent: '+str(path))
    else: b.create_once(path,data,mode)

def migrate(root, lot, key, fingerprint, profile, zone, run):
    root,lot=Path(root),Path(lot)
    b.require(set(profile)=={'app','web','html'} and all(isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v) for v in profile.values()), 'Profil invalide')
    manifest,files=b.verify_lot(lot,key,fingerprint,int(time.time()))
    app=b.no_symlink_path(root,'opt/panneau/app.py'); web=b.no_symlink_path(root,'etc/systemd/system/panneau-web.service')
    state=b.no_symlink_path(root,'var/lib/panneau-legacy-setup'); saved=state/'old-template.html'; marker=state/'profile.json'
    current=b.digest(b.normalized(b.read_regular(app,b.LIMIT)))
    b.require(current in (profile['app'],b.digest(b.normalized(files['app.py']))), 'Application différente du profil')
    b.require(b.digest(b.normalized(b.read_regular(web,65536)))==profile['web'], 'Service différent du profil')
    if saved.exists(): old=b.read_regular(saved,b.LIMIT)
    else:
        b.require(current==profile['app'], 'Modèle historique absent')
        old=b.read_regular(b.no_symlink_path(root,'opt/panneau/static/index.html'),b.LIMIT)
    b.require(b.digest(b.normalized(old))==profile['html'], 'Interface différente du profil')
    name,host,logo=extract_site(old.decode('utf8'))
    actual=b.read_regular(b.no_symlink_path(root,'etc/hostname'),4096).decode().strip()
    b.require(host.casefold()==actual.casefold(), 'Nom de machine incohérent')
    b.require(re.fullmatch(r'[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*',zone) and (root/'usr/share/zoneinfo'/zone).is_file(), 'Fuseau invalide')
    b.no_symlink_path(root,'etc/panneau')
    if not marker.exists():
        for path in ('etc/panneau/zone','etc/panneau/brand.json','opt/panneau/static/logo.svg','etc/panneau-app-update','var/lib/panneau-app-update'):
            b.require(not b.no_symlink_path(root,path).exists(), 'État préalable inattendu: '+path)
    state.mkdir(mode=0o700,parents=True,exist_ok=True)
    same_or_create(marker,json.dumps(profile,sort_keys=True).encode(),0o600)
    same_or_create(saved,old,0o600)
    same_or_create(b.no_symlink_path(root,'etc/panneau/zone'),(zone+'\n').encode(),0o644)
    same_or_create(b.no_symlink_path(root,'etc/panneau/brand.json'),json.dumps({'name':name,'color':'#0077ba'},ensure_ascii=False).encode(),0o644)
    same_or_create(b.no_symlink_path(root,'opt/panneau/static/logo.svg'),logo,0o644)
    same_or_create(b.no_symlink_path(root,'etc/systemd/system/panneau-web.service.d/legacy-nginx.conf'),b'[Unit]\nWants=panneau-nginx.service\n',0o644)
    # The verified profile replaces only baseline hashes; the signed lot and
    # the bootstrap transaction retain their normal checks and recovery.
    old_constants=(b.OLD_APP,b.OLD_WEB,b.OLD_HTML)
    try:
        b.OLD_APP,b.OLD_WEB,b.OLD_HTML=profile['app'],profile['web'],profile['html']
        b.provision(root,lot,key,fingerprint,old,int(time.time()),run,exact_template=True)
    finally: b.OLD_APP,b.OLD_WEB,b.OLD_HTML=old_constants

def system_zone():
    zone=subprocess.check_output(['/usr/bin/timedatectl','show','-p','Timezone','--value'],text=True,timeout=10).strip()
    b.require(re.fullmatch(r'[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*',zone), 'Fuseau système invalide')
    return zone

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lot',type=Path);parser.add_argument('key',type=Path)
    parser.add_argument('fingerprint');parser.add_argument('profile',type=Path)
    args=parser.parse_args()
    b.require(os.geteuid()==0,'Root requis')
    for p in (args.key,args.profile): b.secure_input(p)
    b.secure_input(args.lot,directory=True)
    for n in ('release.json','release.sig','application.tar'):b.secure_input(args.lot/n)
    b.require(platform.machine()=='x86_64', 'Architecture incompatible')
    osrelease=Path('/etc/os-release').read_text()
    b.require(re.search(r'^ID=debian$',osrelease,re.M) and re.search(r'^VERSION_ID="?13"?$',osrelease,re.M), 'Debian 13 requis')
    for path in ('/opt/panneau/app.py','/opt/panneau/static/index.html','/opt/panneau/static/logo.svg',
                 '/etc/panneau','/etc/panneau/zone','/etc/panneau/brand.json','/etc/hostname',
                 '/etc/systemd/system/panneau-web.service','/var/lib/panneau-legacy-setup',
                 '/var/lib/panneau-app-bootstrap','/var/lib/panneau-app-update','/etc/panneau-app-update'):
        b.secure_existing_ancestors(path)
    zone=system_zone()
    zonefile=Path('/usr/share/zoneinfo')/zone
    b.require(zonefile.is_file() and b.digest(zonefile.read_bytes())==b.digest(Path('/etc/localtime').read_bytes()), 'Fuseau système incohérent')
    import fcntl
    fd=os.open('/run/panneau-app-bootstrap.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        migrate(Path('/'),args.lot,b.read_regular(args.key,32768),args.fingerprint,
                json.loads(b.read_regular(args.profile,32768)),zone,
                lambda cmd:subprocess.run(cmd,check=True,timeout=900))
    finally: os.close(fd)

if __name__=='__main__':
    try: main()
    except Exception as exc: raise SystemExit('Migration refusée ou interrompue ('+type(exc).__name__+'): '+str(exc))
