"""Weekly display scheduling (local time)."""
import datetime as dt
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path
from zoneinfo import ZoneInfo

def load_zone():
    try:
        return ZoneInfo(Path('/etc/panneau/zone').read_text().strip())
    except PermissionError:
        with open('/etc/localtime', 'rb') as f:
            return ZoneInfo.from_file(f)

ZONE = load_zone()
DEFAULT = {'enabled': False, 'days': [[{'start':'08:00','end':'18:00'}] if i<5 else [] for i in range(7)]}
LOCK = threading.RLock()


def minute(value):
    if not isinstance(value,str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', value):
        raise ValueError('Horaire invalide (HH:MM).')
    h,m = map(int,value.split(':'))
    return h*60+m


def validate(data):
    if not isinstance(data,dict) or type(data.get('enabled')) is not bool:
        raise ValueError('État du planning invalide.')
    days=data.get('days')
    if not isinstance(days,list) or len(days)!=7:
        raise ValueError('Les sept jours sont nécessaires.')
    clean=[]
    for day in days:
        if not isinstance(day,list) or len(day)>12:
            raise ValueError('Maximum 12 plages par jour.')
        result=[]
        for p in day:
            if not isinstance(p,dict): raise ValueError('Plage invalide.')
            a,b=minute(p.get('start')),minute(p.get('end'))
            if a==b: raise ValueError('Les heures de début et de fin doivent être différentes.')
            result.append({'start':p['start'],'end':p['end']})
        clean.append(sorted(result,key=lambda p:p['start']))
    return {'enabled':data['enabled'],'days':clean}


def active_at(config, now):
    m=now.hour*60+now.minute
    d=now.weekday()
    for p in config['days'][d]:
        a,b=minute(p['start']),minute(p['end'])
        if (a<=m<b if a<b else m>=a): return True
    for p in config['days'][(d-1)%7]:
        a,b=minute(p['start']),minute(p['end'])
        if a>b and m<b: return True
    return False


def next_change(config, now):
    if not config['enabled']: return None
    active=active_at(config,now)
    t=int(now.timestamp())//60*60
    for offset in range(1,8*1440+1):
        candidate=dt.datetime.fromtimestamp(t+60*offset,ZONE)
        if active_at(config,candidate)!=active:
            return {'at':candidate.isoformat(),'on':not active}
    return None


class ProgramValidationError(ValueError):
    """The content program cannot be stored."""


def default_program():
    """Return a fresh program that keeps the existing display selection."""
    return {
        'revision': 0,
        'playlists': [],
        'active_playlist_id': None,
        'weekly': [],
        'exceptions': [],
        'fallback': None,
        'announcement': None,
        'orientation': 0,
    }


def _program_object(value, fields, label):
    if not isinstance(value, dict) or set(value) - fields:
        raise ProgramValidationError(f'{label} invalide.')
    return value


def _program_array(value, limit, label):
    if not isinstance(value, list) or len(value) > limit:
        raise ProgramValidationError(f'{label} invalide (maximum {limit}).')
    return value


def _program_text(value, limit, label):
    text = value.strip() if isinstance(value, str) else ''
    if not text or len(text) > limit:
        raise ProgramValidationError(f'{label} invalide (maximum {limit} caractères).')
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]', text):
        raise ProgramValidationError(f'{label} contient un caractère interdit.')
    return text


def _program_identifier(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,160}', value):
        raise ProgramValidationError(f'{label} invalide.')
    return value


def _program_item(value, items, *, local=False, photo=False):
    item_id = _program_identifier(value, 'Identifiant du contenu')
    if items is not None:
        if item_id not in items:
            raise ProgramValidationError('Un contenu sélectionné est introuvable.')
        kind = items[item_id]
        if local and kind not in ('image', 'video'):
            raise ProgramValidationError('Le contenu de secours doit être une image ou une vidéo locale.')
        if photo and kind != 'image':
            raise ProgramValidationError('Seules les images ont une durée personnalisée.')
    return item_id


