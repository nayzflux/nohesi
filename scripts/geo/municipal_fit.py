"""Join 2018 CityGML solids to the current road-aware building inventory.

The decision is made for a connected component, never a building centre or
a convex hull. Every affected outline must agree and stream in the same
sector. Preserve recent setbacks, piers, courtyards, occupied neighbours,
named sites and the dedicated municipal or campus reconstructions.
"""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import pickle
import re
import sys
import time

from municipal_shapes import MUNICIPAL, SOLIDS, communes, solids
from facade_common import ROOT
sys.path.insert(0,str(ROOT/'scripts'))
from roof_source import block, footprint_key, np, source
import shapely as geo
from shapely import Polygon
from shapely.errors import GEOSException

GROUPS=MUNICIPAL/'groups'
ASSETS=ROOT/'src/map'


def surface(rings):
    outline=[np.asarray(path).reshape((-1,2))*.1 for path in rings]
    return Polygon(outline[0],outline[1:])


def union(shapes):
    return geo.union_all(shapes) if len(shapes)>1 else shapes[0]


def replacement_keys():
    data=(ASSETS/'campus-owners.js').read_text(encoding='utf8')
    return {int(key):set(map(int,values.split(',')))
            for key,values in re.findall(r'(-?\d+)\s*:\s*\[([\d,\s]+)\]',data)}


def grid():
    tiles=source('tiles')
    volumes=source('volumes')
    exclusive=replacement_keys()
    plans,members=[],[]
    for key in sorted(tiles):
        groups=block(tiles,key)[3]
        known=set(map(int,block(volumes,key)))|exclusive.get(key,set())
        for i,row in enumerate(groups):
            h,_,_,rings=row[:4]
            shape=surface(rings)
            usable=shape.is_valid and shape.area>=8
            if not usable:
                shape=geo.make_valid(shape)
            if shape.is_empty:
                continue
            ident=footprint_key(rings)
            protected=not usable or ident in known or bool(any(row[4:])) or h>455
            plans.append(shape)
            members.append((key,i,ident,h*.1,protected))
    return geo.STRtree(plans),members


def existing():
    # Keep a guard against annexes omitted from the OSM data but present
    # in the old city mesh. Roof triangles retain the interior courts.
    path=MUNICIPAL/'existing.pkl'
    check=max((ASSETS/'models.js').stat().st_mtime,Path(__file__).stat().st_mtime)
    if path.exists() and path.stat().st_mtime>=check:
        plans=pickle.loads(path.read_bytes())
    else:
        models=source('models')
        plans=[]
        for key in models:
            for bridge,xyz,indices in block(models,key):
                if bridge:
                    continue
                q=np.asarray(xyz).reshape(-1,3)
                p=q[np.array(indices).reshape(-1,3)]
                roof=(p[:,:,1].mean(axis=1)>q[:,1].min()+8)
                projected=p[roof][:,:,[0,2]]*.1
                if not projected.size:
                    continue
                parts=geo.polygons(projected)
                parts=parts[geo.area(parts)>.02]
                if not len(parts):
                    continue
                plans.append(union(parts))
        path.write_bytes(pickle.dumps(plans,protocol=5))
    return geo.STRtree(plans)


def outline(vertices,faces):
    on_ground=[]
    for kind,rings in faces:
        if kind!='G':
            continue
        paths=[vertices[list(loop)][:,[0,2]] for loop in rings]
        poly=Polygon(paths[0],paths[1:])
        if not poly.is_valid:
            poly=geo.make_valid(poly)
        if poly.area>.04:
            on_ground.append(poly)
    return union(on_ground) if on_ground else None


def touching(tree,shape,min_area=1.5):
    idx=tree.query(shape)
    if not len(idx):
        return []
    found=geo.area(geo.intersection(shape,tree.geometries[idx]))
    return [(int(i),float(a)) for i,a in zip(idx,found) if a>min_area]


