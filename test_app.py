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
 drm=Path(work)/'drm'
 connector=drm/'card2-DP-1'
 connector.mkdir(parents=True)
 (connector/'status').write_text('connected\n')
 assert app.screen_connector(drm)=='connected'
 (connector/'status').write_text('disconnected\n')
 assert app.screen_connector(drm)=='disconnected'
 assert app.screen_connector(Path(work)/'missing')=='unknown'
 with app.app.test_client() as c:
  def post(path,data,headers={}):return c.post('/api/'+path,base_url='https://localhost',headers=headers,json=data)
  item={'name':'Test','kind':'website','url':'https://example.org/'}
  assert post('items',item).status_code==401
  assert c.get('/api/media-preview/anything',base_url='https://localhost').status_code==401
  assert c.get('/internal/blank',base_url='http://127.0.0.1',environ_base={'REMOTE_ADDR':'192.0.2.1'}).status_code==403
  assert c.get('/internal/blank',base_url='http://127.0.0.1').status_code==200
  assert post('login',{'account':'inconnu','password':pwd}).status_code==401
  assert post('login',{'password':pwd}).status_code==401
  assert post('login',{'account':'essai','password':'incorrect'}).status_code==401
  legacy={k:v for k,v in auth.items() if k!='account'}
  (Path(work)/'auth.json').write_text(json.dumps(legacy))
  with patch.object(app.time,'sleep'):
   assert post('login',{'password':'incorrect'}).status_code==401
   assert post('login',{'password':pwd}).status_code==200
   for invalid in (None, '', 123):
    (Path(work)/'auth.json').write_text(json.dumps({**legacy,'account':invalid}))
    assert post('login',{'account':invalid,'password':pwd}).status_code==401
  assert json.loads((Path(work)/'auth.json').read_text())['password_hash']==auth['password_hash']
  (Path(work)/'auth.json').write_text(json.dumps(auth))
  login=post('login',{'account':'essai','password':pwd})
  assert login.status_code==200
  assert post('items',item).status_code==403
  h={'X-CSRF-Token':login.json['csrf']}
  assert post('items',{**item,'zoom':999},h).status_code==400
  assert post('items',{**item,'url':'https://user:pass@example.org/'},h).status_code==400
  assert post('items',item,h).status_code==200
  assert app.load()['items'][0]['zoom']==100
  assert json.loads((Path(work)/'state.json').read_text())['items'][0]['name']=='Test'
  # Editing a preview cannot change either the published program or the legacy configuration.
  published = c.get('/api/program',base_url='https://localhost').json
  assert published['display']['kind']=='unknown'
  assert not app.PROGRAM.exists()
  site_id=app.load()['items'][0]['id']
  draft={**published['program'],'orientation':90,'active_playlist_id':'accueil',
         'playlists':[{'id':'accueil','name':'Accueil','entries':[{'item_id':site_id,'duration_seconds':None}]}],
         'exceptions':[{'date':'2027-01-02','playlist_id':None}], 'fallback':{'text':'Bienvenue <ici>'}}
  before=app.STATE.read_bytes()
  preview=c.get('/api/program/preview/'+site_id+'?orientation=90',base_url='https://localhost')
  assert preview.status_code==200 and b'rotate(90deg)' in preview.data and b'sandbox=' in preview.data
  assert not app.PROGRAM.exists() and app.STATE.read_bytes()==before
  assert post('program',draft).status_code==403
  saved=post('program',draft,h)
  assert saved.status_code==200 and saved.json['program']['revision']==1
  assert post('program',draft,h).status_code==409
  assert post('items/'+site_id+'/remove',{},h).status_code==409
  from datetime import datetime as test_datetime, timezone as test_timezone
  date=lambda day:test_datetime(2027,1,day,14,tzinfo=test_timezone.utc)
  assert app.display_plan(app.load(),app.load_program(),date(1))[1][0]['id']==site_id
  assert not app.display_plan(app.load(),app.load_program(),date(2))[1]
  assert app.display_plan(app.load(),app.load_program(),date(3),force_fallback=True)[0]=='fallback'
  assert c.get('/internal/program-message?fallback=1',base_url='http://127.0.0.1').data.count(b'&lt;ici&gt;')==1
  reset=post('program',{**published['program'],'revision':1},h)
  assert reset.status_code==200 and app.STATE.read_bytes()==before
  # Un gros média est transféré par fragments, sans publier un fichier incomplet.
  assert post('media-import',{'name':'film.mp4','size':7}).status_code==403
  assert post('media-import',{'name':'film.exe','size':7},h).status_code==400
  assert post('media-import',{'name':'film.mp4','size':app.MAX_MEDIA+1},h).status_code==400
  with patch.object(app,'DISK_RESERVE',10**30):
   assert post('media-import',{'name':'film.mp4','size':7},h).status_code==507
  with patch.object(app,'DISK_RESERVE',0):
   start=post('media-import',{'name':'film.mp4','size':7},h)
   assert start.status_code==200
   ident=start.json['id']; url='/api/media-import/'+ident
   def chunk(offset,body,headers=h):
    return c.put(url,base_url='https://localhost',headers={**headers,'X-Upload-Offset':str(offset)},data=body)
   assert chunk(0,b'abc',{}).status_code==403
   assert chunk(3,b'abc').status_code==409
   assert chunk(0,b'abc').json=={'offset':3,'complete':False}
   progress=c.get(url,base_url='https://localhost')
   assert progress.status_code==200 and progress.json['offset']==3
   assert not any(i.get('id')==ident for i in app.load()['items'])
   assert chunk(0,b'abc').status_code==409
   assert chunk(3,b'defg').json=={'offset':7,'complete':True}
   assert (app.MEDIA/(ident+'.mp4')).read_bytes()==b'abcdefg'
   assert any(i.get('id')==ident and i['kind']=='video' for i in app.load()['items'])
   response=c.get('/internal/media/'+ident,base_url='http://127.0.0.1',headers={'Range':'bytes=2-4'})
   assert response.status_code==206 and response.data==b'cde'
   response.close()
   response=c.get('/api/media-preview/'+ident,base_url='https://localhost',headers={'Range':'bytes=2-4'})
   assert response.status_code==206 and response.data==b'cde'
   response.close()
   assert b' muted ' in c.get('/internal/show/'+ident,base_url='http://127.0.0.1').data
   config=app.load(); config.update(video_sound=True,selected=ident); app.save(config)
   assert b' muted ' not in c.get('/internal/show/'+ident,base_url='http://127.0.0.1').data
   assert post('items/'+ident+'/edit',{'name':'film','schedule':{'start':'08:00','end':'08:00'}},h).status_code==400
   assert post('items/'+ident+'/edit',{'name':'film','schedule':{'start':'08:00','end':''}},h).status_code==400
   assert post('items/'+ident+'/edit',{'name':'film','schedule':{'start':'22:00','end':'06:00'}},h).status_code==200
   scheduled=next(i for i in app.load()['items'] if i['id']==ident)
   import datetime
   assert app.item_available(scheduled,datetime.datetime(2026,1,1,23,0))
   assert app.item_available(scheduled,datetime.datetime(2026,1,2,5,59))
   assert not app.item_available(scheduled,datetime.datetime(2026,1,2,6,0))
   weekly={'start':'22:00','end':'06:00','days':[3],'from':'2026-01-01','until':'2026-01-01'}
   assert post('items/'+ident+'/edit',{'name':'film','schedule':weekly},h).status_code==200
   scheduled=next(i for i in app.load()['items'] if i['id']==ident)
   assert app.item_available(scheduled,datetime.datetime(2026,1,2,5,59))
   assert not app.item_available(scheduled,datetime.datetime(2026,1,2,22,0))
   assert app.item_available({'schedule':{'start':'08:00','end':'18:00'}},datetime.datetime(2026,1,2,8,0))
   assert not app.item_available({'schedule':{'start':'08:00','end':'18:00'}},datetime.datetime(2026,1,2,18,0))
   assert post('items/'+ident+'/edit',{'name':'film','schedule':None},h).status_code==200
   assert app.item_available(next(i for i in app.load()['items'] if i['id']==ident),datetime.datetime(2026,1,2,12,0))
   assert chunk(7,b'x').status_code==404
   start=post('media-import',{'name':'photo.jpg','size':4},h)
   cancel=start.json['id']; assert c.delete('/api/media-import/'+cancel,base_url='https://localhost',headers=h).status_code==200
   assert not (Path(work)/'imports'/(cancel+'.part')).exists()
  # La mise à jour applicative exige une session, le jeton et une recherche fraîche.
  status={'busy':False,'ready':True,'checked':123,'release':{'version':'1.0.0'}}
  with patch.object(app,'app_update_status',return_value=status,create=True), patch.object(app,'update_status',return_value={'busy':False}), patch.object(app.subprocess,'run') as start:
   assert post('app-update',{'action':'check'}).status_code==403
   assert post('app-update',{'action':'install','confirm':124},h).status_code==409
   assert post('app-update',{'action':'install','confirm':123},h).status_code==202
   assert start.call_count==1
  assert app.display_failure({'kind':'website'}, {'unreachable':True})=='Page inaccessible'
  assert app.display_failure({'kind':'image'}, {'brokenImage':True})=='Image illisible'
  assert app.display_failure({'kind':'video'}, {'brokenVideo':True})=='Vidéo illisible'
  assert app.display_failure({'kind':'video'}, {'brokenVideo':False}) is None
  # Le compte diffusion peut gérer les contenus mais ne peut pas piloter le système.
  operator_password=secrets.token_urlsafe(24)
  (Path(work)/'operator.json').write_text(json.dumps({
   'account':'diffusion','password_hash':generate_password_hash(operator_password),
   'revision':secrets.token_hex(16)
  }))
  operator=post('login',{'account':'diffusion','password':operator_password})
  assert operator.status_code==200 and operator.json['role']=='operator'
  oh={'X-CSRF-Token':operator.json['csrf']}
  assert c.get('/api/state',base_url='https://localhost').status_code==200
  for path in ('device','app-update','updates','password','vpn/import','console/start','grafana-login'):
   assert post(path,{},oh).status_code==403,path
  assert post('items',item,oh).status_code==403
  (Path(work)/'operator.json').unlink()
  assert c.get('/api/state',base_url='https://localhost').status_code==401
 # Si /etc/panneau est privé, le fuseau système reste utilisable.
 import io, importlib.resources, panneau_planning
 tzfile=Path('/usr/share/zoneinfo/UTC').read_bytes() if Path('/usr/share/zoneinfo/UTC').exists() else importlib.resources.files('tzdata.zoneinfo').joinpath('UTC').read_bytes()
 with patch.object(panneau_planning.Path,'read_text',side_effect=PermissionError), patch('builtins.open',return_value=io.BytesIO(tzfile)):
  assert panneau_planning.load_zone().utcoffset(None).total_seconds()==0
print('Connexion, protections, refus des valeurs invalides et persistance locale OK')
