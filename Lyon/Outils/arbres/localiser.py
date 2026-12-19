"""Inspect the nearest tree poses, their placement source and optional botanical record."""
from pathlib import Path
import argparse,heapq,math,json
from sources import CACHE,DATA,load
from territoire_sources import features

def nearby(e,n,radius=25.,count=5):
    root=CACHE/'metropole'
    sources=[CACHE/'instances.json']
    for x in range(math.floor((e-radius)/500)*500,math.floor((e+radius)/500)*500+1,500):
        for y in range(math.floor((n-radius)/500)*500,math.floor((n+radius)/500)*500+1,500):
            sources.append(root/f'E{x}_N{y}.json')
    matches=[]
    for src in sources:
        if not src.is_file():continue
        for t in load(src):
            d=math.hypot(e-t['e'],n-t['n'])
            if d>radius:continue
            item={k:t[k] for k in ('id','e','n','h','hauteur','rayon','genre','origine')}
            item.update(distance_m=round(d,3),fichier=str(src.relative_to(CACHE).as_posix()))
            if t.get('essence'):item['essence']=t['essence']
            if t.get('source_id'):item['source_id']=t['source_id']
            if t.get('pcrs'):item['pcrs']=t['pcrs']
            if t.get('alignement'):item['alignement']=t['alignement']
            if t.get('parc'):item['parc']=True
            item['position_estimee']=t['origine'] in ('cosia+mns','ortho+mns')
            matches.append(item)
    return heapq.nsmallest(count,matches,key=lambda t:t['distance_m'])

def details(items):
    for pilot in (True,False):
        pending={'alignements':{},'pcrs':{}}
        for t in items:
            if (t['fichier']=='instances.json')!=pilot:continue
            uid=t.get('source_id','')
            aid=t.get('alignement') or (int(uid[1:]) if uid.startswith('A') else None)
            pid=t.get('pcrs') or (int(uid[1:]) if uid.startswith('P') else None)
            if aid:pending['alignements'][aid]=t
            if pid:pending['pcrs'][pid]=t
        for layer,wanted in pending.items():
            if not wanted:continue
            key='identifiant' if layer=='alignements' else 'gid' if pilot else 'idobjetvecteur'
            records=load(DATA/(layer+'.geojson'))['features'] if pilot else features(layer)
            for record in records:
                props=record['properties']
                k=props[key]
                if k in wanted:
                    entry=wanted.pop(k)
                    entry[layer]=dict(id=k,geometrie=record['geometry'],attributs=props)
                if not wanted:break
            if wanted:raise ValueError(f'Source {layer} modifiée, contrôler les identifiants {list(wanted)}')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    q=p.add_mutually_exclusive_group(required=True)
    q.add_argument('--xy',type=float,nargs=2,metavar=('EST','NORD'))
    q.add_argument('--wgs84',type=float,nargs=2,metavar=('LONGITUDE','LATITUDE'))
    p.add_argument('--rayon',type=float,default=25.)
    p.add_argument('--nombre',type=int,default=5)
    p.add_argument('--details',action='store_true')
    a=p.parse_args()
    if not 0<a.rayon<=2000 or not 1<=a.nombre<=100: p.error('Rayon de 0 à 2 000 m, 1 à 100 résultats.')
    if a.xy:e,n=a.xy
    else:
        from pyproj import Transformer
        e,n=Transformer.from_crs(4326,2154,always_xy=True).transform(*a.wgs84,errcheck=True)
    matches=nearby(e,n,a.rayon,a.nombre)
    if a.details:details(matches)
    print(json.dumps(matches,ensure_ascii=False,indent=2))

