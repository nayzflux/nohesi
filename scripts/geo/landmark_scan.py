"""Fetch only the 2023 photomesh leaves crossing a CityGML landmark.

Run from the repository root with Python 3.11, Shapely 2.1+ and the
dependencies of mesh_tiles.py. To populate an empty cache:
python scripts/geo/landmark_extra.py
python scripts/geo/landmark_scan.py --fetch --requests 6000
python scripts/geo/landmark_scan.py --surroundings

Source: Métropole de Lyon, Photomaillage 3D 2023, Licence Ouverte 2.0.
https://www.data.gouv.fr/datasets/photomaillage-3d-de-la-metropole-de-lyon
Explicit --fetch enables downloads into the shared mesh cache. The default
works offline. Intermediate face clouds remain on the working drive.
"""
import argparse
import base64
import json
import math
import os
import zlib

from mesh_tiles import CACHE, MeshCity, Store, ROOT, np
import shapely as sh
from landmark_address import DISTRICTS

WORK = CACHE.parent / 'landmark'
BUDGET = 8_100_000_000
DEFAULT = [16,45,311,27,25,56,55,57,58,13,297,6,46,49,43,4,10,128,
           62,64,123,66,5,7,87,59,69,299,300,309,44,52,
           1003,1018,1061,1030,1068,1017,1310,
           1054,1304,1305,1029,1298,1307,1236,1278,1041,1036,1088,1047,1008,
           1401,1402,1403,1404,1405,1406,*sorted([1413,*DISTRICTS])]


# Resolve measured relief in front of very simplified CityGML façades.
# This second pass reuses exactly the same leaves. No extra network traffic.
EXPANDED = [56,16,45,46,311]


def models():
    items=[]
    for filename in ['monuments.js','landmark-extra.js']:
        folder=WORK if filename=='landmark-extra.js' and os.environ.get('LYON_LANDMARK_STAGE')=='1' else ROOT/'src/map'
        js = (folder / filename).read_text(encoding='utf-8')
        items.extend(json.loads(zlib.decompress(base64.b64decode(js.split('"')[1]))))
    return {i:(np.asarray(p).reshape(-1,3)*.1,np.asarray(f).reshape(-1,3))
            for i,p,f in items}


def footprint(v,f):
    tri = v[f][:,:,[0,2]]
    polys = sh.polygons(tri)
    # Project actual triangles, preserving courtyards and colonnades.
    return sh.union_all(polys[sh.area(polys)>.001],grid_size=.05)


def candidates(city,area,base,top):
    xmin,zmin,xmax,zmax = area.bounds
    names = {}
    for i in range(math.floor(xmin/128),math.floor(xmax/128)+1):
        for j in range(math.floor(zmin/128),math.floor(zmax/128)+1):
            names.update(city.index.get((i,j),{}))
    offset=city.frame.geoid(4.83365+xmin/77800,45.7578-zmin/111140)
    sh.prepare(area)
    for name,bounds in sorted(names.items()):
        if not area.intersects(sh.box(*bounds)):
            continue
        for key,(a,b,c,d,lo,hi) in city.sector(name):
            if hi<base+offset-1 or lo>top+offset+1:
                continue
            if area.intersects(sh.box(a,b,c,d)):
                yield key


def scan(city,keys,area,base,top):
    points,colors=[],[]
    for key in keys:
        for v,f,uv,image in city.parts(key):
            tri=v[f]
            x,y,z=tri.mean(axis=1).T
            use=(y>base)&(y<top)&sh.contains_xy(area,x,z)
            if not np.any(use):
                continue
            coords=uv[f[use]].mean(axis=1)
            w,h=image.shape[1],image.shape[0]
            ix,iy=np.clip(coords*[w,h],0,[w-1,h-1]).astype(int).T
            points.append(tri[use])
            colors.append(image[iy,ix,::-1])
    if not points:
        raise ValueError('No photomesh within the CityGML envelope')
    return np.concatenate(points),np.concatenate(colors)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ids',type=int,nargs='*')
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--interval',type=float,default=.51,help='minimum delay between network requests, seconds')
    parser.add_argument('--requests',type=int,default=800)
    parser.add_argument('--max-mb',type=int,default=BUDGET//1_000_000)
    parser.add_argument('--index-only',action='store_true')
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--surroundings',action='store_true',
                        help='extend the local buffer for sculpted façades, offline')
    args=parser.parse_args()
    WORK.mkdir(exist_ok=True,parents=True)
    # Include any bootstrap requests in both budgets and the throttle.
    store=Store(CACHE,args.fetch and not args.surroundings,args.requests)
    store.interval=max(.51,args.interval)
    store.max_download=min(BUDGET,args.max_mb*1_000_000)
    for name in ['RAF20.tac','root.json','pyramid/tileset.json']:
        store.read(name)
    city=MeshCity()
    city.store=store
    catalogue=models()
    unique=set()
    for ident in args.ids or (EXPANDED if args.surroundings else DEFAULT):
        out=WORK/f'{ident}.npz'
        if args.surroundings:
            with np.load(out) as raw:
                keys=raw['keys'].tolist()
            v,f=catalogue[ident]
            area=footprint(v,f).buffer(9.)
            tri,rgb=scan(city,keys,area,v[:,1].min()-1.,v[:,1].max()+6.)
            np.savez_compressed(WORK/f'outer-{ident}.npz',tri=tri.astype('f4'),rgb=rgb,keys=keys)
            print(f'{ident}: {len(tri):,} extended faces',flush=True)
            continue
        if out.exists() and not args.refresh and not args.index_only:
            continue
        v,f=catalogue[ident]
        area=footprint(v,f).buffer(1.75)
        base=v[:,1].min()+.3
        top=v[:,1].max()+6.
        keys=sorted(set(candidates(city,area,base,top)))
        missing=sum(not (CACHE/key).exists() for key in keys)
        unique.update(keys)
        print(f'{ident}: {len(keys)} leaves, {missing} missing, '
              f'{len(unique)} unique, {store.calls} calls, {store.downloaded:,} B', flush=True)
        if args.index_only:
            continue
        tri,color=scan(city,keys,area,base,top)
        np.savez_compressed(out,tri=tri.astype('f4'),rgb=color,keys=keys)
        print(f'{ident}: {len(tri):,} source faces',flush=True)
    print(f'{store.calls} requests, {store.downloaded:,} B fetched')


if __name__=='__main__':
    main()
