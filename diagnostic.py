#!/usr/bin/python3
"""Sortie JSON à relire avant transmission. Aucun journal, nom d'hôte, IP ou identifiant."""
import subprocess,os,json,shutil,platform
from pathlib import Path
def query(*args):
 try:
  r=subprocess.run(args,capture_output=True,text=True,timeout=6,env={'PATH':'/usr/bin:/usr/sbin','LC_ALL':'C'})
  return r.stdout.strip()
 except (OSError,subprocess.TimeoutExpired):return ''
services='panneau-web panneau-network panneau-nginx panneau-vnc panneau-remote panneau-vpn lightdm nftables NetworkManager systemd-timesyncd'.split()
report={'schema':1,'architecture':platform.machine(),'kernel':platform.release(),
        'debian':Path('/etc/debian_version').read_text().strip(),
        'efi':Path('/sys/firmware/efi').exists(),
        'free_GiB':round(shutil.disk_usage('/').free/2**30,1),
        'services':{},'packages':{},
        'time_sync':query('timedatectl','show','-p','NTPSynchronized','--value')=='yes',
        'reboot_requested':Path('/run/reboot-required').exists()}
for s in services:
 a=query('systemctl','is-active',s+'.service')
 report['services'][s]=a if a in ('active','inactive','failed','activating','deactivating') else 'unknown'
for name in 'chromium nginx python3-flask openvpn x11vnc websockify novnc'.split():
 report['packages'][name]=query('dpkg-query','-W','-f','${Version}',name) or None
print(json.dumps(report,indent=2))
