"""Photomaillage 3D de la Métropole de Lyon (été 2023) sous Licence Ouverte 2.0.
Téléchargement hiérarchique. Les branches grossières permettent de reprendre hors ligne.
https://www.data.gouv.fr/datasets/photomaillage-3d-de-la-metropole-de-lyon
"""
import argparse, csv, json, os, re, time, struct, logging, shutil, hashlib, math
from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache
import numpy as np
from pyproj import Transformer
import requests
from shapely.geometry import LineString, box, Point

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'Donnees'/'maillage'
C=ROOT/'Cache'/'ville'
BASE='https://data.grandlyon.com/files/grandlyon/2023/mesh/'
RAF_URL='https://www.ign.fr/publications-de-l-ign/Geodesie/RAF20.tac'
RAF_SHA='4196c68d1a5789c04f2ee104417462bcd5c3c70d83c9a64ca68467424e8c38ea'
L93=Transformer.from_crs(4326,2154,always_xy=True)
# Corridor provisoire servant seulement à choisir les niveaux de détail à garder,
# jamais à déduire une chaussée ou un itinéraire.
AXIS=LineString([(842386,6519232),(842575,6519228),(842785,6519171),
                 (842993,6519087),(843130,6519004),(843350,6518940),(843563,6518890)])
def validate(name,data):
    if name.endswith('.json'):
        if 'root' not in json.loads(data): raise ValueError('Index invalide')
    elif name.endswith('.b3dm'):
        if data[:4]!=b'b3dm' or len(data)<64 or len(data)!=struct.unpack_from('<I',data,8)[0]:
            raise ValueError('Tuile invalide '+name)
    elif name=='RAF20.tac':
        if hashlib.sha256(data).hexdigest()!=RAF_SHA: raise ValueError('Contrôler la version de RAF20 avant mise à jour')
    else: raise ValueError(name)
class Unavailable(Exception):pass
class Source:
    def __init__(self,online=False,gib=10,limit=8000,interval=.42):
        self.online=online
        self.bytes=0
        self.gib=gib
        self.limit=limit
        self.interval=max(.28,interval)
        self.calls=0
        self.last=0
        self.session=requests.Session()
        self.session.headers.update({'User-Agent':'AtelierLyon/1.0 (local 3d tiles; pilot sector)'})
        self.index=D/'sources.jsonl'
        self.known=set()
        if self.index.is_file():
            for ln in self.index.read_text('utf-8').splitlines():
                if ln.strip():self.known.add(json.loads(ln)['f'])
    def path(self,name):
        if not re.fullmatch(r'RAF20\.tac|tileset\.json|pyramid/(?:tileset\.json|p-\d+\.b3dm)|Tile-[\d-]+/(?:tileset\.json|[mu]-\d+\.b3dm)',name):raise ValueError(name)
        return D/name
    def get(self,name):
        dest=self.path(name)
        if dest.exists() and name in self.known:return dest
        modified=None
        if not dest.exists():
            if not self.online:raise FileNotFoundError(name)
            url=RAF_URL if name=='RAF20.tac' else BASE+name
            for i in range(4):
                if self.calls>=self.limit or self.bytes>=self.gib*2**30:
                    raise Unavailable('Plafond du lot atteint')
                if self.calls%100==0 and shutil.disk_usage(ROOT).free<80*2**30:raise Unavailable('Réserve disque')
                self.calls+=1
                time.sleep(max(0,self.interval+self.last-time.monotonic()))
                self.last=time.monotonic()
                try:
                    r=self.session.get(url,timeout=(12,50))
                    if r.status_code==429:
                        raise Unavailable('Limite de débit atteinte, respecter Retry-After '+r.headers.get('Retry-After',''))
                    r.raise_for_status()
                    modified=r.headers.get('Last-Modified')
                    b=r.content
                    validate(name,b)
                    self.bytes+=len(b)
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    tmp=dest.with_suffix(dest.suffix+'.tmp')
                    tmp.write_bytes(b); tmp.replace(dest)
                    break
                except (requests.RequestException,ValueError) as err:
                    print('Tentative',i+1,name,err,flush=True)
                    if i==3 or (isinstance(err,requests.HTTPError) and r.status_code in (403,404)):raise
                    time.sleep([3,18,60][i])
        else:
            b=dest.read_bytes()
            validate(name,b)
        rec=dict(f=name,sha256=hashlib.sha256(b).hexdigest(),bytes=len(b),
                 retrieved=datetime.now(timezone.utc).isoformat(),updated=modified)
        with self.index.open('a',encoding='utf-8') as fp:
            fp.write(json.dumps(rec)+'\n')
        self.known.add(name)
        if self.calls%25==0:print('Collecte',self.calls,round(self.bytes/2**20),'Mio',name,flush=True)
        return dest
    def parse(self,name):
        return json.loads(self.get(name).read_bytes())['root']
def edges(node):
    w,s,e,n,_,_=node['boundingVolume']['region']
    u,v=L93.transform([math.degrees(x) for x in (w,w,e,e)],[math.degrees(x) for x in (s,n,s,n)])
    return [round(a,2) for a in (min(u),min(v),max(u),max(v))]
def link(name,node):
    uri=node['content']['uri']
    if uri.startswith('../Tile-'):return uri[3:]
    return str(Path(name).parent.as_posix())+'/'+uri
def choose(sector,stage=2):
    if stage==0: return 5
    # Toutes les tuiles racine sont conservées. Les distances se mesurent au couloir pilote.
    d=sector.distance(AXIS)
    rank=4
    for radius in (14500,7700,3900,1950,900,450,190,75):
        if d<radius:rank+=1
    return min(rank,{1:8,2:10,3:11,4:12}[stage])
def plan(source,stage):
    source.get('tileset.json')
    source.get('RAF20.tac')
    name='pyramid/tileset.json'
    root=source.parse(name)
    todo=[(root,0,name,None)]
    entries={}
    for n,level,path,parent in todo:
        uri=link(path,n)
        if uri.endswith('json'):
            path=uri
            n=source.parse(uri)
            uri=link(path,n)
        bounds=edges(n)
        rect=box(*bounds)
        entries[uri]=dict(uri=uri,d=level,bb=bounds,err=n.get('geometricError',0),
                          parent=parent,r=int(rect.distance(AXIS)))
        if level<choose(rect,stage):
            for child in n.get('children',[]):todo.append((child,level+1,path,uri))
    return list(entries.values())
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--stage',type=int,choices=range(5),default=1)
    parser.add_argument('--limit',type=int,default=8000)
    parser.add_argument('--gib',type=float,default=10)
    parser.add_argument('--interval',type=float,default=.42)
    parser.add_argument('--dry',action='store_true')
    args=parser.parse_args()
    C.mkdir(parents=True,exist_ok=True); D.mkdir(parents=True,exist_ok=True)
    s=Source(args.fetch,args.gib,args.limit,args.interval)
    entries=plan(s,args.stage)
    import collections
    print(len(entries),collections.Counter(x['d'] for x in entries),flush=True)
    target=C/('plan%d.json'%args.stage)
    target.write_text(json.dumps(entries,ensure_ascii=False),encoding='utf-8')
    if args.dry:return
    # Priorité aux premiers reliefs de l'ensemble et aux tuiles proches.
    def key(x):
        return ((x['d'] if x['d']<=4 else 5+int(x['r']>300)+int(x['r']>2500)),x['d'],x['r'],x['uri'])
    for item in sorted(entries,key=key):
        s.get(item['uri'])
    print('Fini',s.calls,s.bytes)
if __name__=='__main__':main()