def _program_playlists(value, items):
    playlists = {}
    for raw_playlist in _program_array(value, 128, 'Nombre de listes de lecture'):
        playlist = _program_object(raw_playlist, {'id', 'name', 'entries'}, 'Liste de lecture')
        playlist_id = _program_identifier(playlist.get('id'), 'Identifiant de la liste de lecture')
        if playlist_id in playlists:
            raise ProgramValidationError('Identifiant de liste de lecture en double.')
        name = _program_text(playlist.get('name'), 160, 'Nom de la liste de lecture')
        entries = []
        for raw_entry in _program_array(playlist.get('entries'), 500, 'Nombre de contenus de la liste'):
            entry = _program_object(raw_entry, {'item_id', 'duration_seconds'}, 'Contenu de la liste')
            duration = entry.get('duration_seconds')
            if duration is not None and (type(duration) is not int or not 1 <= duration <= 86400):
                raise ProgramValidationError('La durée d’une image doit être comprise entre 1 et 86400 secondes.')
            item_id = _program_item(entry.get('item_id'), items, photo=duration is not None)
            entries.append({'item_id': item_id, 'duration_seconds': duration})
        playlists[playlist_id] = {'id': playlist_id, 'name': name, 'entries': entries}
    return playlists


def _program_playlist_reference(value, playlists):
    playlist_id = _program_identifier(value, 'Identifiant de la liste de lecture')
    if playlist_id not in playlists:
        raise ProgramValidationError('Une liste de lecture sélectionnée est introuvable.')
    return playlist_id


def _program_weekly(value, playlists):
    weekly = []
    segments = [[] for _ in range(7)]
    for raw_rule in _program_array(value, 84, 'Nombre de plages hebdomadaires'):
        rule = _program_object(raw_rule, {'days', 'start', 'end', 'playlist_id'}, 'Plage hebdomadaire')
        days = _program_array(rule.get('days'), 7, 'Sélection de jours')
        if not days or any(type(day) is not int or not 0 <= day < 7 for day in days):
            raise ProgramValidationError('Sélection de jours invalide.')
        if len(set(days)) != len(days):
            raise ProgramValidationError('Un jour figure deux fois dans la même plage.')
        try:
            start, end = minute(rule.get('start')), minute(rule.get('end'))
        except ValueError as exc:
            raise ProgramValidationError(str(exc)) from exc
        if start == end:
            raise ProgramValidationError('Les heures de début et de fin doivent être différentes.')
        playlist_id = _program_playlist_reference(rule.get('playlist_id'), playlists)
        for day in days:
            segments[day].append((start, end if start < end else 1440))
            if end < start and end:
                segments[(day + 1) % 7].append((0, end))
        weekly.append({'days': sorted(days), 'start': rule['start'], 'end': rule['end'], 'playlist_id': playlist_id})
    for day in segments:
        day.sort()
        if any(end > next_start for (_, end), (next_start, _) in zip(day, day[1:])):
            raise ProgramValidationError('Deux plages hebdomadaires se chevauchent.')
    return weekly


