#!/usr/bin/python3
import ipaddress as ip,os,sys,subprocess as sp,getpass,re,json,secrets,shutil,time
from pathlib import Path as P
def run(*a,stdin=None,**kw):
 return sp.run(a,input=stdin,text=True,check=True,**kw)
def out(*a):return sp.check_output(a,text=True).strip()
def ask(label,default='',test=lambda v:bool(v)):
 while True:
  v=input(label+(' ['+default+']' if default else '')+' > ').strip() or default
  try:
   if test(v):return v
  except ValueError:pass
  print('Valeur invalide.')
def passwd(title):
 while True:
  a=getpass.getpass(title+' (14 caractÃ¨res minimum) > ')
  if len(a)>=14 and a==getpass.getpass('Confirmez > ') and ':' not in a:return a
  print('VÃ©rifiez la longueur, la confirmation et lâ€™absence de deux-points.')
def disks():
 data=json.loads(out('lsblk','-Jbd','-o','PATH,SIZE,MODEL,TYPE,RO,RM,TRAN,SERIAL'))
 res={}
 for d in data['blockdevices']:
  dev=d['path']
  if d['type']!='disk' or d['ro'] or d['rm'] or d['tran']=='usb' or d['size']<15*1024**3 or not re.fullmatch('/dev/(sd[a-z]+|vd[a-z]+|nvme[0-9]+n[0-9]+)',dev):continue
  if out('lsblk','-nr','-o','MOUNTPOINTS',dev):continue
  if set(out('lsblk','-nr','-o','TYPE',dev).split())-{'disk','part'}:continue
  res[dev]=d
 return res