def match(data,tree,members,original):
    stats=Counter()
    shapes={}
    links=defaultdict(set)
    sources=defaultdict(set)
    for name,(xyz,faces) in data.items():
        stats['solids']+=1
        if not 3.2<np.ptp(xyz[:,1])<61 or len(xyz)>1500:
            continue
        try:
            p=outline(xyz,faces)
            if not p or not 11<p.area<29000 or not p.is_valid:
                continue
            if (max(p.bounds[2]-p.bounds[0],p.bounds[3]-p.bounds[1])>178
                    or p.bounds[0]<-5760 or p.bounds[1]<-5760
                    or p.bounds[2]>7200 or p.bounds[3]>7680):
                continue
            candidates=touching(tree,p)
        except GEOSException:
            stats['invalid']+=1
            continue
        for i,area in candidates:
            if area>.38*min(p.area,tree.geometries[i].area):
                links[name].add(i)
                sources[i].add(name)
                shapes[name]=p
        if name in shapes:
            stats['links']+=1
    used=set()
    groups=[]
    for name in sorted(shapes):
        if name in used:
            continue
        todo,items,owners={name},set(),set()
        while todo:
            k=todo.pop()
            items.add(k)
            for i in links[k]:
                owners.add(i)
                todo.update(sources[i]-items)
        used.update(items)
        ids=sorted(items)
        matched=[members[i] for i in sorted(owners)]
        tile=matched[0][0]
        if len(owners)>24 or len(ids)>20 or any(m[0]!=tile or m[4] for m in matched):
            stats['protected']+=1
            continue
        a=union([shapes[k] for k in ids])
        b=union([tree.geometries[i] for i in sorted(owners)])
        if abs(a.area-sum(shapes[k].area for k in ids))>max(.7,a.area*.017):
            stats['overlap']+=1
            continue
        common=a.intersection(b).area
        if min(common/a.area,common/b.area)<.837 or a.area<41:
            stats['area']+=1
            continue
        if a.difference(b.buffer(1.7)).area>max(1.1,a.area*.012) or b.difference(a.buffer(1.7)).area>max(1.1,b.area*.023):
            stats['distance']+=1
            continue
        if any(m not in owners and area>max(1.6,min(a.area,tree.geometries[m].area)*.037)
               for m,area in touching(tree,a)) or touching(original,a,1.8):
            stats['occupied']+=1
            continue
        # The authoritative simulation checks neighbouring sectors within
        # 100 m of the car. A compound must fit inside this lookup radius.
        i=round(tile/1000)
        j=tile-i*1000
        if any(not (i*240-92<=x<=(i+1)*240+92 and j*240-92<=z<=(j+1)*240+92)
               for x,z in [(a.bounds[0],a.bounds[1]),(a.bounds[2],a.bounds[3])]):
            stats['reach']+=1
            continue
        groups.append((tile,matched,ids))
        stats['blocks']+=1
        stats['eligible']+=len(ids)
    return groups,stats


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('communes',nargs='*')
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    GROUPS.mkdir(exist_ok=True,parents=True)
    begun=time.monotonic()
    tree,members=grid()
    print(len(members),'locations',flush=True)
    original=existing()
    print(len(original.geometries),'original meshes',flush=True)
    total=Counter()
    changed=max(Path(__file__).stat().st_mtime,*(p.stat().st_mtime for p in
          (ASSETS/'tiles.js',ASSETS/'models.js',ASSETS/'volumes.js',ASSETS/'campus-owners.js')))
    for part in args.communes or communes():
        path=GROUPS/(part+'.pkl')
        if args.resume and path.exists() and path.stat().st_mtime>=max(changed,(SOLIDS/path.name).stat().st_mtime):
            groups,stats=pickle.loads(path.read_bytes())
        else:
            groups,stats=match(solids(part),tree,members,original)
            temp=path.with_suffix('.partial')
            temp.write_bytes(pickle.dumps((groups,stats),protocol=5))
            temp.replace(path)
        total.update(stats)
        print(part,len(groups),dict(stats),f'{time.monotonic()-begun:.1f} s',flush=True)
    print(dict(total))


if __name__=='__main__':
    main()
