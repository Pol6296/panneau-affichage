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
