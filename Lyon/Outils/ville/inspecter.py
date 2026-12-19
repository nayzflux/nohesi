from pathlib import Path
import json,requests,numpy as np,math,gzip
from pyproj import Transformer
R=Path(__file__).resolve().parents[2]
D=R/'Donnees'/'maillage'
D.mkdir(parents=True,exist_ok=True)
URL='https://data.grandlyon.com/files/grandlyon/2023/mesh/'
def read(s):
 p=D/s
 if not p.exists():
  print('requête',s)
  r=requests.get(URL+s,timeout=60)
  r.raise_for_status()
  p.parent.mkdir(parents=True,exist_ok=True)
  p.write_bytes(r.content)
 return p.read_bytes()
def node(s):
 obj=json.loads(read(s))
 print(s,'span',np.degrees(obj['root']['boundingVolume']['region'][:4]),list(obj.keys()))
 return obj['root']
def p(n):
 print(n.get('content',{}).get('uri'),n.get('geometricError'),n.get('refine',''),np.round(np.degrees(n['boundingVolume']['region'][:4]),6),len(n.get('children',[])))
def query(r,x,y):
 p(r)
 for a in r.get('children',[]):
  w,s,e,n=np.degrees(a['boundingVolume']['region'][:4])
  if w<=x<=e and s<=y<=n:
   yield from query(a,x,y)
 if not r.get('children',[]): yield r['content']['uri']
if __name__=='__main__':
 root=node('tileset.json')
 pt=Transformer.from_crs(2154,4326,always_xy=True).transform(843000,6519000)
 print(pt)
 pyr=node('pyramid/tileset.json')
 leaves=list(query(pyr,*pt))
 for k in leaves[:2]:
  keys=list(query(node(k.removeprefix('../')),*pt))
  for q in keys[:1]:
   b=read(str(Path(k.removeprefix('../')).parent.as_posix())+'/'+q)
   print(q,b[:170],len(b))

