"""Signature hors ligne et validation d'un lot applicatif. Ne déploie aucun fichier."""
import argparse, datetime as dt, getpass, hashlib, json, re, sys
from pathlib import Path
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

SCOPE = b'panneau.release.v1\0'
def require(ok, message):
    if not ok:
        raise ValueError(message)

def inspect_payload(folder):
    payload = folder / 'application.tar'
    require(payload.is_file() and not payload.is_symlink(), 'Archive absente ou lien')
    size = payload.stat().st_size
    require(0 < size <= 128*1024*1024, 'Taille invalide')
    with payload.open('rb') as f:
        return size, hashlib.file_digest(f,'sha256').hexdigest()

def validate(m, current, now):
    require(set(m) == {'product','format','platform','version','sequence','minimum',
                       'schema','created','expires','notes','size','sha256'}, 'Champs inconnus ou absents')
    require((m['product'],m['format'],m['platform'],m['schema']) ==
            ('panneau',1,'debian13-amd64',1), 'Cible ou schéma incompatible')
    require(all(type(m[k]) is int for k in ('format','schema','sequence','minimum','created','expires','size')), 'Type incorrect')
    require(0 <= m['minimum'] <= current < m['sequence'], 'Version de départ incompatible ou rejeu')
    # 0 denotes an indefinitely valid release. Legacy releases retain their
    # signed expiry and maximum 90-day validity; they are not extended.
    require(0 <= m['created'] <= now and
            (m['expires'] == 0 or now < m['expires'] <= m['created']+90*86400),
            'Horloge ou validité incorrecte')
    require(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-rc[0-9]+)?',m['version']), 'Version incorrecte')
    require(isinstance(m['notes'],str) and 0 < len(m['notes']) <= 4000, 'Notes incorrectes')

def sign(folder, private, version, sequence, minimum, notes, now):
    require(isinstance(private,Ed25519PrivateKey),'Clé privée Ed25519 requise')
    size,sha = inspect_payload(folder)
    m = dict(product='panneau',format=1,platform='debian13-amd64',schema=1,
             version=version,sequence=sequence,minimum=minimum,notes=notes,
             created=now,expires=0,size=size,sha256=sha)
    validate(m,minimum,now)
    data = json.dumps(m,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    require(len(data)<=32768,'Manifeste trop long')
    sig = private.sign(SCOPE+data)
    created = []
    try:
        for name,value in [('release.json',data),('release.sig',sig)]:
            path = folder / name
            with path.open('xb') as f:
                created.append(path)
                f.write(value)
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise

def verify(folder, public, current, now):
    require(isinstance(public,Ed25519PublicKey),'Clé publique Ed25519 requise')
    def read(name,limit):
        p=folder/name
        require(p.is_file() and not p.is_symlink() and p.stat().st_size<=limit,'Pièce invalide')
        return p.read_bytes()
    data=read('release.json',32768)
    public.verify(read('release.sig',64), SCOPE+data)
    m=json.loads(data)
    validate(m,current,now)
    require(inspect_payload(folder)==(m['size'],m['sha256']), 'Archive non conforme')
    return m

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('key',type=Path)
    tasks=parser.add_subparsers(dest='task',required=True)
    s=tasks.add_parser('sign')
    s.add_argument('version')
    s.add_argument('sequence',type=int)
    s.add_argument('minimum',type=int)
    s.add_argument('notes',type=Path)
    tasks.add_parser('verify').add_argument('current',type=int)
    a=parser.parse_args()
    require(not a.key.resolve().is_relative_to(a.folder.resolve()), 'Conserver les clés hors du lot')
    now=int(dt.datetime.now(dt.timezone.utc).timestamp())
    if a.task=='sign':
        private=ser.load_pem_private_key(a.key.read_bytes(),getpass.getpass('Phrase de déchiffrement > ').encode())
        sign(a.folder,private,a.version,a.sequence,a.minimum,a.notes.read_text(encoding='utf8').strip(),now)
    else:
        pub=ser.load_pem_public_key(a.key.read_bytes())
        m=verify(a.folder,pub,a.current,now)
        print(json.dumps(m,sort_keys=True))
if __name__=='__main__':
    try:main()
    except Exception as exc:
        sys.exit('Lot refusé ou opération impossible ('+type(exc).__name__+')')
