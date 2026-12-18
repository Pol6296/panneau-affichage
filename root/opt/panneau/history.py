import sqlite3, time
from pathlib import Path
import metrics

PATH=Path('/var/lib/panneau/history.sqlite3')
PERIODS={300,1800,3600,21600,43200,86400,259200,604800}

def connect():
    db=sqlite3.connect(PATH,timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS samples (ts INTEGER PRIMARY KEY, cpu REAL, ram REAL, disk REAL, net REAL, temp REAL)')
    return db

def collect():
    previous=None; last_cleanup=0
    while True:
        try:
            m=metrics.read()
            if previous:
                dt=m['timestamp']-previous['timestamp']
                total=m['cpu_total']-previous['cpu_total']
                if 0<dt<120 and total>0:
                    cpu=max(0,min(100,100*(1-(m['cpu_idle']-previous['cpu_idle'])/total)))
                    ram=100*(1-m['memory_available']/m['memory_total']) if m['memory_total'] else None
                    disk=(max(0,m['disk_read']-previous['disk_read'])+max(0,m['disk_write']-previous['disk_write']))/dt/1e6
                    old={n['name']:n for n in previous['network']}
                    net=sum((max(0,n['rx']-old[n['name']]['rx'])+max(0,n['tx']-old[n['name']]['tx'])) for n in m['network'] if n['name'] in old)*8/dt/1e6
                    with connect() as db:
                        db.execute('INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?,?)',(int(m['timestamp']),cpu,ram,disk,net,m['cpu_temperature']))
                        if time.time()-last_cleanup>3600:
                            db.execute('DELETE FROM samples WHERE ts < ?', (int(time.time())-604800,));last_cleanup=time.time()
            previous=m
        except (OSError,ValueError,KeyError,sqlite3.Error): previous=None
        time.sleep(10)

def query(period):
    if period not in PERIODS: raise ValueError('Période invalide')
    bucket=max(10,period//240)
    with connect() as db:
        rows=db.execute('SELECT CAST(ts / ? AS INTEGER)*?, AVG(cpu), AVG(ram), AVG(disk), AVG(net), AVG(temp) FROM samples WHERE ts>=? GROUP BY CAST(ts / ? AS INTEGER) ORDER BY 1',(bucket,bucket,int(time.time())-period,bucket)).fetchall()
    return {'period':period,'bucket':bucket,'samples':rows}
