"""Read the 2023 survey inside an OSM site polygon from a local game-frame inventory.

The input pickle, generated locally, contains (regions, buildings). Tuples
begin with a Shapely geometry and stable area id. Use --priority with ids
to put a few building envelopes first, then all the other walls and finally
the remainder of the site. No coordinates or building ids are built in.

Without --fetch the report is a lower bound if sector indexes are missing.
--fetch --index-only retrieves only the sector indexes, for budgeting.
"""
import argparse
from collections import Counter
import csv
import math
import pickle
from pathlib import Path
import shutil
import time
from mesh_tiles import BudgetExhausted, MeshCity
import shapely
import numpy as np


def read_region(path, ident, margin, priority, catalogue=None):
    regions, buildings = pickle.loads(path.read_bytes())
    original = next(shape for shape, item, *_ in regions if item == ident)
    footprint = original.buffer(margin)
    interests = {}
    envelopes = []
    for shape, item, *_ in buildings:
        if not shape.intersects(footprint):
            continue
        if not catalogue and item in priority:
            interests[item]=shape.buffer(7)
        envelopes.append(shape.boundary.buffer(7))
    if catalogue:
        with catalogue.open(encoding='utf-8-sig',newline='') as stream:
            for row in csv.DictReader(stream):
                key=int(row['id'])
                if key not in priority: continue
                radius=math.hypot(float(row['width']),float(row['depth']))*.5+7
                x,z=float(row['x']),float(row['z'])
                interests[key]=shapely.box(x-radius,z-radius,x+radius,z+radius)
    return footprint, [interests[k] for k in priority], shapely.union_all(envelopes)


def keys(city, site, levels):
    footprint, first, buildings = site
    x, z, r, b = footprint.bounds
    alt = city.frame.geoid(4.83365+(x+r)/155600, 45.7578-(z+b)/222280)
    sectors = {}
    for items in city.index.values():
        for key, rect in items.items():
            a,c,u,v = rect
            if u>=x and a<=r and v>=z and c<=b:
                sectors[key] = rect
    present = {p.relative_to(city.store.path).as_posix()
               for p in city.store.path.glob('Tile-*/*.b3dm')}
    missing = Counter()
    leaves = {}
    for name, rect in sorted(sectors.items()):
        if not footprint.intersects(shapely.box(*rect)):
            continue
        try:
            index = city.sector(name)
        except FileNotFoundError:
            missing['sector'] += 1
            continue
        for key,(a,c,u,v,y0,y1) in index:
            if y0>levels[1]+alt+1 or y1<levels[0]+alt-1:
                continue
            leaves[key] = a,c,u,v
    if not leaves:
        return [], missing
    boxes = shapely.box(*np.array(list(leaves.values())).T)
    inside = shapely.intersects(footprint, boxes)
    urgent = np.full(len(boxes),len(first))
    for i,polygon in reversed(list(enumerate(first))):
        urgent[shapely.intersects(polygon,boxes)]=i
    structural = shapely.intersects(buildings, boxes)
    queue = []
    for i, name in enumerate(leaves):
        if not inside[i]:
            continue
        category = int(urgent[i]) if urgent[i]<len(first) else len(first)+int(not structural[i])
        if name in present:
            missing['cached'] += 1
        else:
            missing['priority' if category<len(first) else 'walls' if structural[i] else 'other'] += 1
            queue.append((category, name))
    queue.sort()
    return queue, missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory',type=Path,required=True)
    parser.add_argument('--region',type=int,required=True)
    parser.add_argument('--margin',type=float,default=15.)
    parser.add_argument('--levels',type=float,nargs=2,required=True)
    parser.add_argument('--priority',type=int,nargs='+',default=[])
    parser.add_argument('--catalogue',type=Path,help='CSV with id,x,z,width,depth for ordered priorities')
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--index-only',action='store_true')
    parser.add_argument('--requests',type=int,default=100)
    parser.add_argument('--megabytes',type=int,default=100)
    parser.add_argument('--reserve-gb',type=float,default=10)
    parser.add_argument('--interval',type=float,default=.50)
    args=parser.parse_args()
    site=read_region(args.inventory,args.region,args.margin,args.priority,args.catalogue)
    city=MeshCity(fetch=args.fetch,requests_limit=args.requests)
    store=city.store
    store.interval=max(.5,args.interval)
    store.max_download=min(store.max_download,args.megabytes*1_000_000)
    if args.fetch and shutil.disk_usage(store.path).free < args.reserve_gb*1e9:
        raise BudgetExhausted('Insufficient free space')
    queue, inventory = keys(city,site,args.levels)
    print(f'{site[0].area/1e6:.3f} km2', dict(inventory), len(queue), 'pending',
          store.calls, 'requests', round(store.downloaded/1e6,2), 'MB', flush=True)
    if not args.fetch or args.index_only:
        return
    start=time.monotonic()
    for i,(category,name) in enumerate(queue,1):
        if (city.store.path/name).exists():
            continue
        if i%20 == 1 and shutil.disk_usage(store.path).free < args.reserve_gb*1e9:
            raise BudgetExhausted('Insufficient free space')
        store.read(name)
        if i%100==0 or i==len(queue) or category!=queue[i][0]:
            label=(args.priority+['walls','remaining'])[category]
            print(f'{i}/{len(queue)} leaves covered, group {label}, {store.calls} requests, '
                  f'{store.downloaded/1e6:.1f} MB, {time.monotonic()-start:.1f} s',flush=True)


if __name__ == '__main__':
    main()
