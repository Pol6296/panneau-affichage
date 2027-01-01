#!/usr/bin/python3
"""Local display control. Configuration and media live outside the code directory."""
import hmac
import copy
import datetime
import json
import os
import secrets
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import uuid
from functools import wraps
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, session
from werkzeug.security import check_password_hash, generate_password_hash
import websocket
import metrics
import history
from panneau_planning import Planner, ZONE, minute

ROOT = Path(os.environ.get('PANNEAU_DATA', '/var/lib/panneau'))
ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
MEDIA = ROOT / 'medias'
MEDIA.mkdir(mode=0o700, exist_ok=True)
STATE = ROOT / 'state.json'
AUTH = ROOT / 'auth.json'
OPERATOR = ROOT / 'operator.json'
OPERATOR_ROUTES = {
    'get_session', 'logout', 'get_state', 'upload', 'media_import_start',
    'media_import_chunk', 'media_preview', 'settings', 'edit_item',
    'remove_item', 'get_planning',
}
PLANNER = Planner(ROOT)
LOCK = threading.RLock()
GRAFANA_RANGES = ('default','5m','15m','30m','1h','3h','6h','12h','24h','2d','7d','30d')
GRAFANA_THEMES = ('default','light','dark')
WEBSITE_ZOOMS = (50, 67, 75, 80, 90, 100, 110, 125, 150, 175, 200)
KIOSK_TABS = {}
KIOSK_VISIBLE = None
DISPLAY_ERROR = None
REMOTE_UNTIL = 0
REMOTE_TERMINAL = None
MAX_UPLOAD = 1024 * 1024 * 1024
MAX_MEDIA = 64 * 1024**3
CHUNK_SIZE = 8 * 1024**2
DISK_RESERVE = 2 * 1024**3
ALLOWED = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.mp4', '.webm'}
DEFAULT = {'items': [], 'mode': 'single', 'selected': '', 'seconds': 30, 'loop': True, 'finish_videos': True, 'video_sound': False, 'generation': 0}

app = Flask(__name__, static_folder='static', static_url_path='/static')
app.config.update(MAX_CONTENT_LENGTH=MAX_UPLOAD, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_SECURE=True)
app.secret_key = bytes.fromhex(json.loads(AUTH.read_text())['session_key'])

@app.after_request
def secure_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    return response

def load():
    with LOCK:
        state = json.loads(STATE.read_text()) if STATE.exists() else copy.deepcopy(DEFAULT)
        state.setdefault('finish_videos', True)
        state.setdefault('video_sound', False)
        return state

def save(state):
    with LOCK:
        state['generation'] = int(state.get('generation', 0)) + 1
        tmp = STATE.with_suffix('.tmp')
        tmp.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
        os.chmod(tmp, 0o600)
        os.replace(tmp, STATE)

