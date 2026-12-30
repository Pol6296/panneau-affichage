"""Essai applicatif temporaire. Pas d'appel au matériel ni de connexion externe."""
from pathlib import Path
import tempfile,sys,os,json,secrets,types
from unittest.mock import patch
from werkzeug.security import generate_password_hash
appdir=Path(__file__).resolve().parent/'root/opt/panneau'
sys.path.insert(0,str(appdir))
with tempfile.TemporaryDirectory() as work:
 os.environ['PANNEAU_DATA']=work
 pwd=secrets.token_urlsafe(24)
 auth={'account':'essai','password_hash':generate_password_hash(pwd),'session_key':secrets.token_hex(32)}
 (Path(work)/'auth.json').write_text(json.dumps(auth))
 # La machine de test peut ne pas avoir le fichier de zone installé.
 original=Path.read_text
 with patch.object(Path,'read_text',lambda p,*a,**kw:'UTC' if p.as_posix()=='/etc/panneau/zone' else original(p,*a,**kw)):
  import app
 assert app.load()['items']==[] and not (Path(work)/'state.json').exists()
 with app.app.test_client() as c:
  def post(path,data,headers={}):return c.post('/api/'+path,base_url='https://localhost',headers=headers,json=data)
  item={'name':'Test','kind':'website','url':'https://example.org/'}
  assert post('items',item).status_code==401
  assert post('login',{'account':'inconnu','password':pwd}).status_code==401
  login=post('login',{'account':'essai','password':pwd})
  assert login.status_code==200
  assert post('items',item).status_code==403
  h={'X-CSRF-Token':login.json['csrf']}
  assert post('items',{**item,'zoom':999},h).status_code==400
  assert post('items',{**item,'url':'https://user:pass@example.org/'},h).status_code==400
  assert post('items',item,h).status_code==200
  assert app.load()['items'][0]['zoom']==100
  assert json.loads((Path(work)/'state.json').read_text())['items'][0]['name']=='Test'
  # La mise à jour applicative exige une session, le jeton et une recherche fraîche.
  status={'busy':False,'ready':True,'checked':123,'release':{'version':'1.0.0'}}
  with patch.object(app,'app_update_status',return_value=status,create=True), patch.object(app,'update_status',return_value={'busy':False}), patch.object(app.subprocess,'run') as start:
   assert post('app-update',{'action':'check'}).status_code==403
   assert post('app-update',{'action':'install','confirm':124},h).status_code==409
   assert post('app-update',{'action':'install','confirm':123},h).status_code==202
   assert start.call_count==1
print('Connexion, protections, refus des valeurs invalides et persistance locale OK')
