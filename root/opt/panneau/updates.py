import os,sys,subprocess,re,json,time,shutil
from pathlib import Path
root=Path('/var/lib/panneau-updates')
file=root/'state.json'
def save():
    tmp=root/'state.tmp'
    tmp.write_text(json.dumps(s))
    tmp.replace(file)
def run(*cmd):
    p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',env={**os.environ,'LC_ALL':'C','DEBIAN_FRONTEND':'noninteractive','NEEDRESTART_MODE':'l'})
    if p.returncode:
        print(p.stdout[-3000:],flush=True)
        if 'lock' in p.stdout.lower(): raise ValueError('Gestionnaire de paquets occupé. Réessayez dans quelques minutes.')
        raise ValueError('Échec de la commande Debian. Consultez le journal système du service de mise à jour.')
    return p.stdout
def plan():
    out=run('apt-get','-s','--no-remove','--with-new-pkgs','upgrade')
    rows=[]
    for line in out.splitlines():
        if line.startswith('Inst '):
            m=re.match(r'Inst (\S+) (?:\[([^]]+)\] )?\((\S+) ',line)
            if not m: raise ValueError('Impossible de lire la liste des paquets.')
            rows.append(dict(name=m[1],old=m[2],version=m[3],security='-security' in line.lower()))
    kept=re.search(r'(\d+) not upgraded',out)
    return rows,int(kept[1]) if kept else 0
if __name__=='__main__':
    action=sys.argv[1]
    assert action in ('check','install')
    s=json.loads(file.read_text()) if file.exists() else {}
    start=int(time.time())
    def phase(label):
        s.update(phase=label,error='',started=start)
        save()
    error=''
    try:
        if action=='check':
            s.update(packages=[],checked=0,kept=0)
            phase('Actualisation des dépôts')
            run('apt-get','-o','Acquire::Retries=1','-o','Acquire::http::Timeout=20','--error-on=any','update')
        phase('Vérification des dépendances')
        if run('dpkg','--audit').strip(): raise ValueError('Des paquets sont incomplètement configurés. Intervention nécessaire.')
        rows,kept=plan()
        if action=='install':
            if not rows or rows!=s.get('packages') or not 0<=start-s.get('checked',0)<3600:
                raise ValueError('La liste a changé ou a expiré. Relancez la recherche.')
            if shutil.disk_usage('/').free<2*1024**3: raise ValueError('Espace libre inférieur à 2 Gio.')
            phase('Téléchargement des paquets')
            args=['apt-get','-y','--no-remove','--with-new-pkgs','-o','Dpkg::Options::=--force-confold']
            run(*args,'--download-only','upgrade')
            if plan()[0]!=rows: raise ValueError('Les versions ont changé. Relancez la recherche.')
            phase('Installation et configuration')
            run(*args,'--no-download','upgrade')
            if any(r['name'].startswith('linux-image-') for r in rows): s['kernelBoot']=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
            phase('Contrôle après installation')
            if run('dpkg','--audit').strip(): raise ValueError('Configuration incomplète. Vérifiez le journal système.')
            s['installed']=int(time.time())
            rows,kept=plan()
        s.update(packages=rows,kept=kept,checked=int(time.time()))
    except Exception as exc:
        print(repr(exc),flush=True)
        error=str(exc) if isinstance(exc,ValueError) else 'Opération interrompue. Vérifiez le journal système.'
        s.update(checked=0,packages=[],kept=0)
    s.update(error=error,phase='',history=([dict(at=int(time.time()),action=action,result=error or ('Installation terminée' if action=='install' else str(len(rows))+' paquet(s) disponible(s)'))]+s.get('history',[]))[:20])
    save()
    sys.exit(bool(error))
