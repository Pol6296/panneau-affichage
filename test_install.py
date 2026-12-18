import unittest
from unittest.mock import patch
import install,json
class Safety(unittest.TestCase):
 def test_selection(self):
  def fixture(*args):
   if '-Jbd' in args:
    return json.dumps({'blockdevices':[dict(path='/dev/'+name,type='disk',ro=False,rm=False,tran=bus,size=size*1024**3) for name,bus,size in [('sda','usb',64),('sdb','sata',128),('sdc','sata',128),('vda','virtio',20),('nvme0n1','nvme',256),('sdd','sata',8),('sde','sata',64)]]})
   if args[-2]=='MOUNTPOINTS':return '/' if args[-1]=='/dev/sdb' else ''
   return 'disk part lvm' if args[-1]=='/dev/sdc' else 'disk'
  with patch.object(install,'out',fixture):
   self.assertEqual(set(install.disks()),{'/dev/vda','/dev/nvme0n1','/dev/sde'})
 def test_confirm(self):
  from pathlib import Path
  disk={'/dev/vda':{'model':'VM','size':20*1024**3,'serial':'lab'}}
  for confirm,ds in [('non',disk),('EFFACER /dev/vdb',disk),('EFFACER /dev/vda',{})]:
   with patch.object(install,'disks',side_effect=[disk,ds]),patch.object(install,'ask',side_effect=['/dev/vda','test','fr_FR','UTC','eth0','dhcp','gestion','admin','non']),patch.object(install,'passwd',side_effect=['system','web']),patch.object(Path,'iterdir',return_value=[Path('/sys/class/net/eth0')]),patch.object(Path,'exists',side_effect=[True,False]),patch('builtins.input',return_value=confirm),patch.object(install,'run') as r:
    with self.assertRaises(SystemExit):install.collect()
    r.assert_not_called()
if __name__=='__main__':unittest.main()