def protected(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('authenticated'):
            abort(401)
        if session.get('role') == 'operator':
            operator = read_operator()
            if not operator or operator.get('revision') != session.get('operator_revision'):
                session.clear()
                abort(401)
            if fn.__name__ not in OPERATOR_ROUTES:
                abort(403)
        if request.method not in ('GET', 'HEAD'):
            if not hmac.compare_digest(request.headers.get('X-CSRF-Token', ''), session.get('csrf', '!')):
                abort(403)
        return fn(*args, **kwargs)
    return wrapper


def read_operator():
    try:
        operator = json.loads(OPERATOR.read_text(encoding='utf-8'))
        if all(isinstance(operator.get(k), str) and operator[k] for k in ('account', 'revision', 'password_hash')):
            return operator
    except (OSError, ValueError, AttributeError):
        pass
    return None

def valid_url(value):
    try:
        u = urllib.parse.urlsplit(value)
        if u.scheme not in ('http', 'https') or not u.hostname or u.username or u.password:
            return False
        if any(k.lower() in {'token', 'apikey', 'api_key', 'password', 'access_token', 'auth', 'secret', 'session', 'jwt', 'authorization', 'client_secret', 'access_key'} for k, _ in urllib.parse.parse_qsl(u.query)):
            return False
        return not any(ord(ch) < 32 for ch in value) and len(value) <= 2048
    except ValueError:
        return False

@app.get('/')
def index():
    return send_file('static/index.html')

@app.post('/api/login')
def login():
    data = request.get_json(silent=True) or {}
    auth = json.loads(AUTH.read_text())
    operator = read_operator()
    role = 'admin'
    if operator and data.get('account') == operator['account'] and data.get('account') != auth.get('account'):
        auth = operator
        role = 'operator'
    account_ok = 'account' not in auth or (isinstance(auth['account'], str) and bool(auth['account']) and data.get('account') == auth['account'])
    if not check_password_hash(auth['password_hash'], str(data.get('password', ''))) or not account_ok:
        time.sleep(1)
        return jsonify(error='Identifiant ou mot de passe incorrect.'), 401
    session.clear()
    session['authenticated'] = True
    session['role'] = role
    if role == 'operator':
        session['operator_revision'] = operator['revision']
    session['csrf'] = secrets.token_urlsafe(32)
    return jsonify(csrf=session['csrf'], role=role)

@app.get('/api/session')
@protected
def get_session():
    return jsonify(csrf=session['csrf'], role=session.get('role', 'admin'))

@app.post('/api/logout')
@protected
def logout():
    session.clear()
    return jsonify(ok=True)

@app.post('/api/password')
@protected
def change_password():
    data = request.get_json(silent=True) or {}
    auth = json.loads(AUTH.read_text())
    password = str(data.get('new', ''))
    if not check_password_hash(auth['password_hash'], str(data.get('current', ''))):
        return jsonify(error='Mot de passe actuel incorrect.'), 403
    if len(password) < 12 or len(password) > 256:
        return jsonify(error='Le nouveau mot de passe doit comporter entre 12 et 256 caractères.'), 400
    auth['password_hash'] = generate_password_hash(password)
    auth['session_key'] = secrets.token_hex(32)
    tmp = AUTH.with_suffix('.tmp')
    tmp.write_text(json.dumps(auth), encoding='utf-8')
    os.chmod(tmp, 0o600)
    os.replace(tmp, AUTH)
    session.clear()
    app.secret_key = bytes.fromhex(auth['session_key'])
    return jsonify(ok=True)

def screen_connector(drm=Path('/sys/class/drm')):
    known = False
    for path in drm.glob('card*-*/status'):
        try:
            status = path.read_text().strip()
        except OSError:
            continue
        if status == 'connected':
            return status
        known |= status == 'disconnected'
    return 'disconnected' if known else 'unknown'


@app.get('/api/state')
@protected
def get_state():
    s = load()
    stat = shutil.disk_usage(ROOT)
    s['free_bytes'] = stat.free
    s['display_error'] = DISPLAY_ERROR
    for item in s['items']:
        if item['kind'] in ('image', 'video'):
            try:
                item['bytes'] = (MEDIA / item['file']).stat().st_size
            except OSError:
                item['bytes'] = None
    s['max_upload_bytes'] = MAX_UPLOAD
    s['screen_connector'] = screen_connector()
    s['screen_signal'] = 'unknown'
    s['screen_override'] = PLANNER.override_status()
    try:
        auth = (ROOT / 'xauthority-path').read_text().strip()
        env = {'DISPLAY': ':0', 'XAUTHORITY': auth, 'PATH': '/usr/bin:/bin'}
        result = subprocess.run(['/usr/bin/xset', '-q'], env=env, check=True, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3).stdout
        if 'Monitor is On' in result:
            s['screen_signal'] = 'on'
        elif 'Monitor is Off' in result:
            s['screen_signal'] = 'off'
    except (OSError, subprocess.SubprocessError):
        pass
    s['vpn'] = {'configured': False, 'active': False, 'auto': False, 'routed': False}
    if session.get('role') == 'operator':
        return jsonify(s)
    try:
        result = subprocess.run(['sudo', '-n', '/usr/local/sbin/panneau-vpn', 'status'], check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5)
        s['vpn'] = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        s['vpn_error'] = 'État du VPN indisponible.'
    return jsonify(s)

@app.get('/api/metrics')
@protected
def get_metrics():
    try:
        return jsonify(metrics.read())
    except (OSError, ValueError, IndexError):
        return jsonify(error='Mesures indisponibles.'), 503

@app.get('/api/history')
@protected
def get_history():
    try:
        return jsonify(history.query(int(request.args.get('period','300'))))
    except (ValueError, OSError):
        return jsonify(error='Historique indisponible ou période invalide.'),400

@app.post('/api/vpn/import')
@protected
def vpn_import():
    config = request.files.get('profile')
    if not config or not config.filename.lower().endswith('.ovpn'):
        return jsonify(error='Sélectionnez un fichier .ovpn.'), 400
    try:
        raw=config.stream.read(1024*1024+1)
        if len(raw)>1024*1024: raise ValueError('Fichier .ovpn trop volumineux.')
        profile=raw.decode('utf-8-sig')
        files={}
        for item in request.files.getlist('files'):
            name=item.filename or ''
            if not name or name in files: raise ValueError('Noms de fichiers associés invalides ou en double.')
            raw_file=item.stream.read(1024*1024+1)
            if len(raw_file)>1024*1024: raise ValueError('Fichier associé trop volumineux.')
            files[name]=raw_file.decode('utf-8-sig')
        routes=[x.strip() for x in request.form.get('routes','').replace(',', '\n').splitlines() if x.strip()]
        payload={'profile':profile,'files':files,'username':request.form.get('username',''),
                 'password':request.form.get('password',''),'routes':routes,'auto':request.form.get('auto')=='on'}
        result=subprocess.run(['sudo','-n','/usr/local/sbin/panneau-vpn','import'],input=json.dumps(payload),
                              text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        if result.returncode:
            return jsonify(error=result.stderr.strip()[:240] or 'Import VPN refusé.'),400
        return jsonify(ok=True, message=result.stdout.strip())
    except (UnicodeError, ValueError) as error:
        return jsonify(error=str(error)[:240]),400
    except (OSError, subprocess.SubprocessError):
        return jsonify(error='Import VPN indisponible.'),503

@app.post('/api/vpn/<action>')
@protected
def vpn_action(action):
    if action not in ('connect','disconnect','auto-on','auto-off'): abort(404)
    try:
        result=subprocess.run(['sudo','-n','/usr/local/sbin/panneau-vpn',action],text=True,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        if result.returncode:
            return jsonify(error=result.stderr.strip()[:240] or 'Action VPN refusée.'),400
        return jsonify(ok=True,message=result.stdout.strip())
    except (OSError,subprocess.SubprocessError):
        return jsonify(error='Service VPN indisponible.'),503

@app.get('/api/vpn/profiles')
@protected
def vpn_profiles():
    try:
        r=subprocess.run(['sudo','-n','/usr/local/sbin/panneau-vpn','profiles'],capture_output=True,text=True,timeout=10,check=True)
        return jsonify(profiles=json.loads(r.stdout))
    except (OSError,ValueError,subprocess.SubprocessError):
        return jsonify(error='Liste des profils indisponible.'),503

@app.post('/api/vpn/profile/<action>')
@protected
def vpn_profile(action):
    if action not in ('save-profile','select-profile','change-password'): abort(404)
    try:
        payload=request.get_json(silent=True) or {}
        r=subprocess.run(['sudo','-n','/usr/local/sbin/panneau-vpn',action],input=json.dumps(payload),capture_output=True,text=True,timeout=30)
        if r.returncode: return jsonify(error=r.stderr.strip()[:240] or 'Opération impossible.'),400
        return jsonify(ok=True)
    except (OSError,subprocess.SubprocessError):
        return jsonify(error='Opération VPN indisponible.'),503

@app.post('/api/vpn/profile/edit')
@protected
def vpn_edit():
    try:
        profile=request.files.get('profile')
        payload={'id':request.form.get('id',''),'name':request.form.get('name',''),
                 'routes':[r.strip() for r in request.form.get('routes','').replace(',', '\n').splitlines() if r.strip()],
                 'username':request.form.get('username',''),'password':request.form.get('password',''),
                 'auto':request.form.get('auto')=='on','files':{}}
        if profile and profile.filename:
            if not profile.filename.lower().endswith('.ovpn'): raise ValueError('Sélectionnez un fichier .ovpn.')
            raw=profile.stream.read(1024*1024+1)
            if len(raw)>1024*1024: raise ValueError('Fichier .ovpn trop volumineux.')
            payload['profile']=raw.decode('utf-8-sig')
        for item in request.files.getlist('files'):
            if not item.filename: continue
            if item.filename in payload['files']: raise ValueError('Noms de fichiers en double.')
            raw=item.stream.read(1024*1024+1)
            if len(raw)>1024*1024: raise ValueError('Fichier associé trop volumineux.')
            payload['files'][item.filename]=raw.decode('utf-8-sig')
        encoded=json.dumps(payload)
        if len(encoded.encode())>4*1024*1024: raise ValueError('Profil trop volumineux.')
        result=subprocess.run(['sudo','-n','/usr/local/sbin/panneau-vpn','edit-profile'],input=encoded,text=True,capture_output=True,timeout=30)
        if result.returncode: return jsonify(error=result.stderr.strip()[:240] or 'Modification refusée.'),400
        return jsonify(ok=True,message=result.stdout.strip())
    except UnicodeError:
        return jsonify(error='Les fichiers doivent utiliser un format texte UTF-8.'),400
    except ValueError as e:
        return jsonify(error=str(e)[:240]),400
    except (OSError,subprocess.SubprocessError):
        return jsonify(error='Modification VPN indisponible.'),503

@app.get('/api/console/auth')
@protected
def console_auth():
    return '',204

@app.get('/api/console/status')
@protected
def console_status():
    return jsonify(paused=max(0,int(REMOTE_UNTIL-time.monotonic())),available=Path('/run/panneau-remote/proxy.sock').exists())

@app.post('/api/console/<action>')
@protected
def console_action(action):
    global REMOTE_UNTIL, REMOTE_TERMINAL
    if action=='resume':
        REMOTE_UNTIL=0
        return jsonify(ok=True)
    if action not in ('pause','terminal'): abort(404)
    REMOTE_UNTIL=time.monotonic()+900
    if action=='terminal':
        try:
            auth=(ROOT/'xauthority-path').read_text().strip()
            env=dict(os.environ,DISPLAY=':0',XAUTHORITY=auth,HOME=str(ROOT),TERM='xterm')
            if REMOTE_TERMINAL is None or REMOTE_TERMINAL.poll() is not None:
                REMOTE_TERMINAL=subprocess.Popen(['/usr/bin/xterm','-title','Console locale','-geometry','105x28+40+40'],env=env,cwd=ROOT,
                    stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except OSError:
            return jsonify(error='Terminal indisponible.'),503
    return jsonify(ok=True)

@app.post('/api/items')
@protected
def create_item():
    data = request.get_json(silent=True) or {}
    name = str(data.get('name', '')).strip()[:100]
    url = str(data.get('url', '')).strip()
    if not name or not valid_url(url):
        return jsonify(error='Nom ou adresse invalide. Les identifiants dans les URL ne sont pas acceptés.'), 400
    kind = data.get('kind', 'grafana')
    if kind not in ('grafana', 'website'):
        return jsonify(error='Type de contenu invalide.'), 400
    zoom = data.get('zoom', 100)
    if kind == 'website' and (type(zoom) is not int or zoom not in WEBSITE_ZOOMS):
        return jsonify(error='Zoom du site invalide.'), 400
    theme = data.get('theme', 'default')
    if theme not in GRAFANA_THEMES:
        return jsonify(error='Thème Grafana invalide.'), 400
    with LOCK:
        state = load()
        item = {'id': uuid.uuid4().hex, 'kind': kind, 'name': name, 'url': url, 'enabled': True, 'theme': theme}
        if kind == 'website': item['zoom'] = zoom
        parsed = urllib.parse.urlsplit(url)
        if kind == 'website' and parsed.hostname == 'www.msn.com' and urllib.parse.unquote(parsed.path).startswith('/fr-fr/meteo/previsions/in-'):
            item['crop'] = 'msn_weather'
        state['items'].append(item)
        save(state)
    return jsonify(ok=True)

@app.post('/api/items/<ident>/edit')
@protected
def edit_item(ident):
    data = request.get_json(silent=True) or {}
    name = data.get('name')
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 160:
        return jsonify(error='Nom invalide.'), 400
    with LOCK:
        state = load()
        item = next((i for i in state['items'] if i['id'] == ident), None)
        if item is None:
            abort(404)
        if session.get('role') == 'operator' and item['kind'] not in ('image', 'video'):
            abort(403)
        if item['kind'] == 'grafana':
            url = data.get('url')
            refresh = data.get('refresh', item.get('refresh', 'default'))
            if not isinstance(url, str) or not valid_url(url.strip()):
                return jsonify(error='Adresse invalide. Les identifiants dans les URL ne sont pas acceptés.'), 400
            if refresh not in ('default', '5s', '10s', '30s', '1m', '5m', '15m'):
                return jsonify(error='Intervalle Grafana invalide.'), 400
            time_range = data.get('time_range', item.get('time_range','default'))
            if time_range not in GRAFANA_RANGES:
                return jsonify(error='Période Grafana invalide.'),400
            theme = data.get('theme', item.get('theme', 'default'))
            if theme not in GRAFANA_THEMES:
                return jsonify(error='Thème Grafana invalide.'), 400
            item.update(url=url.strip(), refresh=refresh, time_range=time_range, theme=theme)
        elif item['kind'] == 'website':
            url = data.get('url')
            if not isinstance(url, str) or not valid_url(url.strip()):
                return jsonify(error='Adresse du site invalide.'), 400
            zoom = data.get('zoom', item.get('zoom', 100))
            if type(zoom) is not int or zoom not in WEBSITE_ZOOMS:
                return jsonify(error='Zoom du site invalide.'), 400
            item['url'] = url.strip()
            item['zoom'] = zoom
        elif item['kind'] in ('image', 'video'):
            fit = data.get('fit', item.get('fit', 'contain'))
            if fit not in ('contain', 'cover', 'fill'):
                return jsonify(error='Ajustement invalide.'), 400
            item['fit'] = fit
            schedule = data.get('schedule', item.get('schedule'))
            if schedule is not None:
                try:
                    validate_media_schedule(schedule)
                except (ValueError, KeyError, TypeError):
                    return jsonify(error='Plage horaire invalide.'), 400
            item['schedule'] = schedule
        item['name'] = name.strip()
        save(state)
        return jsonify(ok=True, item=item)

@app.post('/api/upload')
@protected
def upload():
    f = request.files.get('file')
    if not f or not f.filename:
        return jsonify(error='Sélectionnez un fichier.'), 400
    suffix = Path(f.filename).suffix.lower()
    if suffix not in ALLOWED:
        return jsonify(error='Format non pris en charge.'), 400
    name = Path(f.filename.replace('\\', '/')).name[:160]
    ident = uuid.uuid4().hex
    target = MEDIA / (ident + suffix)
    try:
        f.save(target)
        os.chmod(target, 0o600)
        with LOCK:
            state = load()
            state['items'].append({'id': ident, 'kind': 'video' if suffix in ('.mp4', '.webm') else 'image',
                                   'name': name, 'file': target.name, 'enabled': True})
            save(state)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return jsonify(ok=True)

@app.post('/api/media-import')
@protected
def media_import_start():
    data = request.get_json(silent=True) or {}
    name, size = data.get('name'), data.get('size')
    if not isinstance(name, str) or not name or type(size) is not int or not 0 < size <= MAX_MEDIA:
        return jsonify(error='Nom ou taille du fichier invalide (maximum 64 Gio).'), 400
    name = Path(name.replace('\\', '/')).name[:160]
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED:
        return jsonify(error='Format non pris en charge.'), 400
    with LOCK:
        incoming = ROOT / 'imports'
        incoming.mkdir(mode=0o700, exist_ok=True)
        for old in incoming.glob('*.json'):
            if old.stat().st_mtime < time.time() - 86400:
                old.with_suffix('.part').unlink(missing_ok=True)
                old.unlink(missing_ok=True)
        if size + DISK_RESERVE > shutil.disk_usage(ROOT).free:
            return jsonify(error='Espace disque insuffisant : 2 Gio doivent rester libres.'), 507
        ident = uuid.uuid4().hex
        meta = {'name': name, 'size': size, 'owner': session['csrf']}
        (incoming / (ident + '.json')).write_text(json.dumps(meta), encoding='utf-8')
        (incoming / (ident + '.part')).touch(mode=0o600)
    return jsonify(id=ident, chunk_size=CHUNK_SIZE)

@app.route('/api/media-import/<ident>', methods=['GET', 'PUT', 'DELETE'])
@protected
def media_import_chunk(ident):
    if len(ident) != 32 or any(ch not in '0123456789abcdef' for ch in ident):
        abort(404)
    incoming = ROOT / 'imports'
    meta_path, part = incoming / (ident + '.json'), incoming / (ident + '.part')
    with LOCK:
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            if not hmac.compare_digest(meta['owner'], session['csrf']):
                abort(404)
            if request.method == 'GET':
                if part.exists():
                    offset = part.stat().st_size
                elif any(i['id'] == ident for i in load()['items']):
                    offset = meta['size']
                else:
                    abort(404)
                return jsonify(offset=offset, size=meta['size'], chunk_size=CHUNK_SIZE)
            if request.method == 'DELETE':
                part.unlink(missing_ok=True)
                meta_path.unlink(missing_ok=True)
                return jsonify(ok=True)
            offset = int(request.headers.get('X-Upload-Offset', '-1'))
            length = request.content_length
            if length is None or not 0 < length <= CHUNK_SIZE or offset != part.stat().st_size or offset + length > meta['size']:
                return jsonify(error='Fragment ou position invalide.'), 409
            if length + DISK_RESERVE > shutil.disk_usage(ROOT).free:
                return jsonify(error='Espace disque insuffisant.'), 507
            chunk = request.get_data(cache=False)
            if len(chunk) != length:
                return jsonify(error='Transfert incomplet.'), 400
            with part.open('ab') as out:
                out.write(chunk)
            os.utime(meta_path, None)
            offset += length
            if offset == meta['size']:
                suffix = Path(meta['name']).suffix.lower()
                target = MEDIA / (ident + suffix)
                os.replace(part, target)
                try:
                    state = load()
                    state['items'].append({'id': ident, 'kind': 'video' if suffix in ('.mp4', '.webm') else 'image',
                                           'name': meta['name'], 'file': target.name, 'enabled': True})
                    save(state)
                except Exception:
                    os.replace(target, part)
                    raise
            return jsonify(offset=offset, complete=offset == meta['size'])
        except (FileNotFoundError, ValueError, KeyError):
            abort(404)

@app.post('/api/settings')
@protected
def settings():
    data = request.get_json(silent=True) or {}
    with LOCK:
        state = load()
        try:
            seconds = int(data.get('seconds', 30))
        except (ValueError, TypeError):
            return jsonify(error='Durée invalide.'), 400
        if not 5 <= seconds <= 86400 or data.get('mode') not in ('single', 'rotation'):
            return jsonify(error='Réglage invalide.'), 400
        finish_videos = data.get('finish_videos', state.get('finish_videos', True))
        if type(finish_videos) is not bool:
            return jsonify(error='Réglage vidéo invalide.'), 400
        video_sound = data.get('video_sound', state.get('video_sound', False))
        if type(video_sound) is not bool:
            return jsonify(error='Réglage du son invalide.'), 400
        ids = {x['id'] for x in state['items']}
        order = data.get('order')
        if not isinstance(order, list) or any(not isinstance(i,str) for i in order) or set(order) != ids or len(order) != len(ids):
            return jsonify(error='Liste incohérente. Rechargez la page.'), 400
        enabled = data.get('enabled', [])
        if not isinstance(enabled,list) or any(not isinstance(i,str) or i not in ids for i in enabled):
            return jsonify(error='Liste de contenus actifs invalide.'),400
        refreshes = data.get('refreshes', {})
        allowed_refreshes = ('default', '5s', '10s', '30s', '1m', '5m', '15m')
        if not isinstance(refreshes, dict) or any(v not in allowed_refreshes for v in refreshes.values()):
            return jsonify(error='Intervalle Grafana invalide.'), 400
        ranges = data.get('ranges', {})
        if not isinstance(ranges, dict) or any(v not in GRAFANA_RANGES for v in ranges.values()):
            return jsonify(error='Période Grafana invalide.'),400
        themes = data.get('themes', {})
        if not isinstance(themes, dict) or any(v not in GRAFANA_THEMES for v in themes.values()):
            return jsonify(error='Thème Grafana invalide.'), 400
        zooms = data.get('zooms', {})
        if not isinstance(zooms, dict) or any(type(v) is not int or v not in WEBSITE_ZOOMS for v in zooms.values()):
            return jsonify(error='Zoom du site invalide.'), 400
        selected = data.get('selected', '')
        if selected and selected not in ids:
            return jsonify(error='Sélection invalide.'), 400
        lookup = {x['id']: x for x in state['items']}
        state['items'] = [lookup[i] for i in order]
        for item in state['items']:
            item['enabled'] = item['id'] in enabled
            if item['kind'] == 'grafana' and item['id'] in refreshes:
                item['refresh'] = refreshes[item['id']]
            if item['kind'] == 'grafana' and item['id'] in ranges:
                item['time_range'] = ranges[item['id']]
            if item['kind'] == 'grafana' and item['id'] in themes:
                item['theme'] = themes[item['id']]
            if item['kind'] == 'website' and item['id'] in zooms:
                item['zoom'] = zooms[item['id']]
            fits = data.get('fits', {})
            if item['kind'] in ('image', 'video') and isinstance(fits, dict) and fits.get(item['id']) in ('contain', 'cover', 'fill'):
                item['fit'] = fits[item['id']]
        state.update(mode=data['mode'], seconds=seconds, selected=selected, loop=bool(data.get('loop')), finish_videos=finish_videos, video_sound=video_sound)
        save(state)
    return jsonify(ok=True)

@app.post('/api/items/<ident>/remove')
@protected
def remove_item(ident):
    with LOCK:
        state = load()
        removed = next((item for item in state['items'] if item['id'] == ident), None)
        if removed is None:
            abort(404)
        if session.get('role') == 'operator' and removed['kind'] not in ('image', 'video'):
            abort(403)
        state['items'] = [item for item in state['items'] if item['id'] != ident]
        if state['selected'] == ident:
            state['selected'] = ''
        save(state)
    return jsonify(ok=True)

@app.post('/api/restart-display')
@protected
def restart_display():
    # The browser only listens on loopback; the session supervisor restarts it.
    try:
        version=json.load(urllib.request.urlopen('http://127.0.0.1:9222/json/version',timeout=3))
        ws=websocket.create_connection(version['webSocketDebuggerUrl'],timeout=3,origin='http://127.0.0.1:9222')
        try:
            ws.send(json.dumps({'id': 87, 'method': 'Browser.close'}))
        finally:
            ws.close()
        save(load())
        return jsonify(ok=True)
    except (OSError, KeyError, ValueError, websocket.WebSocketException):
        return jsonify(error='Navigateur du panneau introuvable.'), 503

def planning_status():
    info=PLANNER.status()
    info['ntp']={'enabled':None,'synchronized':None}
    try:
        result=subprocess.run(['/usr/bin/timedatectl','show','-p','NTP','-p','NTPSynchronized'],check=True,capture_output=True,text=True,timeout=3).stdout
        props=dict(line.split('=',1) for line in result.splitlines() if '=' in line)
        for name,key in (('enabled','NTP'),('synchronized','NTPSynchronized')):
            if props.get(key) in ('yes','no'):
                info['ntp'][name]=props[key]=='yes'
    except (OSError,ValueError,subprocess.SubprocessError):
        pass
    return info

@app.get('/api/planning')
@protected
def get_planning():
    return jsonify(planning_status())

@app.post('/api/planning')
@protected
def save_planning():
    try:
        PLANNER.save(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(planning_status())

UPDATE_LOCK=threading.RLock()
def update_status():
    f=Path('/var/lib/panneau-updates/state.json')
    states=subprocess.check_output(['/usr/bin/systemctl','show','-p','ActiveState','--value','panneau-updates@check.service','panneau-updates@install.service','apt-daily.service','apt-daily-upgrade.service'],text=True,timeout=4).split()
    if len(states)!=4: raise RuntimeError()
    busy=any(st not in ('failed','inactive') for st in states)
    d=json.loads(f.read_text()) if f.exists() else {}
    if d.get('phase') and not busy:
        d.update(error='Opération interrompue. Relancez une recherche.',checked=0,phase='')
    if busy and not d.get('phase'): d['phase']='Gestionnaire de paquets occupé'
    boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    d.update(busy=busy,system='Debian '+Path('/etc/debian_version').read_text().strip(),kernel=os.uname().release,
             reboot=Path('/run/reboot-required').exists() or d.pop('kernelBoot','')==boot,
             ready=not busy and bool(d.get('packages')) and 0<=time.time()-d.get('checked',0)<3600)
    return d

@app.route('/api/updates',methods=['GET','POST'])
@protected
def updates_api():
    with UPDATE_LOCK:
        try:
            d=update_status()
            if request.method=='GET': return jsonify(d)
            payload=request.get_json(silent=True)
            action=payload.get('action') if isinstance(payload,dict) else None
            if action not in ('check','install'): return jsonify(error='Action inconnue.'),400
            if d['busy'] or app_update_status()['busy']: return jsonify(error='Une opération est déjà en cours.'),409
            if action=='install' and (not d['ready'] or payload.get('confirm')!=d['checked']):
                return jsonify(error='Recherche expirée ou modifiée. Vérifiez la liste.'),409
            subprocess.run(['sudo','-n','/usr/bin/systemctl','start','--no-block','panneau-updates@'+action+'.service'],check=True,timeout=6)
            return jsonify(ok=True),202
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
            return jsonify(error='Service de mise à jour indisponible.'),503


def app_update_status():
    states=subprocess.check_output(['/usr/bin/systemctl','show','-p','ActiveState','--value','panneau-app-update@check.service','panneau-app-update@install.service'],text=True,timeout=4).split()
    if len(states)!=2: raise RuntimeError()
    busy=any(st not in ('failed','inactive') for st in states)
    f=Path('/var/lib/panneau-app-update/status.json')
    d=json.loads(f.read_text()) if f.exists() else {}
    version=Path('/etc/panneau/app-version')
    try:
        if not d.get('installed') and version.exists(): d['installed']={'version':version.read_text().strip()}
    except PermissionError:
        pass
    if d.get('phase') and not busy:
        d.update(error='Opération interrompue. Relancez une recherche.',checked=0,phase='')
    d.update(busy=busy,ready=not busy and bool(d.get('release')) and 0<=time.time()-d.get('checked',0)<3600)
    return d

@app.route('/api/app-update',methods=['GET','POST'])
@protected
def app_update_api():
    with UPDATE_LOCK:
        try:
            d=app_update_status()
            if request.method=='GET': return jsonify(d)
            payload=request.get_json(silent=True)
            action=payload.get('action') if isinstance(payload,dict) else None
            if action not in ('check','install'): return jsonify(error='Action inconnue.'),400
            if d['busy'] or update_status()['busy']: return jsonify(error='Une opération est déjà en cours.'),409
            if action=='install' and (not d['ready'] or payload.get('confirm')!=d['checked']):
                return jsonify(error='Recherche expirée ou modifiée. Vérifiez la version.'),409
            subprocess.run(['sudo','-n','/usr/bin/systemctl','start','--no-block','panneau-app-update@'+action+'.service'],check=True,timeout=6)
            return jsonify(ok=True),202
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
            return jsonify(error='Service de mise à jour applicative indisponible.'),503


@app.post('/api/device')
@protected
def device_action():
    action = (request.get_json(silent=True) or {}).get('action')
    if action in ('reboot', 'poweroff'):
        with UPDATE_LOCK:
            try:
                if update_status()['busy'] or app_update_status()['busy']: return jsonify(error='Mise à jour en cours. Patientez avant de redémarrer ou arrêter le boîtier.'),409
            except Exception:
                return jsonify(error='État des mises à jour indisponible.'),503
            try:
                subprocess.run(['sudo', '-n', '/usr/local/sbin/panneau-action', action], check=True, timeout=5,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return jsonify(ok=True)
            except (OSError, subprocess.SubprocessError):
                return jsonify(error='Impossible de lancer la commande.'), 503
    if action in ('screen-on', 'screen-standby'):
        try:
            auth = (ROOT / 'xauthority-path').read_text().strip()
            env = {'DISPLAY': ':0', 'XAUTHORITY': auth, 'PATH': '/usr/bin:/bin'}
            command = 'on' if action == 'screen-on' else 'off'
            PLANNER.manual(command, env)
            return jsonify(ok=True)
        except (OSError, ValueError, subprocess.SubprocessError):
            return jsonify(error='Commande de signal indisponible sur cette session graphique.'), 503
    return jsonify(error='Commande inconnue.'), 400

@app.post('/api/grafana-login')
@protected
def grafana_login():
    data = request.get_json(silent=True) or {}
    user, password = str(data.get('username', '')), str(data.get('password', ''))
    item = next((i for i in load()['items'] if i['id'] == data.get('id') and i['kind'] == 'grafana'), None)
    if not item or not user or not password or len(user) > 256 or len(password) > 1024:
        return jsonify(error='Serveur ou identifiants invalides.'), 400
    origin = urllib.parse.urlsplit(item['url'])
    expected = origin.scheme + '://' + origin.netloc
    values = json.dumps({'origin': expected, 'user': user, 'password': password})
    expression = '''(()=>{const v=VALUES;if(location.origin!==v.origin)return 'origin';
      const u=document.querySelector('input[name="user"],input[name="username"]');
      const p=document.querySelector('input[name="password"],input[type="password"]');
      if(!u||!p||!p.form)return 'form';
      const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
      for(const [el,val] of [[u,v.user],[p,v.password]]){setter.call(el,val);el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));}
      if(p.form.requestSubmit)p.form.requestSubmit();else {const b=p.form.querySelector('button[type="submit"]');if(!b)return 'form';b.click();}
      return 'submitted';})()'''.replace('VALUES', values)
    try:
        tabs = json.load(urllib.request.urlopen('http://127.0.0.1:9222/json/list', timeout=2))
        target = KIOSK_TABS.get(item['id'], {}).get('id')
        page = next(t for t in tabs if t.get('type') == 'page' and t.get('id') == target)
        ws = websocket.create_connection(page['webSocketDebuggerUrl'], timeout=3, origin='http://127.0.0.1:9222')
        try:
            ws.send(json.dumps({'id': 42, 'method': 'Runtime.evaluate', 'params': {'expression': expression, 'returnByValue': True}}))
            response = json.loads(ws.recv())
        finally:
            ws.close()
        result = response.get('result', {}).get('result', {}).get('value')
        if result != 'submitted':
            return jsonify(error='Affichez d’abord la page de connexion de ce serveur Grafana sur le panneau.'), 409
        return jsonify(ok=True)
    except Exception:
        return jsonify(error='Navigateur indisponible : relancez l’affichage puis réessayez.'), 503

@app.get('/internal/media/<ident>')
def media(ident):
    if request.remote_addr not in ('127.0.0.1', '::1'):
        abort(403)
    item = next((x for x in load()['items'] if x['id'] == ident and x['kind'] in ('image', 'video')), None)
    if not item:
        abort(404)
    return send_file(MEDIA / item['file'], conditional=True)

@app.get('/api/media-preview/<ident>')
@protected
def media_preview(ident):
    item = next((x for x in load()['items'] if x['id'] == ident and x['kind'] in ('image', 'video')), None)
    if not item:
        abort(404)
    return send_file(MEDIA / item['file'], conditional=True)

@app.get('/internal/welcome')
def welcome():
    if request.remote_addr not in ('127.0.0.1', '::1'):
        abort(403)
    addr=Path('/run/panneau-address')
    url=addr.read_text().strip() if addr.exists() else 'Réseau en attente'
    return '<!doctype html><meta http-equiv="refresh" content="30"><meta charset="utf-8"><style>body{background:#101727;color:#e8eefb;font:24px system-ui;display:grid;place-items:center;height:90vh}</style><main><h1>Panneau prêt</h1><p>Gestion : '+url+'</p></main>'

@app.get('/internal/blank')
def blank():
    if request.remote_addr not in ('127.0.0.1', '::1'):
        abort(403)
    return '<!doctype html><meta charset="utf-8"><title>Affichage</title><style>html,body{margin:0;background:#000}</style>'

@app.get('/internal/show/<ident>')
def display(ident):
    if request.remote_addr not in ('127.0.0.1', '::1'):
        abort(403)
    state = load()
    item = next((x for x in state['items'] if x['id'] == ident), None)
    if not item or item['kind'] not in ('image', 'video'):
        abort(404)
    loop_video = state['loop'] and not (state['mode'] == 'rotation' and state.get('finish_videos', True))
    tag = '<img src="/internal/media/' + ident + '">' if item['kind'] == 'image' else '<video autoplay playsinline ' + ('' if state.get('video_sound', False) else 'muted ') + ('loop ' if loop_video else '') + 'src="/internal/media/' + ident + '"></video>'
    fit = item.get('fit', 'contain')
    if fit not in ('contain', 'cover', 'fill'):
        fit = 'contain'
    return '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#000;width:100%;height:100%;overflow:hidden}img,video{width:100vw;height:100vh;object-fit:' + fit + '}</style>' + tag

def cdp_command(page, method, params=None):
    ws = websocket.create_connection(page['webSocketDebuggerUrl'], timeout=3, origin='http://127.0.0.1:9222')
    try:
        ws.send(json.dumps({'id': 1, 'method': method, 'params': params or {}}))
        while True:
            response = json.loads(ws.recv())
            if response.get('id') == 1:
                if 'error' in response:
                    raise RuntimeError('Chromium CDP command failed')
                return response.get('result', {})
    finally:
        ws.close()

def grafana_kiosk_url(url, refresh='default', time_range='default', theme='default'):
    parsed = urllib.parse.urlsplit(url)
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    full_kiosk = {'kiosk':'1','_dash.hideTimePicker':'true','_dash.hideVariables':'true','_dash.hideLinks':'true'}
    query = [(k,v) for k,v in query if k not in full_kiosk]
    if refresh in ('5s','10s','30s','1m','5m','15m'):
        query = [(k,v) for k,v in query if k != 'refresh']
        query.append(('refresh',refresh))
    if time_range in GRAFANA_RANGES and time_range != 'default':
        query = [(k,v) for k,v in query if k not in ('from','to','time','time.window')]
        query.extend((('from','now-'+time_range),('to','now')))
    if theme in ('light', 'dark'):
        query = [(k,v) for k,v in query if k != 'theme']
        query.append(('theme', theme))
    query.extend(full_kiosk.items())
    return urllib.parse.urlunsplit((parsed.scheme,parsed.netloc,parsed.path,urllib.parse.urlencode(query),parsed.fragment))


def repair_grafana_short_redirect(original, landed):
    """Repair only a short Grafana URL redirected to a same-port loopback dashboard."""
    try:
        src, dst = urllib.parse.urlsplit(original), urllib.parse.urlsplit(landed)
        default_port = {'http': 80, 'https': 443}
        if (not src.path.startswith('/goto/') or src.hostname in ('localhost','127.0.0.1','::1')
                or dst.hostname not in ('localhost','127.0.0.1','::1')
                or dst.scheme != src.scheme or dst.username or dst.password
                or (dst.port or default_port.get(dst.scheme)) != (src.port or default_port.get(src.scheme))
                or not dst.path.startswith(('/d/','/d-solo/'))):
            return None
        query = urllib.parse.parse_qsl(dst.query, keep_blank_values=True)
        for key, value in urllib.parse.parse_qsl(src.query, keep_blank_values=True):
            if key in ('kiosk','refresh','theme','orgId','from','to','_dash.hideTimePicker','_dash.hideVariables','_dash.hideLinks'):
                query = [(k,v) for k,v in query if k != key]
            if not any(k == key for k,v in query):
                query.append((key,value))
        url = urllib.parse.urlunsplit((src.scheme,src.netloc,dst.path,urllib.parse.urlencode(query),dst.fragment))
        return url if valid_url(url) else None
    except (ValueError,TypeError):
        return None

def website_display_script(zoom, crop=False):
    css = '''#weather-forecast-v3-layout-root{position:fixed!important;top:0!important;left:0!important;transform:none!important;width:100vw!important;height:100vh!important;overflow:hidden!important;background:#152947!important;z-index:2147483640!important;}
#weather-forecast-v3-layout-root>div{width:min(100%,1260px)!important;margin:0 auto!important;}
#weather-forecast-v3-layout-root>div>:not([id^="WeatherAboveFold"]):not([id^="WeatherForecast"]){display:none!important}'''
    return '''(()=>{if(!document.documentElement)return;document.documentElement.style.zoom=ZOOM;
      if(CROP && location.hostname==='www.msn.com' && location.pathname.startsWith('/fr-fr/meteo/previsions/')){
        let s=document.getElementById('panneau-weather-crop');if(!s){s=document.createElement('style');s.id='panneau-weather-crop';(document.head||document.documentElement).appendChild(s)}if(s.textContent!==CSS)s.textContent=CSS;
        let root=document.getElementById('weather-forecast-v3-layout-root');if(root&&root.parentElement!==document.body)document.body.appendChild(root)
      }})()'''.replace('ZOOM',json.dumps(str(zoom)+'%')).replace('CROP','true' if crop else 'false').replace('CSS',json.dumps(css))

def video_waiting(page, url, progress, now):
    # Only inspect the local media tab. A broken or stalled video must never block rotation.
    try:
        if not page or page.get('url') != url:
            return now - progress['last'] < 30
        result = cdp_command(page, 'Runtime.evaluate', {'expression':
            '(()=>{const v=document.querySelector("video");return v?{ended:v.ended,error:!!v.error,time:v.currentTime}:null})()',
            'returnByValue': True})
        info = result.get('result', {}).get('value')
        if info and (info.get('ended') or info.get('error')):
            return False
        if info and info['time'] > progress['time'] + 0.05:
            progress.update(time=info['time'], last=now)
    except Exception:
        pass
    return now - progress['last'] < 30

def validate_media_schedule(schedule):
    if not isinstance(schedule, dict) or set(schedule) - {'start', 'end', 'days', 'from', 'until'}:
        raise ValueError('Plage invalide')
    if minute(schedule['start']) == minute(schedule['end']):
        raise ValueError('Plage vide')
    days = schedule.get('days', list(range(7)))
    if not isinstance(days, list) or not days or any(type(d) is not int or d not in range(7) for d in days):
        raise ValueError('Jours invalides')
    lower = datetime.date.fromisoformat(schedule['from']) if 'from' in schedule else datetime.date.min
    upper = datetime.date.fromisoformat(schedule['until']) if 'until' in schedule else datetime.date.max
    if lower > upper:
        raise ValueError('Dates inversées')
    return days, lower, upper


def item_available(item, now):
    schedule = item.get('schedule')
    if not schedule:
        return True
    try:
        start, end = minute(schedule['start']), minute(schedule['end'])
        current = now.hour * 60 + now.minute
        active = start <= current < end if start < end else current >= start or current < end
        if not active:
            return False
        day = now.date()
        if end < start and current < end:
            day -= datetime.timedelta(days=1)
        days, lower, upper = validate_media_schedule(schedule)
        return day.weekday() in days and lower <= day <= upper
    except (ValueError, KeyError, TypeError, OverflowError):
        return False


def display_failure(item, status):
    if item['kind'] == 'image' and status.get('brokenImage'):
        return 'Image illisible'
    if item['kind'] == 'video' and status.get('brokenVideo'):
        return 'Vidéo illisible'
    if item['kind'] in ('website', 'grafana') and status.get('unreachable'):
        return 'Page inaccessible'
    return None


def player_loop():
    global KIOSK_VISIBLE, DISPLAY_ERROR
    last_generation = -1
    next_at = 0
    index = 0
    was_paused = False
    check_short_at = 0
    check_zoom_at = 0
    active_video = None
    active_item = None
    inspect_at = 0
    last_available = None
    while True:
        try:
            if REMOTE_TERMINAL is not None:
                REMOTE_TERMINAL.poll()
            if time.monotonic()<REMOTE_UNTIL:
                was_paused=True
                time.sleep(1)
                continue
            if was_paused:
                last_generation=-1
                was_paused=False
            if time.monotonic() >= check_short_at:
                check_short_at = time.monotonic() + 3
                pending = [c for c in KIOSK_TABS.values() if not c.get('repaired') and urllib.parse.urlsplit(c['url']).path.startswith('/goto/')]
                if pending:
                    pages = {p['id']:p for p in json.load(urllib.request.urlopen('http://127.0.0.1:9222/json/list',timeout=2)) if p.get('type')=='page'}
                    for entry in pending:
                        page = pages.get(entry['id'])
                        if page:
                            corrected = repair_grafana_short_redirect(entry['url'], page.get('url',''))
                            if corrected:
                                cdp_command(page,'Page.navigate',{'url':corrected})
                                entry['repaired']=True
            state = load()
            if time.monotonic() >= check_zoom_at:
                check_zoom_at = time.monotonic() + 3
                websites = [i for i in state['items'] if i['kind'] == 'website' and i['id'] in KIOSK_TABS]
                if websites:
                    pages = {p['id']:p for p in json.load(urllib.request.urlopen('http://127.0.0.1:9222/json/list',timeout=2)) if p.get('type')=='page'}
                    for site in websites:
                        page = pages.get(KIOSK_TABS[site['id']]['id'])
                        zoom = site.get('zoom', 100)
                        if page and zoom in WEBSITE_ZOOMS:
                            crop = site.get('crop') == 'msn_weather'
                            cdp_command(page, 'Runtime.evaluate', {'expression': website_display_script(zoom, crop)})
            items = [i for i in state['items'] if i['enabled'] and item_available(i, datetime.datetime.now(ZONE))]
            available = tuple(i['id'] for i in items)
            changed = state['generation'] != last_generation or available != last_available
            now = time.monotonic()
            if not changed and active_item and now >= inspect_at:
                inspect_at = now + 5
                page = active_item['page']
                probe = cdp_command(page, 'Runtime.evaluate', {'expression': '''
                    (()=>{const i=document.querySelector('img'),v=document.querySelector('video');
                    return {brokenImage:!!i&&i.complete&&!i.naturalWidth,brokenVideo:!!v?.error,
                    unreachable:location.protocol==='chrome-error:'||
                    (document.readyState==='complete'&&!!document.querySelector('#main-frame-error .error-code'))}})()
                    ''', 'returnByValue': True})
                metrics = probe.get('result', {}).get('value') or {}
                failure = display_failure(active_item['item'], metrics)
                if failure:
                    DISPLAY_ERROR = {'message':failure, 'at':int(time.time())}
                    active_item = None
                    if state['mode'] == 'rotation':
                        next_at = now
                        active_video = None
                    else:
                        blank_url = 'http://127.0.0.1:8089/internal/blank'
                        cdp_command(page, 'Page.navigate', {'url':blank_url})
                        KIOSK_TABS[state['selected']]['url'] = blank_url
            if not changed and now >= next_at and active_video and state['mode'] == 'rotation' and state.get('finish_videos', True):
                try:
                    tabs = json.load(urllib.request.urlopen('http://127.0.0.1:9222/json/list', timeout=2))
                    video_page = next((p for p in tabs if p['id'] == active_video['id']), None)
                except Exception:
                    video_page = None
                if video_waiting(video_page, active_video['url'], active_video, now):
                    next_at = now + 1
                    time.sleep(1)
                    continue
                if now - active_video['last'] >= 30:
                    DISPLAY_ERROR = {'message':'Vidéo sans progression', 'at':int(time.time())}
            if changed or now >= next_at:
                if active_video and (changed or state['mode'] == 'rotation'):
                    try:
                        if active_video['page'].get('url') == active_video['url']:
                            cdp_command(active_video['page'], 'Runtime.evaluate', {'expression': 'if(location.href===' + json.dumps(active_video['url']) + ')document.querySelector("video")?.pause()'})
                    except Exception:
                        pass
                    active_video = None
                if state['mode'] == 'single':
                    item = next((i for i in items if i['id'] == state['selected']), None)
                else:
                    if changed:
                        index = 0
                    item = items[index % len(items)] if items else None
                    index += 1
                if item:
                    url = item['url'] if item['kind'] in ('grafana', 'website') else 'http://127.0.0.1:8089/internal/show/' + item['id']
                    if item['kind'] == 'grafana':
                        url = grafana_kiosk_url(url, item.get('refresh','default'), item.get('time_range','default'), item.get('theme','default'))
                    tabs = json.load(urllib.request.urlopen('http://127.0.0.1:9222/json/list', timeout=2))
                    pages = [t for t in tabs if t.get('type') == 'page']
                    cached = KIOSK_TABS.get(item['id'])
                    page = next((p for p in pages if cached and p['id'] == cached['id']), None)
                    if page is None:
                        # Reuse an existing page for the same dashboard after a service restart.
                        # Never reuse a tab already assigned to another configured item.
                        assigned = {entry['id'] for entry in KIOSK_TABS.values()}
                        target = urllib.parse.urlsplit(url)
                        available = [p for p in pages if p['id'] not in assigned]
                        page = next((p for p in available if p.get('url') == url), None)
                        if page is None:
                            page = next((p for p in available if urllib.parse.urlsplit(p.get('url',''))[:3] == target[:3]), None)
                        if page is None and not KIOSK_TABS and available:
                            page = available[0]
                        if page is not None:
                            if page.get('url') != url:
                                cdp_command(page, 'Page.navigate', {'url': url})
                            elif item['kind'] == 'video':
                                cdp_command(page, 'Page.reload')
                        else:
                            req = urllib.request.Request('http://127.0.0.1:9222/json/new?' + urllib.parse.quote(url, safe=''), method='PUT')
                            page = json.load(urllib.request.urlopen(req, timeout=5))
                        KIOSK_TABS[item['id']] = {'id': page['id'], 'url': url}
                    elif cached['url'] != url or (changed and item['kind'] != 'grafana'):
                        cdp_command(page, 'Page.navigate', {'url': url})
                        cached['url'] = url
                        cached.pop('repaired',None)
                    elif item.get('rickroll') and state['mode'] == 'rotation':
                        cdp_command(page, 'Page.reload')
                    elif item['kind'] == 'video' and state['mode'] == 'rotation':
                        cdp_command(page, 'Page.reload')
                    cdp_command(page, 'Page.bringToFront')
                    KIOSK_VISIBLE = page['id']
                    active_item = {'page':page, 'item':item}
                    inspect_at = time.monotonic() + 3
                    if item['kind'] == 'video' and (active_video is None or changed):
                        active_video = {'id': page['id'], 'url': url, 'page': {**page, 'url': url}, 'time': 0, 'last': time.monotonic() + state['seconds']}
                elif changed:
                    active_item = None
                    tabs = json.load(urllib.request.urlopen('http://127.0.0.1:9222/json/list', timeout=2))
                    page = next(t for t in tabs if t.get('type') == 'page')
                    destination = 'blank' if any(i['enabled'] for i in state['items']) else 'welcome'
                    cdp_command(page, 'Page.navigate', {'url': 'http://127.0.0.1:8089/internal/' + destination})
                    KIOSK_TABS.clear()
                    KIOSK_VISIBLE = page['id']
                last_generation = state['generation']
                last_available = available
                next_at = time.monotonic() + ((20 if item and item.get('rickroll') else state['seconds']) if state['mode'] == 'rotation' else 60)
        except Exception:
            active_item = None
            time.sleep(3)
        time.sleep(1)

if __name__ == '__main__':
    from waitress import serve
    threading.Thread(target=history.collect, daemon=True).start()
    threading.Thread(target=player_loop, daemon=True).start()
    threading.Thread(target=PLANNER.run, args=(lambda: time.monotonic()<REMOTE_UNTIL,), daemon=True).start()
    serve(app, host='127.0.0.1', port=8089, threads=4)
