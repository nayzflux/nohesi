"""Récupération en local de vues 360° Etalab 2.0 pour contrôle visuel et mesure uniquement."""
from releves import *
from urllib.parse import urlparse
import requests,time,hashlib
import cv2 as cv
from scipy.spatial import cKDTree
def records():
 db=json.loads((DATA/'ign-index.geojson').read_text('utf-8'))
 tr=Transformer.from_crs(4326,2154,always_xy=True)
 out=[]
 for p in db['features']:
  props=p['properties']
  if props.get('license')!='etalab-2.0': continue
  if props.get('pers:interior_orientation',{}).get('field_of_view')!=360: continue
  pos=np.array(tr.transform(*p['geometry']['coordinates'][:2]))-O[:2]
  out.append(dict(id=p['id'],x=float(pos[0]),y=float(pos[1]),az=props['view:azimuth'],date=props['datetime'][:10],provider=props['geovisio:producer'],updated=props['updated']))
 return out
def fetch(rec,res='sd'):
 name=rec['id']+'_'+res+'.jpg'
 p=DATA/name
 if not p.exists():
  url=f'https://panoramax.ign.fr/api/pictures/{rec["id"]}/{res}.jpg'
  r=requests.get(url,timeout=35)
  r.raise_for_status()
  if not r.content.startswith(b'\xff\xd8'): raise ValueError(url)
  p.write_bytes(r.content)
  p.with_suffix('.json').write_text(json.dumps({**rec,'url':url,'license':'etalab-2.0','sha256':hashlib.sha256(r.content).hexdigest()},indent=2))
  time.sleep(.5)
 return cv.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv.IMREAD_COLOR)
def project(image,az,theta,up,w=960,h=760,fov=90):
 """Perspective rectify a geospatial observation. Azimuth in clockwise degrees from north."""
 yaw,pitch=np.deg2rad([theta-az,up])
 y,x=np.indices((h,w))
 a=2*np.tan(np.deg2rad(fov/2))/w
 sx=(x-w/2)*a
 sy=(h/2-y)*a
 z=np.sin(pitch)+np.cos(pitch)*sy
 depth=np.cos(pitch)-np.sin(pitch)*sy
 lon=yaw+np.arctan2(sx,depth)
 lat=np.arctan2(z,np.hypot(sx,depth))
 mx=(.5+lon/(2*np.pi))*image.shape[1]
 my=(.5-lat/np.pi)*image.shape[0]
 return cv.remap(image,mx.astype('f'),my.astype('f'),cv.INTER_CUBIC,borderMode=cv.BORDER_WRAP)
def nearest(x,y,r):
 coords=[[v['x'],v['y']] for v in r]
 j=cKDTree(coords).query([x,y])[1]
 return j
def rejouer():
 """Recalcule les perspectives de contrôle à partir du manifeste des prises de vue."""
 import uuid
 dst=CACHE/'references'
 dst.mkdir(exist_ok=True)
 db=json.loads(Path(__file__).with_name('vues.json').read_text('utf-8'))
 for v in db:
  ident=str(uuid.UUID(v['id']))
  res=v['res']
  if res not in ('hd','sd') or v['licence']!='etalab-2.0':raise ValueError(ident)
  meta=dict(id=ident,az=v['azimut'],date=v['date'],provider=v['producer'])
  im=fetch(meta,res)
  sha=hashlib.sha256((DATA/(ident+'_'+res+'.jpg')).read_bytes()).hexdigest()
  if sha!=v['sha256']:raise ValueError('Prise de vue mise à jour, vérifier le cadrage '+ident)
  sortie=dst/Path(v['fichier']).name
  assert cv.imwrite(str(sortie),project(im,v['azimut'],v['angle'],v['hauteur'],fov=v['fov']))
 print(len(db),'vues',dst)
if __name__=='__main__':
 import sys
 if '--vues' in sys.argv:
  rejouer()
  raise SystemExit(0)
 r=records()
 print(len(r))
 test=[(810,343),(785,260),(766,203),(737,182),(698,194),(724,184),(820,405),(822,481),(762,219)]
 for x,y in test:
  j=nearest(x,y,r)
  print(j,round(r[j]['x'],1),round(r[j]['y'],1),r[j]['az'],r[j]['date'],r[j]['id'])

