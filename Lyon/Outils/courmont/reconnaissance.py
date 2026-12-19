"""Contrôles de terrain du quai devant l'Hôtel-Dieu. En mètres, en Lambert-93 et IGN69."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','GDAL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import cv2 as cv
cv.setNumThreads(1)
import sys,math,json,gzip,hashlib,time
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import rasterio,requests
from rasterio.windows import from_bounds
from pyproj import Transformer
R=Path(__file__).resolve().parents[2]
C=R/'Cache'/'courmont'
D=R/'Donnees'
O=np.array([842000.,6519000.])
A=np.array([761.03,253.63])
T=np.array([.246,.969]);T/=np.linalg.norm(T)
N=np.array([T[1],-T[0]])
for k in ['','meshes','references','prototypes']:
 (C/k).mkdir(exist_ok=True,parents=True)
def uv(pt,a=A,t=T):
 return (np.asarray(pt)-a)@np.column_stack([t,[t[1],-t[0]]])
def en(u,d,a=A,t=T):
 return a+np.asarray(u)[...,None]*t+np.asarray(d)[...,None]*np.array([t[1],-t[0]])
def carte(nom,limites,taille=15,a=A,t=T,points=None):
 """Projection orthographique locale d'un bandeau de l'ortho officielle, x = axe nord du quai."""
 u0,d0,u1,d1=limites
 W=round((u1-u0)*taille);H=round((d1-d0)*taille)
 y,x=np.indices((H,W),dtype='f')
 p=en(u0+x/taille,d0+y/taille,a,t)+O
 low=p.min((0,1));high=p.max((0,1))
 with rasterio.open(R/'Cache/releves/ortho.tif')as src:
  g=src.transform
  w=from_bounds(*(low-1),*(high+1),g).round_offsets().round_lengths()
  im=src.read([1,2,3],window=w,boundless=True)
  c,r=(~src.window_transform(w))*(p[:,:,0],p[:,:,1])
  out=cv.remap(np.moveaxis(im,0,-1).copy(),(c-.5).astype('f'),(r-.5).astype('f'),cv.INTER_CUBIC)
 image=Image.fromarray(out)
 draw=ImageDraw.Draw(image);font=ImageFont.truetype('consolab.ttf',14)
 label=lambda x,y,name:draw.text((x,y),str(name),font=font,fill='white',stroke_width=1,stroke_fill='#0a1a1f',anchor='mm')
 for u in range(math.ceil(u0/5)*5,int(u1),5):
  x=round((u-u0)*taille)
  label(x,9,u)
  label(x,H-9,u)
  for d in range(math.ceil(d0/5)*5,int(d1),5):
   y=round((d-d0)*taille)
   draw.line([x-3,y,x+3,y],fill='white')
   draw.line([x,y-3,x,y+3],fill='white')
   label(10,y,d)
 if points is not None:
  for x,y,z in points:
   px,py=round((x-u0)*taille),round((y-d0)*taille)
   draw.ellipse([px-3,py-3,px+3,py+3],fill='#fa9310')
   label(px,py-10,z)
 image.save(C/(nom+'.jpg'),quality=94,subsampling=0)
@lru_cache
def mobilier(type):
 f=D/'mobilier'/(type+'.geojson.gz')
 out=[]
 for row in json.loads(gzip.open(f,'rb').read())['features']:
  c=row['geometry']['coordinates']
  while isinstance(c[0],list):c=c[0]
  xy=np.array(c[:2])-O
  u,d=uv(xy)
  if -115<u<279 and -129<d<96:out.append((u,d,xy,row['properties']))
 return out
@lru_cache
def nuage():
 return np.load(R/'Cache/hotel/points.npy',mmap_mode='r')
@lru_cache
def pts():
 p=nuage()
 m=(p[:,0]>720)&(p[:,0]<840)&(p[:,1]>193)&(p[:,1]<497)&(p[:,2]>165)&(p[:,2]<186.5)
 c=p[m]
 b=uv(c[:,:2])
 pick=(b[:,1]>-7)&(b[:,1]<32)
 return np.column_stack([b[pick],c[pick,2:]])
def bande(u0,d0,u1,d1):
 p=pts()
 return p[(p[:,0]>u0)&(p[:,0]<u1)&(p[:,1]>d0)&(p[:,1]<d1)]
def photos():
 db=json.loads((D/'hotel'/'ign-index.geojson').read_text('utf8'))
 tr=Transformer.from_crs(4326,2154,always_xy=True)
 out=[]
 for p in db['features']:
  meta=p['properties']
  if meta.get('license')!='etalab-2.0' or meta.get('pers:interior_orientation',{}).get('field_of_view')!=360:continue
  xy=tr.transform(*p['geometry']['coordinates'][:2])-O
  u,d=uv(xy)
  out.append(dict(id=p['id'],date=meta['datetime'][:10],author=meta['geovisio:producer'],az=meta['view:azimuth'],u=float(u),d=float(d),x=float(xy[0]),y=float(xy[1])))
 return out
def projeter(v,angle,hausse,fov,name,largeur=1000,hauteur=640):
 uid=v['id']
 import uuid;assert str(uuid.UUID(uid))==uid
 file=uid+'_hd.jpg'
 source=D/'hotel'/file
 url='https://panoramax.ign.fr/api/pictures/'+uid+'/hd.jpg'
 if not source.exists():
  source=C/'references'/file
  if not source.exists():
   r=requests.get(url,timeout=30)
   r.raise_for_status()
   assert r.content.startswith(b'\xff\xd8')
   source.write_bytes(r.content)
   time.sleep(.65)
 raw=source.read_bytes()
 im=cv.imdecode(np.frombuffer(raw,'u1'),cv.IMREAD_COLOR)
 y,x=np.indices((hauteur,largeur),dtype='f')
 a=2*math.tan(math.radians(fov/2))/largeur
 xp=(x-largeur/2)*a;yp=(hauteur/2-y)*a
 roll=math.radians(hausse)
 z=math.sin(roll)+math.cos(roll)*yp
 d=math.cos(roll)-math.sin(roll)*yp
 lon=np.arctan2(xp,d)+math.radians(angle-v['az'])
 lat=np.arctan2(z,np.hypot(xp,d))
 out=cv.remap(im,(.5+lon/(2*np.pi))*im.shape[1],(.5-lat/np.pi)*im.shape[0],cv.INTER_CUBIC,borderMode=cv.BORDER_WRAP)
 path=C/'references'/(name+'.jpg')
 assert cv.imwrite(str(path),out,[cv.IMWRITE_JPEG_QUALITY,96])
 path.with_suffix('.json').write_text(json.dumps({**v,'license':'etalab-2.0','url':url,'angle':angle,'hausse':hausse,'fov':fov,'sha256':hashlib.sha256(raw).hexdigest()},indent=2),encoding='utf8')
if __name__=='__main__':
 for i,lim in enumerate([(-59,-8,16,16),(0,-5,90,18),(86,-4,179,19),(175,-7,248,20)]):
  carte('bande'+str(i),lim,16)
 carte('barre',(-10,-5,81,18),16,np.array([666.,222.]),np.array([.935,-.354]))
 for k in ('arceaux','banc','fontaines'):
  for u,d,xy,p in mobilier(k):
   if -81<u<235 and -95<d<25:
    print(k,round(u,2),round(d,2),xy.round(1),p['gid'])

