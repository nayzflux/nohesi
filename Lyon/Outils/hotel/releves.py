"""Hôtel-Dieu, extractions locales en mètres Lambert-93 et IGN69.
Les offsets locaux ne servent qu'au calcul en pleine précision et à la lecture des graphiques.
La géométrie exportée reste en EPSG:2154.
"""
import json,re
import numpy as np
from pathlib import Path
from pyproj import Transformer
import shapely as sh
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'Donnees'/'hotel'
CACHE=ROOT/'Cache'/'hotel'
O=np.array([842000.,6519000.,0.])
for _d in [DATA,CACHE,CACHE/'meshes']:
 _d.mkdir(exist_ok=True,parents=True)
city=ROOT/'Donnees'/'facades'/'LYON_2EME_BATI_2018.gml'
pcrspath=ROOT/'Donnees'/'voirie'/'facadepcrs.geojson'

def extract():
 c=CACHE/'bldg.json'
 if not c.exists():
  tr=Transformer.from_crs(3946,2154,always_xy=True)
  x=city.read_text('utf-8')
  b=x.split('<bldg:Building gml:id="69382AL5">')[1].split('</bldg:Building>')[0]
  db={}
  for k in ['Roof','Wall','Ground']:
   db[k]=[]
   for o in re.findall(r'<bldg:'+k+r'Surface.*?</bldg:'+k+r'Surface>',b,re.DOTALL):
    for p in re.findall(r'<gml:Polygon.*?</gml:Polygon>',o,re.DOTALL):
     rings=[]
     for r in re.findall(r'<gml:posList>(.*?)</gml:posList>',p):
      pts=np.fromstring(r,sep=' ').reshape(-1,3)
      pts[:,:2]=np.column_stack(tr.transform(*pts[:,:2].T))
      rings.append((pts-O).tolist())
     db[k].append(rings)
  lines=json.loads(pcrspath.read_text('utf-8'))['features']
  db['PCRS']=[]
  for l in lines:
   geom=l.get('geometry')
   if not geom:continue
   for c0 in geom['coordinates'] if geom['type']=='MultiLineString' else [geom['coordinates']]:
    pts=np.array(c0)-O
    if 565<pts[0,0]<935 and 130<pts[0,1]<585:
     db['PCRS'].append([pts.tolist()])
  c.write_text(json.dumps(db))
 return {k:[[np.array(r) for r in p]for p in v]for k,v in json.loads(c.read_text()).items()}

def draw():
 d=extract()
 W,H=1240,1880
 S=4
 im=Image.new('RGB',(W,H),(249,248,245))
 pen=ImageDraw.Draw(im)
 def t(p):
  return (round((p[0]-565)*S),round((585-p[1])*S))
 for i in range(575,875,25):
  pen.line([t((i,105)),t((i,585))],fill='#a0b0c5')
  pen.text(t((i,580)),str(i),fill='black')
 for j in range(125,585,25):
  pen.line([t((565,j)),t((900,j))],fill='#a0b0c5')
  pen.text(t((570,j)),str(j),fill='black')
 for a in d['Roof']:
  pts=a[0]
  z=np.mean(pts[:,2])-160
  pen.polygon([t(p)for p in pts],fill=(230-int(3*z),235-int(2.6*z),239-int(z*2)),outline='#48546a')
 for a in d['PCRS']:pen.line([t(p)for p in a[0]],fill='#cf0034',width=2)
 for i,a in enumerate(d['Wall']):
  pts=a[0]
  m=pts.mean(axis=0)
  lengths=np.linalg.norm(np.diff(pts[:,:2],axis=0),axis=1)
  if max(lengths)>5 and max(pts[:,2])>174:
   pen.text(t(m),str(i),fill='#301902')
 im.save(CACHE/'plan.png')
if __name__=='__main__':
 draw()
 d=extract()
 for k,a in d.items():
  pts=np.vstack([q[0]for q in a])
  print(k,len(a),pts.min(0),pts.max(0))