def _program_exceptions(value, playlists):
    exceptions = {}
    for raw_exception in _program_array(value, 366, 'Nombre d’exceptions datées'):
        exception = _program_object(raw_exception, {'date', 'playlist_id'}, 'Exception datée')
        day = exception.get('date')
        if not isinstance(day, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', day):
            raise ProgramValidationError('Date d’exception invalide (AAAA-MM-JJ).')
        try:
            dt.date.fromisoformat(day)
        except ValueError as exc:
            raise ProgramValidationError('Date d’exception invalide (AAAA-MM-JJ).') from exc
        if day in exceptions:
            raise ProgramValidationError('Deux exceptions sont définies pour la même date.')
        if 'playlist_id' not in exception:
            raise ProgramValidationError('Indiquez une fermeture ou une liste de remplacement.')
        playlist_id = exception['playlist_id']
        if playlist_id is not None:
            playlist_id = _program_playlist_reference(playlist_id, playlists)
        exceptions[day] = {'date': day, 'playlist_id': playlist_id}
    return [exceptions[day] for day in sorted(exceptions)]


def _program_fallback(value, items):
    if value is None:
        return None
    fallback = _program_object(value, {'item_id', 'text'}, 'Contenu de secours')
    if set(fallback) == {'item_id'}:
        return {'item_id': _program_item(fallback['item_id'], items, local=True)}
    if set(fallback) == {'text'}:
        return {'text': _program_text(fallback['text'], 1000, 'Texte de secours')}
    raise ProgramValidationError('Choisissez un contenu local ou un texte de secours.')


def _program_announcement(value):
    if value is None:
        return None
    announcement = _program_object(value, {'text', 'expires_at'}, 'Annonce temporaire')
    text = _program_text(announcement.get('text'), 1000, 'Texte de l’annonce')
    try:
        expiry = dt.datetime.fromisoformat(announcement.get('expires_at'))
        if expiry.utcoffset() is None:
            raise ValueError('Le fuseau horaire est obligatoire.')
        expiry = expiry.astimezone(dt.timezone.utc)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ProgramValidationError('Date d’expiration de l’annonce invalide.') from exc
    return {'text': text, 'expires_at': expiry.isoformat()}


def validate_program(document, items=None):
    """Validate and copy the program, optionally checking the existing content library."""
    clean = default_program()
    clean.update(_program_object(document, set(clean), 'Programme'))
    if type(clean['revision']) is not int or clean['revision'] < 0:
        raise ProgramValidationError('Révision du programme invalide.')
    if type(clean['orientation']) is not int or clean['orientation'] not in (0, 90, 270):
        raise ProgramValidationError('Orientation de l’écran invalide.')
    item_kinds = None if items is None else {item['id']: item['kind'] for item in items}
    playlists = _program_playlists(clean['playlists'], item_kinds)
    clean['playlists'] = list(playlists.values())
    if clean['active_playlist_id'] is not None:
        clean['active_playlist_id'] = _program_playlist_reference(clean['active_playlist_id'], playlists)
    clean['weekly'] = _program_weekly(clean['weekly'], playlists)
    clean['exceptions'] = _program_exceptions(clean['exceptions'], playlists)
    clean['fallback'] = _program_fallback(clean['fallback'], item_kinds)
    clean['announcement'] = _program_announcement(clean['announcement'])
    return clean


def resolve_fallback(document):
    """Select the fallback after the primary selection is missing or unavailable."""
    fallback = document['fallback']
    if fallback is None:
        return {'kind': 'blank', 'source': 'unplanned'}
    if 'item_id' in fallback:
        return {'kind': 'item', 'source': 'fallback', 'item_id': fallback['item_id']}
    return {'kind': 'text', 'source': 'fallback', 'text': fallback['text']}


def _program_playlist_selection(document, playlist_id, source):
    playlist = next(playlist for playlist in document['playlists'] if playlist['id'] == playlist_id)
    return {'kind': 'playlist', 'source': source, 'playlist_id': playlist_id, 'entries': playlist['entries']}


def _program_weekly_selection(weekly, now, exceptions):
    today = now.date()
    day, clock = today.weekday(), now.hour * 60 + now.minute
    carries_from_yesterday = today != dt.date.min and (today - dt.timedelta(days=1)).isoformat() not in exceptions
    for rule in weekly:
        start, end = minute(rule['start']), minute(rule['end'])
        on_start_day = clock >= start if end < start else start <= clock < end
        if day in rule['days'] and on_start_day:
            return rule['playlist_id']
        if carries_from_yesterday and (day - 1) % 7 in rule['days'] and clock < end < start:
            return rule['playlist_id']
    return None


def resolve_program(document, now):
    """Resolve a validated program at a timezone-aware local datetime."""
    exceptions = {exception['date']: exception['playlist_id'] for exception in document['exceptions']}
    day = now.date().isoformat()
    if day in exceptions and exceptions[day] is None:
        return {'kind': 'blank', 'source': 'closure'}

    announcement = document['announcement']
    if announcement is not None:
        if now.utcoffset() is None:
            raise ValueError('Le fuseau horaire local est obligatoire.')
        if now.astimezone(dt.timezone.utc) < dt.datetime.fromisoformat(announcement['expires_at']):
            return {'kind': 'text', 'source': 'announcement', 'text': announcement['text']}

    if day in exceptions:
        return _program_playlist_selection(document, exceptions[day], 'exception')
    playlist_id = _program_weekly_selection(document['weekly'], now, exceptions)
    if playlist_id is not None:
        return _program_playlist_selection(document, playlist_id, 'weekly')
    if document['active_playlist_id'] is not None:
        return _program_playlist_selection(document, document['active_playlist_id'], 'active')
    if document['weekly'] or document['exceptions'] or document['fallback'] is not None:
        return resolve_fallback(document)
    return {'kind': 'legacy', 'source': 'legacy'}


class Planner:
    def __init__(self,root):
        self.root=Path(root); self.path=self.root/'planning.json'
        self.last_error=None; self.signal='unknown'; self.last_changed=None
        self.resume=False; self.override=None

    def load(self):
        with LOCK:
            return validate(json.loads(self.path.read_text())) if self.path.exists() else validate(DEFAULT)

    def save(self,data):
        clean=validate(data)
        with LOCK:
            before=self.load()
            tmp=self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(clean),encoding='utf-8'); os.chmod(tmp,0o600); os.replace(tmp,self.path)
            self.override=None
            if before['enabled'] and not clean['enabled']: self.resume=True
        return clean

    def override_status(self):
        with LOCK:
            if self.override and self.override['until'] and time.time() >= self.override['until']:
                self.override=None
            return dict(self.override) if self.override else None

    def manual(self, command, env):
        with LOCK:
            config=self.load()
            subprocess.run(['/usr/bin/xset','+dpms'],env=env,check=True,capture_output=True,timeout=5)
            subprocess.run(['/usr/bin/xset','dpms','force',command],env=env,check=True,capture_output=True,timeout=5)
            self.resume=False
            self.signal=command
            self.last_changed=dt.datetime.now(ZONE).isoformat()
            if config['enabled']:
                change=next_change(config,dt.datetime.now(ZONE))
                self.override={'signal':command,'until':dt.datetime.fromisoformat(change['at']).timestamp() if change else None}
            else:
                self.override=None

    def status(self):
        config=self.load(); now=dt.datetime.now(ZONE)
        return {'config':config,'now':now.isoformat(),'target':('on' if active_at(config,now) else 'off') if config['enabled'] else 'manual',
                'next':next_change(config,now),'override':self.override_status(),'signal':self.signal,'error':self.last_error,'last_changed':self.last_changed}

    def run(self,paused=lambda:False):
        while True:
            try:
                with LOCK:
                    config=self.load()
                    if config['enabled'] or self.resume:
                        if not paused():
                            auth=(self.root/'xauthority-path').read_text().strip()
                            env={'DISPLAY':':0','XAUTHORITY':auth,'PATH':'/usr/bin:/bin'}
                            override=self.override_status()
                            desired=override['signal'] if override else ('on' if self.resume or active_at(config,dt.datetime.now(ZONE)) else 'off')
                            result=subprocess.run(['/usr/bin/xset','-q'],env=env,check=True,capture_output=True,text=True,timeout=5).stdout
                            signal='on' if 'Monitor is On' in result else 'off' if 'Monitor is Off' in result else 'unknown'
                            if signal!=desired:
                                subprocess.run(['/usr/bin/xset','+dpms'],env=env,check=True,capture_output=True,timeout=5)
                                subprocess.run(['/usr/bin/xset','dpms','force',desired],env=env,check=True,capture_output=True,timeout=5)
                                self.last_changed=dt.datetime.now(ZONE).isoformat()
                            self.signal=desired; self.last_error=None; self.resume=False
                    else:
                        self.signal='unknown'; self.last_error=None
            except Exception:
                self.last_error='Session graphique indisponible : nouvelle tentative automatique.'
                self.signal='unknown'
            time.sleep(10)
