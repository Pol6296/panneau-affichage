import contextlib, hashlib, html, http.client, io, json, os, re, shutil, stat, subprocess, sys, tarfile, tempfile, time, urllib.request
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ROOT = Path('/var/lib/panneau-app-update')
APP = Path('/opt/panneau')
KEY = Path('/etc/panneau-app-update/trusted.pem')
FILES = ('app.py','app_update.py','history.py','metrics.py','panneau-kiosk.sh','panneau_planning.py','pointer-corner.py','updates.py','static/index.html','static/logo.svg')
SCOPE = b'panneau.release.v1\0'
LIMIT = 128 * 1024 * 1024
API = 'https://api.github.com/repos/Pol6296/panneau-affichage/releases?per_page=30'

def require(ok, msg):
    if not ok: raise ValueError(msg)

def syncdir(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try: os.fsync(fd)
    finally: os.close(fd)

def atomic(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.update-')
    try:
        with os.fdopen(fd, 'wb') as f:
            os.fchmod(f.fileno(), mode); f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(temp, path); syncdir(path.parent)
    finally:
        if os.path.exists(temp): os.unlink(temp)

def write_json(path, value, mode=0o600):
    atomic(path, json.dumps(value, ensure_ascii=False).encode(), mode)

def read_json(path, default):
    return json.loads(path.read_text(encoding='utf8')) if path.exists() else default

def fetch(url, limit):
    require(url.startswith('https://'), 'URL non sécurisée')
    req = urllib.request.Request(url, headers={'User-Agent':'panneau-update','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read(limit + 1)
    require(len(data) <= limit, 'Téléchargement trop volumineux')
    return data

def download():
    releases = json.loads(fetch(API, 1024*1024))
    require(isinstance(releases,list), 'Réponse GitHub invalide')
    required = {'release.json','release.sig','application.tar'}
    releases = [r for r in releases if not r.get('draft') and r.get('published_at') and required <= {a.get('name') for a in r.get('assets',[])}]
    if not releases: return None
    release = releases[0]
    assets = release.get('assets', [])
    result = {}
    for name, limit in [('release.json',32768),('release.sig',64),('application.tar',LIMIT)]:
        found = [a for a in assets if a.get('name') == name]
        require(len(found) == 1, 'Pièce absente ou ambiguë : '+name)
        url = found[0].get('browser_download_url','')
        require(url.startswith('https://github.com/Pol6296/panneau-affichage/releases/download/'), 'Adresse de pièce invalide')
        result[name] = fetch(url, limit)
    return result

def validate(parts, current, now, allow_old=False):
    key = serialization.load_pem_public_key(KEY.read_bytes())
    require(isinstance(key, Ed25519PublicKey), 'Clé Ed25519 requise')
    require(len(parts['release.sig']) == 64, 'Signature invalide')
    key.verify(parts['release.sig'], SCOPE + parts['release.json'])
    m = json.loads(parts['release.json'])
    require(set(m) == {'product','format','platform','version','sequence','minimum','schema','created','expires','notes','size','sha256'}, 'Manifeste invalide')
    require((m['product'],m['format'],m['platform'],m['schema']) == ('panneau',1,'debian13-amd64',1), 'Cible incompatible')
    require(all(type(m[k]) is int for k in ('format','schema','sequence','minimum','created','expires','size')), 'Types invalides')
    require(0 <= m['minimum'] <= current and m['minimum'] < m['sequence'] and (allow_old or current < m['sequence']), 'Version incompatible ou déjà installée')
    require(m['created'] <= now and (m['expires'] == 0 or (m['created'] <= m['expires'] <= m['created'] + 90*86400 and ((allow_old and m['sequence'] <= current) or now < m['expires']))), 'Validité ou horloge incorrecte')
    require(isinstance(m['version'],str) and re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-rc[0-9]+)?',m['version']), 'Version invalide')
    require(isinstance(m['notes'],str) and 0 < len(m['notes']) <= 4000, 'Notes invalides')
    data = parts['application.tar']
    require(0 < m['size'] <= LIMIT and len(data) == m['size'] and hashlib.sha256(data).hexdigest() == m['sha256'], 'Archive non conforme')
    return m

def check_engine(data):
    require(data == (APP/'app_update.py').read_bytes().replace(b'\r\n', b'\n'), 'Migration du moteur requise avant cette version')

def unpack(data):
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:') as tar:
        for member in tar:
            require(member.name in FILES and member.name not in files and member.isfile(), 'Contenu interdit dans le lot')
            require(0 <= member.size <= LIMIT, 'Fichier trop volumineux')
            files[member.name] = tar.extractfile(member).read()
    require(set(files) == set(FILES), 'Lot incomplet')
    # The existing logo may be site-specific; the HTML must receive the same
    # substitutions performed during initial provisioning.
    brand = read_json(Path('/etc/panneau/brand.json'), {})
    color = brand.get('color','')
    require(re.fullmatch(r'#[0-9A-Fa-f]{6}', color) and isinstance(brand.get('name'),str), 'Marque invalide')
    host = Path('/etc/hostname').read_text().strip()
    zone = Path('/etc/panneau/zone').read_text().strip()
    page = files['static/index.html'].decode('utf8')
    page = page.replace('@@HOST@@',html.escape(host)).replace('@@ZONE@@',html.escape(zone)).replace('@@BRAND@@',html.escape(brand['name'])).replace('#0077ba',color).replace('#007dc4',color)
    files['static/index.html'] = page.encode('utf8')
    del files['static/logo.svg']
    check_engine(files['app_update.py'])
    del files['app_update.py']
    return {name:files[name] for name in FILES if name in files}

def validate_state(value):
    require(isinstance(value, dict) and type(value.get('sequence')) is int and value['sequence'] >= 0, 'État anti-rejeu invalide')
    installed = value.get('installed')
    require(installed is None or (isinstance(installed, dict) and installed.get('sequence') == value['sequence'] and type(installed.get('at')) is int and isinstance(installed.get('version'), str)), 'État de version invalide')
    return value

def current_state():
    require((ROOT/'sequence.json').is_file(), 'État anti-rejeu absent : amorçage requis')
    return validate_state(read_json(ROOT/'sequence.json', None))

def current_sequence():
    return current_state()['sequence']

def reconcile_status():
    # The protected anti-replay state is authoritative after an interrupted commit.
    if not (ROOT/'sequence.json').exists(): return
    state = current_state()
    status = read_json(ROOT/'status.json', {})
    if status.get('phase'):
        status['error'] = 'Opération interrompue ; vérifiez la version installée.'
    status.update(installed=state.get('installed'), phase='', checked=0, release=None)
    write_json(ROOT/'status.json', status, 0o644)

def recover():
    journal = ROOT/'transaction.json'
    if not journal.exists(): return
    transaction = read_json(journal, {})
    require(transaction.get('files') == [x for x in FILES if x not in ('static/logo.svg','app_update.py')], 'Transaction invalide')
    previous = validate_state(transaction.get('previous_state'))
    # Restore even if a crash happened between any two replacements.
    for name in transaction['files']:
        source = ROOT/'backup'/name
        require(source.is_file() and not source.is_symlink(), 'Sauvegarde manquante')
        atomic(APP/name, source.read_bytes(), stat.S_IMODE(source.stat().st_mode))
    write_json(ROOT/'sequence.json', previous)
    journal.unlink(); syncdir(ROOT)

def check_http(timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        connection = http.client.HTTPConnection('127.0.0.1', 8089, timeout=min(2, max(0.1, deadline-time.monotonic())))
        try:
            connection.request('GET', '/')
            response = connection.getresponse()
            if response.status == 200: return
        except (OSError, http.client.HTTPException):
            pass
        finally:
            connection.close()
        remaining = deadline - time.monotonic()
        if remaining > 0: time.sleep(min(0.5, remaining))
    raise ValueError('Le service web ne répond pas correctement après redémarrage')

def install(parts, m):
    files = unpack(parts['application.tar'])
    backup = ROOT/'backup'
    if backup.exists(): shutil.rmtree(backup)
    for name in files:
        path = APP/name
        require(path.is_file() and not path.is_symlink() and not path.parent.is_symlink(), 'Fichier installé invalide')
        atomic(backup/name, path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
    write_json(ROOT/'transaction.json', {'files':list(files), 'previous_state':current_state()})
    try:
        subprocess.run(['/usr/bin/systemctl','stop','panneau-web.service'], check=True, timeout=60)
        for name, data in files.items(): atomic(APP/name, data, stat.S_IMODE((backup/name).stat().st_mode))
        subprocess.run(['/usr/bin/systemctl','restart','panneau-web.service'], check=True, timeout=60)
        subprocess.run(['/usr/bin/systemctl','is-active','--quiet','panneau-web.service'], check=True, timeout=15)
        check_http()
        # Recovery restores both files and the previous sequence until the
        # transaction journal has been durably removed.
        write_json(ROOT/'sequence.json', {'sequence':m['sequence'], 'installed':{'at':int(time.time()), 'version':m['version'], 'sequence':m['sequence']}})
        (ROOT/'transaction.json').unlink(); syncdir(ROOT)
    except BaseException:
        recover()
        subprocess.run(['/usr/bin/systemctl','restart','panneau-web.service'], check=False, timeout=60)
        raise

@contextlib.contextmanager
def bootstrap_locks():
    import fcntl
    descriptors = []
    try:
        for path in ('/run/panneau-app-update.lock', '/run/panneau-updates.lock'):
            fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            descriptors.append(fd)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        for fd in reversed(descriptors): os.close(fd)

def local_parts(directory):
    directory = Path(directory)
    require(directory.is_absolute() and '..' not in directory.parts, 'Chemin absolu requis')
    # No writable ancestor or symlink may allow another user to substitute a lot.
    for path in (directory, *directory.parents):
        info = path.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022, 'Répertoire local non protégé')
    result = {}
    dfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for name, limit in [('release.json',32768), ('release.sig',64), ('application.tar',LIMIT)]:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
            try:
                info = os.fstat(fd)
                require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and info.st_size <= limit, 'Pièce locale non protégée')
                with os.fdopen(fd, 'rb', closefd=False) as stream: data = stream.read(limit+1)
                require(len(data) <= limit, 'Pièce locale trop volumineuse')
                result[name] = data
            finally: os.close(fd)
    finally: os.close(dfd)
    return result

def bootstrap(directory):
    require(os.geteuid() == 0, 'Amorçage réservé à root')
    with bootstrap_locks():
        ROOT.mkdir(mode=0o755, parents=True, exist_ok=True)
        status = read_json(ROOT/'status.json', {})
        status.update(phase='Amorçage local', error='', checked=0, release=None)
        write_json(ROOT/'status.json', status, 0o644)
        try:
            require(not (ROOT/'transaction.json').exists(), 'Reprise nécessaire avant toute nouvelle opération')
            parts = local_parts(directory)
            m = validate(parts, current_sequence(), int(time.time()))
            unpack(parts['application.tar'])
            for name, data in parts.items(): atomic(ROOT/'candidate'/name, data)
            status.update(checked=int(time.time()), release={k:m[k] for k in ('version','sequence','notes')})
            write_json(ROOT/'status.json', status, 0o644)
            # Revalidate the staged bytes and anti-replay state, as for online installation.
            staged = {name:(ROOT/'candidate'/name).read_bytes() for name in ('release.json','release.sig','application.tar')}
            m = validate(staged, current_sequence(), int(time.time()))
            install(staged, m)
            status.update(installed=current_state().get('installed'), checked=0, release=None)
        except Exception as exc:
            status.update(error=str(exc) if isinstance(exc, ValueError) else 'Opération impossible ; consulter le journal système.', checked=0, release=None)
            raise
        finally:
            status['phase']=''
            write_json(ROOT/'status.json', status, 0o644)
def main(action):
    ROOT.mkdir(mode=0o755, parents=True, exist_ok=True)
    if action == 'recover': recover(); reconcile_status(); return
    require(action in ('check','install'), 'Action invalide')
    status = read_json(ROOT/'status.json', {})
    status.update(phase='Recherche' if action == 'check' else 'Installation', error='')
    write_json(ROOT/'status.json', status, 0o644)
    try:
        require(not (ROOT/'transaction.json').exists(), 'Reprise nécessaire avant toute nouvelle opération')
        if action == 'check':
            status.update(checked=0, release=None)
            parts = download()
            if parts is not None:
                current = current_sequence()
                m = validate(parts, current, int(time.time()), allow_old=True)
                if m['sequence'] > current:
                    unpack(parts['application.tar'])
                    for name, data in parts.items(): atomic(ROOT/'candidate'/name, data)
                    status['release'] = {k:m[k] for k in ('version','sequence','notes')}
            status['checked'] = int(time.time())
        else:
            require(0 <= int(time.time()) - status.get('checked',0) < 3600 and status.get('release'), 'Recherche expirée ; relancez-la')
            parts = {name:(ROOT/'candidate'/name).read_bytes() for name in ('release.json','release.sig','application.tar')}
            m = validate(parts,current_sequence(),int(time.time()))
            require(status['release'] == {k:m[k] for k in ('version','sequence','notes')}, 'Résultat modifié ; relancez la recherche')
            install(parts,m)
            status.update(installed=current_state().get('installed'), checked=0, release=None)
    except Exception as exc:
        status.update(error=str(exc) if isinstance(exc, ValueError) else 'Opération impossible ; consulter le journal système.', checked=0, release=None)
        print(repr(exc), file=sys.stderr, flush=True)
        raise
    finally:
        if (ROOT/'sequence.json').exists() and not (ROOT/'transaction.json').exists():
            status['installed'] = current_state().get('installed')
        status['phase']=''
        write_json(ROOT/'status.json',status,0o644)

if __name__ == '__main__':
    try:
        if len(sys.argv) == 3 and sys.argv[1] == 'bootstrap': bootstrap(sys.argv[2])
        elif len(sys.argv) == 2: main(sys.argv[1])
        else: raise ValueError('Arguments invalides')
    except Exception as exc:
        print(repr(exc),file=sys.stderr); sys.exit(1)
