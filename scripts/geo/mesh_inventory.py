"""Budget the public photomesh jointly for heritage and road-facing walls.

python -B scripts/geo/mesh_inventory.py --districts 69381 69385
Use --fetch-index to cache missing sector JSON, never actual imagery here.
All missing-leaf counts are lower bounds if some indexes are unavailable.
"""
import argparse
from collections import Counter
from functools import lru_cache
import math
import pickle
from types import SimpleNamespace

from mesh_tiles import CACHE, WORK, MeshCity
from mesh_survey import candidates
from mesh_rectify import corridor
from heritage_sources import inventory, suburbs
import shapely
import numpy as np


def targets(city, sites, districts):
    shapes=[s['geometry'].buffer(18 if s['geometry'].geom_type=='Point' else 6)
            for s in sites] + list(districts.values())
    index=shapely.STRtree(shapes)
    needed=[set() for _ in shapes]
    missing=[set() for _ in shapes]
    sectors={k:rect for row in city.index.values() for k,rect in row.items()}
    for name,rect in sorted(sectors.items()):
        which=index.query(shapely.box(*rect),predicate='intersects')
        if not len(which): continue
        try:
            sector=city.sector(name)
        except FileNotFoundError:
            for i in which: missing[i].add(name)
            continue
        boxes=shapely.box(*np.array([b[:4] for k,b in sector]).T)
        for a,b in zip(*index.query(boxes,predicate='intersects')):
            needed[b].add(sector[a][0])
    return needed,missing


def keys(shape, margin=130):
    x,z,r,b=shape.buffer(margin).bounds
    for u in range(math.floor(x/240),math.floor(r/240)+1):
        for v in range(math.floor(z/240),math.floor(b/240)+1):
            key=u*1000+v
            if (WORK/'survey'/f'{key}.pkl').exists(): yield key


def fronts(city, shape, known, threshold, tiles=None):
    args=SimpleNamespace(priorities=True,tiles=list(tiles if tiles is not None else keys(shape)),focus=None,
        ids=None,footprints=False,width=3.2,height=3.5,prefer_gaps=True,
        distributed=False,threshold=threshold,precise=True,min_shift=0,per_tile=None)
    shapely.prepare(shape)
    for tile,queue in candidates(args):
        path=CACHE/'walls'/f'{tile}.pkl'
        views=pickle.loads(path.read_bytes()) if path.exists() else {}
        for score,key,w in queue:
            origin=corridor(w['origin'],w['direction'],w['facing'],w['center'])
            x,z=origin
            dx,dz=w['direction']
            m=.5*w['width']
            if not shapely.contains_xy(shape,x+m*dx,z+m*dz): continue
            if key in views:
                yield tile,key,score,'observed',set(),w
                continue
            try:
                leaves=city.candidates(origin,(dx,dz),w['width'],w['base'],
                                       w['top'],w['facing'],w['reach']+.75)
                absent=set(leaves)-known
            except FileNotFoundError:
                yield tile,key,score,'unknown',set(),w
                continue
            yield tile,key,score,'pending' if absent else 'covered',absent,w


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--districts',nargs='+',default=[])
    parser.add_argument('--fetch-index',action='store_true')
    parser.add_argument('--requests',type=int,default=1000)
    parser.add_argument('--threshold',type=float,default=100)
    args=parser.parse_args()
    city=MeshCity(fetch=args.fetch_index,requests_limit=args.requests)
    city.store.max_download=150_000_000
    city.store.interval=.5
    city.sector=lru_cache(maxsize=384)(city.sector)
    known={p.relative_to(CACHE).as_posix() for p in CACHE.glob('Tile-*/*.b3dm')}
    sites=list(inventory())
    bounds=suburbs() if args.districts else {}
    districts={i:bounds[i] for i in args.districts}
    needed,missing=targets(city,sites,districts)
    print(city.store.calls,'requests,',city.store.downloaded,'bytes',flush=True)
    def report(label,ids):
        leaves=set().union(*(needed[i] for i in ids))
        holes=set().union(*(missing[i] for i in ids))
        full=sum(bool(needed[i]) and not missing[i] and needed[i]<=known for i in ids)
        covered=sum(bool(needed[i]&known) for i in ids)
        print(label,len(ids),'sites,',full,'complete,',covered,'at least partial,',
              len(leaves),'leaves,',len(leaves-known),'missing,',len(holes),
              'unknown sectors touching',sum(bool(missing[i]) for i in ids),'sites',flush=True)
        return leaves-known
    heritage=report('Heritage',range(len(sites)))
    for j,(key,shape) in enumerate(districts.items()):
        report(key+' heritage',[i for i,r in enumerate(sites) if r['insee']==key])
        report(key,[j+len(sites)])
        stats=Counter()
        names=set()
        deficits=Counter()
        scores=0
        for tile,ident,score,status,absent,wall in fronts(city,shape,known,args.threshold):
            stats[status]+=1
            names.update(absent)
            if status=='pending':
                previous=(wall.get('record') or {}).get('state','absent')
                deficits[previous]+=1
                if previous!='seen': scores+=score
        print(key,'street walls',dict(stats),len(names),'missing leaves,',
              len(names&heritage),'shared with heritage',flush=True)
        print(key,'2018 states of pending walls',dict(deficits),
              'unmeasured walls/leaf',round((stats['pending']-deficits['seen'])/max(len(names),1),3),
              'priority/leaf',round(scores/max(len(names),1)),flush=True)


if __name__=='__main__':
    main()
