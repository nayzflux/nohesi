"""Transplant older photographic surveys into precise game coordinates.

Legacy exports rounded the direction before applying it to the full map
coordinate (an error which grows with distance from the local origin).
Reproject a strip from the original sheets whenever this can materially
change its visibility. The remaining small translation/scale is removed
from fitted openings, including observations in the 2023 survey frame.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import pickle
import time

from facade_images import CACHE, WORK, SCALE, write_cache, walls, initialize
import facade_images
from facade_rectify import rectify
import cv2
import numpy as np

CORRECTED=WORK/'realigned-12'
FRAMES=WORK/'frames'


def frames(tile, folder=FRAMES):
    path = folder/f"{tile['key']}.json"
    if not path.exists():
        raise FileNotFoundError(f'Export precise wall frames first: {path}')
    data = json.loads(path.read_bytes())
    return {entry['id']:entry['walls'] for entry in data['models']}


def frame(index,key,wall):
    if key[0]!='models':
        return wall
    faces=index.get(key[1],[])
    if key[2]>=len(faces):
        return None
    dx,dz,p,l,r,b,h,sign,area,street=faces[key[2]]
    if abs(r-l-wall['width'])>.02 or abs(b-wall['base'])>.03 or abs(h-wall['top'])>.03:
        return None
    origin=(l*dx-p*dz,l*dz+p*dx)
    if math.dist(origin,wall['origin'])>6 or math.dist((dx,dz),wall['direction'])>.001:
        return None
    return dict(wall,origin=origin,direction=(dx,dz),width=r-l,street=max(b,street))


def transform(wall,current):
    dx,dz = wall['direction']
    a,b = current['direction']
    x0,z0 = wall['origin']
    x,z = current['origin']
    delta=(x-x0)*dx+(z-z0)*dz
    along=a*dx+b*dz
    depth=(z-z0)*dx-(x-x0)*dz
    return delta,along,depth


def images(path):
    data = pickle.loads(path.read_bytes())
    extra = CORRECTED/path.name
    keys = set()
    if extra.exists():
        realigned=pickle.loads(extra.read_bytes())
        for key,entry in realigned.items():
            if entry:
                data[key]=entry
                keys.add(key)
            else:
                data.pop(key,None)
    return data,keys


def process(path):
    tile=pickle.loads(path.read_bytes())
    index=frames(tile)
    updates={}
    total=0
    peak=0
    stale=0
    for key,building,wall in walls(tile):
        if key[0]!='models':
            continue
        w,h=wall['width'],wall['top']-wall['base']
        if w<2 or h<2.5 or w*h>30000:
            continue
        real=frame(index,key,wall)
        if not real:
            stale+=1
            updates[key]=None
            continue
        delta,_,depth=transform(wall,real)
        total+=1
        peak=max(peak,abs(delta))
        if abs(depth)<.16 and abs(delta)<.19 and (wall.get('record') or building['common'].get('photographed')):
            continue
        pic,mask,used=rectify(facade_images.city,real['origin'],real['direction'],
                              real['width'],real['base'],real['top'],real['facing'],real['reach'],SCALE)
        if not used or cv2.countNonZero(mask)<.12*mask.size:
            updates[key]=None
            continue
        encoded=cv2.imencode('.png',np.dstack((pic,mask)),[cv2.IMWRITE_PNG_COMPRESSION,1])[1]
        updates[key]=(encoded.tobytes(),used)
    write_cache(CORRECTED/path.name,updates)
    return total,peak,len(updates),sum(bool(v) for v in updates.values()),stale


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--tiles',type=int,nargs='+')
    args=parser.parse_args()
    CORRECTED.mkdir(exist_ok=True,parents=True)
    paths=sorted(CACHE.glob('*.pkl'),key=lambda p:abs(int(p.stem)))
    if args.tiles:
        paths=[p for p in paths if int(p.stem) in args.tiles]
    if args.resume:
        paths=[p for p in paths if not (CORRECTED/p.name).exists()]
    start=time.monotonic()
    total=changed=kept=stale=0
    peak=0
    with ProcessPoolExecutor(args.jobs,initializer=initialize) as pool:
        for i,(n,r,m,k,bad) in enumerate(pool.map(process,(WORK/'survey'/p.name for p in paths)),1):
            total+=n
            peak=max(peak,r)
            changed+=m
            kept+=k
            stale+=bad
            if i==1 or not i%100 or i==len(paths):
                print(f'{i}/{len(paths)} tiles, {kept}/{changed} revised of {total}, '
                      f'stale {stale}, max shift {peak:.3f}m, {time.monotonic()-start:.1f}s',flush=True)


if __name__=='__main__':
    main()