def collect():
 print('\nINSTALLATION DU PANNEAU   |   amd64   |   0.2.0-rc1\nAucune modification avant la confirmation finale.')
 ds=disks()
 for k,v in ds.items():print(k,v['model'],round(v['size']/2**30),'Gio',v['serial'])
 if not ds:raise SystemExit('Aucun disque interne libre compatible de 16 Gio ou plus.')
 disk=ask('Disque cible, chemin complet',test=ds.__contains__)
 host=ask('Nom du boÃ®tier','ecran-'+secrets.token_hex(3),lambda x:re.fullmatch('[a-z][a-z0-9-]{0,40}[a-z0-9]',x))
 lang=ask('Langue systÃ¨me (fr_FR ou en_US)','fr_FR',lambda x:x in ('fr_FR','en_US'))
 zone=ask('Fuseau horaire','Europe/Paris',lambda x:re.fullmatch('[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*',x) and (P('/usr/share/zoneinfo')/x).is_file())
 nics=[p.name for p in P('/sys/class/net').iterdir() if (p/'device').exists() and re.fullmatch('[a-zA-Z0-9_.-]+',p.name)]
 print('Interfaces',nics)
 if not nics:raise SystemExit('Aucune interface dÃ©tectÃ©e. VÃ©rifiez le pilote.')
 nic=ask('Interface',nics[0],nics.__contains__)
 wifi=(P('/sys/class/net')/nic/'wireless').exists()
 ssid=ask('Nom Wi-Fi',test=lambda x:1<=len(x.encode())<=32 and '\\' not in x) if wifi else ''
 key=''
 if wifi:
  while not 8<=len(key)<=63 or '\\' in key:key=getpass.getpass('ClÃ© Wi-Fi WPA2 > ')
 method=ask('RÃ©seau dhcp ou fixe','dhcp',lambda x:x in ['dhcp','fixe'])
 ipv4='method=auto'
 if method=='fixe':
  addr=ask('Adresse IPv4 privÃ©e',test=ip.IPv4Address)
  mask=ask('Masque ou longueur du prÃ©fixe','24',lambda m:ip.ip_interface(addr+'/'+m))
  a=ip.ip_interface(addr+'/'+mask)
  if not any(a.network.subnet_of(ip.ip_network(n)) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')) or a.ip in (a.network.network_address,a.network.broadcast_address):raise SystemExit('Adresse privÃ©e invalide')
  gw=ask('Passerelle',test=lambda x:ip.ip_address(x) in a.network and ip.ip_address(x) not in [a.ip,a.network.network_address,a.network.broadcast_address])
  dns=ask('Serveurs DNS sÃ©parÃ©s par des espaces',gw,lambda x:bool(x) and all(ip.IPv4Address(y) for y in x.split()))
  ipv4=f'method=manual\naddress1={a},{gw}\ndns='+';'.join(dns.split())+';'
 admin=ask('Administrateur Linux','gestion',lambda x:re.fullmatch('[a-z][a-z0-9_-]{2,23}',x) and x not in ('panneau','user','debian') and sp.run(['id',x],capture_output=True).returncode!=0)
 pwd=passwd('Mot de passe systÃ¨me')
 account=ask('Identifiant web','admin',lambda x:re.fullmatch('[a-zA-Z0-9_.-]{3,48}',x))
 web=passwd('Mot de passe web')
 while web==pwd:web=passwd('Utilisez un mot de passe web diffÃ©rent')
 ssh=ask('AccÃ¨s SSH par clÃ© uniquement (oui/non)','non',lambda x:x in ('oui','non'))
 pub=ask('ClÃ© publique Ed25519',test=lambda x:re.fullmatch('ssh-ed25519 [A-Za-z0-9+/=]{68,100}( .*)?',x)) if ssh=='oui' else ''
 print('Cible',ds[disk],host,nic,method,zone,'SSH',ssh)
 if input('Toutes les donnÃ©es de ce disque seront perdues. Tapez EFFACER '+disk+' > ')!='EFFACER '+disk or disks().get(disk)!=ds[disk]:raise SystemExit('Installation annulÃ©e.')
 return dict(disk=disk,host=host,lang=lang,zone=zone,nic=nic,ssid=ssid,key=key,ipv4=ipv4,admin=admin,pwd=pwd,account=account,web=web,pub=pub)
def install(c):
 disk=c['disk'];root=P('/mnt/target');root.mkdir(exist_ok=True,parents=True)
 if root.is_mount():raise SystemExit('Cible dÃ©jÃ  montÃ©e.')
 media=P('/run/live/medium/panel')
 src=P('/run/live/rootfs/filesystem.squashfs')
 if not (src/'etc/debian_version').exists():
  src=P('/mnt/origine');src.mkdir(exist_ok=True)
  run('mount','-t','squashfs','-o','ro,loop',str(media.parent/'live/filesystem.squashfs'),str(src))
 assert (src/'var/lib/dpkg/status').exists()
 print('Contrôle des archives et des dépendances…',flush=True)
 run('sha256sum','-c','--quiet','SHA256SUMS',cwd=media)
 run('apt-get','-s','-o','Dir::State::status='+str(src/'var/lib/dpkg/status'),'-o','Dir::Etc::sourcelist=/dev/null','-o','Dir::Etc::sourceparts=-','--no-install-recommends','--no-remove','install',*[str(x) for x in (media/'debs').glob('*.deb')],stdout=sp.DEVNULL)
 run('tar','-xf',str(media/'files.tar'),'-C','/run')
 print('Préparation du disque',disk,flush=True)
 run('sfdisk','--wipe','always','--wipe-partitions','always',disk,stdin='label: gpt\nsize=2MiB,type=21686148-6449-6E6F-744E-656564454649\nsize=512MiB,type=U\ntype=L\n')
 run('udevadm','settle')
 prefix=disk+('p' if disk[-1].isdigit() else '')
 efi=prefix+'2';sysdev=prefix+'3'
 run('mkfs.ext4','-F',sysdev);run('mount',sysdev,str(root))
 run('rsync','--info=progress2','-aHAXx','--numeric-ids',str(src)+'/',str(root)+'/')
 for v in ['dev','proc','sys','run','media/offline','boot/efi']:(root/v).mkdir(parents=True,exist_ok=True)
 for v in ['dev','proc','sys']:
  run('mount','--rbind','/'+v,str(root/v));run('mount','--make-rslave',str(root/v))
 run('mount','-t','tmpfs','tmpfs',str(root/'run'))
 run('mount','--bind',str(media),str(root/'media/offline'))
 def ch(*a,**kw):return run('chroot',str(root),*a,**kw)
 def write(n,s,mode=0o644):
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.unlink(missing_ok=True);p.write_text(s);p.chmod(mode)
 write('usr/sbin/policy-rc.d','#!/bin/sh\nexit 101\n',0o755)
 write('etc/machine-id','')
 (root/'var/lib/dbus/machine-id').unlink(missing_ok=True)
 ch('systemd-machine-id-setup')
 write('etc/hostname',c['host']+'\n')
 write('etc/hosts','127.0.0.1 localhost\n127.0.1.1 '+c['host']+'\n::1 localhost\n')
 write('etc/fstab','UUID='+out('blkid','-s','UUID','-o','value',sysdev)+' / ext4 defaults 0 1\n')
 os.environ.update(DEBIAN_FRONTEND='noninteractive',LC_ALL='C')
 ch('sh','-ec','apt-get --no-install-recommends --no-remove -o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts=- -y install /media/offline/debs/*.deb')
 ch('mkfs.vfat','-F','32',efi)
 run('mount',efi,str(root/'boot/efi'))
 with (root/'etc/fstab').open('a') as f:f.write('UUID='+out('blkid','-s','UUID','-o','value',efi)+' /boot/efi vfat umask=0077 0 2\n')
 ch('useradd','-m','-s','/bin/bash','-G','sudo',c['admin'])
 ch('chpasswd',stdin=c['admin']+':'+c['pwd']+'\n')
 ch('passwd','-l','root')
 ch('useradd','-m','-d','/var/lib/panneau','-s','/bin/bash','-G','video,audio','panneau')
 ch('passwd','-l','panneau')
 run('cp','-a','/run/root/.',str(root))
 ch('python3','/usr/local/sbin/panneau-initialize',stdin=json.dumps(c))
 (root/'usr/sbin/policy-rc.d').unlink()
 ch('grub-install','--target=i386-pc',disk)
 ch('grub-install','--target=x86_64-efi','--efi-directory=/boot/efi','--removable','--no-nvram')
 ch('update-initramfs','-u','-k','all');ch('update-grub')
 if not list((root/'boot').glob('vmlinuz-*')) or not (root/'boot/efi/EFI/BOOT/BOOTX64.EFI').exists():raise RuntimeError('AmorÃ§age incomplet')
 run('sync');run('umount','-R',str(root))
 print('Installation terminÃ©e. Retirez le support au redÃ©marrage.',flush=True)
 time.sleep(5);run('systemctl','reboot')
if __name__=='__main__':install(collect())
