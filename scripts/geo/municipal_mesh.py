"""Compile the LoD2 solids of the other playable communes.

Keep the accepted models as indexed meshes. A connected component is a
single replacement, with no change to any original survey indices. The
first step writes candidates for scripts/municipal-road.mjs. Only publish
the final map with --publish after measuring road clearance.
"""
import argparse
import base64
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import pickle
import re
import time
import zlib

from municipal_fit import ASSETS, GROUPS, MUNICIPAL, block, communes, solids, source
from roof_source import Patch, cv, np
from roof_geometry import plan
import shapely as geo
from shapely.errors import GEOSException

MESHES=MUNICIPAL/'meshes'
CANDIDATES=MUNICIPAL/'candidates.js'
ROAD=MUNICIPAL/'road.json'
TARGET=ASSETS/'municipal.js'


def triangles(vertices,loops):
    """Triangulate on the dominant plane. No fans through a concavity or court.

    Choose a projection before snapping, since two survey points can round
    onto a single axis. GEOS reuses the constrained vertices. Restore the
    outward orientation in the original (right-handed) coordinate system.
    """
    loop=loops[0]
    if len(loops)==1 and len(loop)==3:
        return [loop]
    u=v=w=0
    a,b,c=vertices[loop[-1]]
    for i in loop:
        x,y,z=vertices[i]
        u+=(b-y)*(c+z)
        v+=(c-z)*(a+x)
        w+=(a-x)*(b+y)
        a,b,c=x,y,z
    n=(u,v,w)
    axis=max(range(3),key=lambda j:abs(n[j]))
    if abs(n[axis])<1e-8:
        return []
    p=(axis+1)%3
    q=(axis+2)%3
    projected=[[(vertices[i][p],vertices[i][q]) for i in ring] for ring in loops]
    sign=1 if n[axis]>0 else -1

    def turn(a,b,c):
        return sign*((b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]))

    if len(loops)==1 and len(loop)==4:
        a,b,c,d=projected[0]
        first=min(turn(a,b,c),turn(c,d,a))
        second=min(turn(a,b,d),turn(b,c,d))
        if max(first,second)>1e-10:
            i,j,k,m=loop
            return [(i,j,k),(i,k,m)] if first>=second else [(i,j,m),(j,k,m)]
    shape=geo.Polygon(projected[0],projected[1:])
    if not shape.is_valid:
        shape=geo.make_valid(shape)
    names={pt:i for path,ring in zip(projected,loops) for pt,i in zip(path,ring)}
    result=geo.constrained_delaunay_triangles(shape)
    coords=geo.get_coordinates(result)
    ids=[]
    for i in range(0,len(coords),4):
        a,b,c=tuple(coords[i]),tuple(coords[i+1]),tuple(coords[i+2])
        if turn(a,b,c)<0:
            b,c=c,b
        ids.append((names[a],names[b],names[c]))
    return ids


def mesh(vertices,faces):
    # Weld equal decimetre points on every face with the same lookup.
    # A degenerate seam after snapping must not leave a one-face glint.
    points=vertices.tolist()
    indices=[]
    for _,rings in faces:
        indices.extend(triangles(points,rings))
    if not indices:
        return
    xyz,lookup=np.unique(np.rint(vertices*10).astype('i'),axis=0,return_inverse=True)
    corners=lookup.reshape(-1)[np.asarray(indices)]
    values=xyz[corners].astype('i8')
    normal=np.cross(values[:,1]-values[:,0],values[:,2]-values[:,0])
    corners=corners[(normal!=0).any(1)]
    if not len(corners):
        return
    _,order=np.unique(np.sort(corners,axis=1),axis=0,return_index=True)
    corners=corners[np.sort(order)]
    active,indices=np.unique(corners,return_inverse=True)
    return xyz[active],indices.reshape(-1,3)


def paired(mesh):
    """Check all face joins, resolving measured T-junctions without welding across a court."""
    xyz,indices=mesh
    counts=Counter()
    for a,b,c in indices.tolist():
        for i,j in [(a,b),(b,c),(c,a)]:
            counts[(i,j) if i<j else (j,i)]+=1
    edges={e for e,n in counts.items() if n%2}
    if not edges:
        return True
    # Short subedges A-M-B on one side of A-B are common. Up to 0.1 m
    # lateral variation is possible after the game coordinates are rounded.
    p=xyz.astype('d')
    for a,b in sorted(edges,key=lambda e:-np.linalg.norm(p[e[0]]-p[e[1]])):
        if (a,b) not in edges:
            continue
        v=p[b]-p[a]
        d=v@v
        for i,j in list(edges):
            if a not in (i,j):
                continue
            m=i if j==a else j
            u=p[m]-p[a]
            t=(u@v)/d
            if 0<t<1 and np.linalg.norm(u-t*v)<1.07:
                edges.remove((a,b))
                edges.remove((i,j))
                e=(min(b,m),max(b,m))
                edges.symmetric_difference_update([e])
                break
    return not edges


def evidence(model):
    """Re-check the rendered roof against the 2023 survey, retaining a test grid."""
    xyz,corners=model
    points=xyz*.1
    frame=Patch(points[:,[0,2]],.5,pad=1.)
    if frame.w*frame.h>200000:
        return 'extent'
    res=plan(frame,points,corners)
    if res is None:
        return 'empty'
    planes,top,labels,_,_=res
    interior=cv.erode((labels>0).astype('B'),np.ones((3,3),'B'))
    row,col=np.nonzero(interior)
    if len(row)<30:
        return 'small'
    # Define a global split in half-metre cells so adjacent volumes that
    # share an edge cannot learn from one another's check pixels.
    test=(row+round(frame.z*2)+2*(col+round(frame.x*2)))%5==0
    measured=frame.get(True)[row,col]
    observed=measured>0
    use=(~test)&observed
    if use.sum()<max(18,.60*(~test).sum()):
        return 'missing'
    rendered=top[row,col]
    dz=measured*.01-rendered
    delta=np.abs(dz[use])
    if np.median(delta)>1.05 or np.mean(delta>2.65)>.18 or np.mean(delta>5)>.102:
        return 'changed'
    # A good global median may hide a demolished wing. Reject the
    # component if even one substantial surface has no contemporary match.
    ids=labels[row[use],col[use]]
    size=np.bincount(ids,minlength=len(planes))
    bad=np.bincount(ids,weights=delta>2.5,minlength=len(planes))
    if ((bad>.60*size)&(size>np.maximum(90,.036*len(delta)))).any():
        return 'wing'
    evaluation=np.abs(dz[test&observed])
    return dict(panels=len(planes)-1, checks=len(evaluation),
                error_cm=round(100*evaluation.sum()),within=int((evaluation<=1).sum()))


def compile_meshes(area):
    data=solids(area)
    groups,_=pickle.loads((GROUPS/(area+'.pkl')).read_bytes())
    summary=Counter()
    accepted=[]
    for tile,matched,ids in groups:
        models=[]
        for name in ids:
            try:
                model=mesh(*data[name])
            except (GEOSException,KeyError,ValueError):
                summary['invalid']+=1
                break
            if model is None or not paired(model):
                summary['seam']+=1
                break
            if np.ptp(model[0][:,1])>=520:
                summary['tower']+=1
                break
            metrics=evidence(model)
            if isinstance(metrics,str):
                summary[metrics]+=1
                break
            xyz,indices=model
            models.append((name,[0,xyz.ravel().tolist(),indices.ravel().tolist()],metrics))
        else:
            accepted.append((tile,matched,models))
            summary['accepted']+=len(models)
    return accepted,summary


def packed(value):
    return base64.b64encode(zlib.compress(json.dumps(value,separators=(',',':')).encode(),9)).decode()


def assemble(entries,exclusions):
    originals=source('models')
    # Preserve stable ids from previous surveys. No change of owner without
    # suppressing every participant of its original connected component.
    selected=defaultdict(list)
    occupied=set()
    stats=Counter()
    for area,(groups,_) in entries.items():
        for key,owners,models in groups:
            if any((key,m[1]) in occupied or m[1] in exclusions.get(str(key),[]) for m in owners):
                stats['conflict']+=1
                continue
            selected[key].append((area,owners,models))
            occupied.update((key,m[1]) for m in owners)
    result={}
    for key,items in sorted(selected.items()):
        owners,shapes,ids,groups=[],[],[],[]
        for g,(_,members,buildings) in enumerate(items):
            owners.extend([[i,h] for _,i,h,_,_ in members])
            shapes.extend([m for _,m,_ in buildings])
            ids.extend([g]*len(buildings))
            groups.extend([g]*len(members))
        result[key]=[1,len(block(originals,key)),owners,shapes,ids,groups]
    return selected,result,stats

def payload(table):
    data={str(k):packed(row) for k,row in sorted(table.items())}
    return ('// Métropole de Lyon, CityGML 2018 and 2023 LiDAR. Generated by scripts/geo/municipal_mesh.py.\n'
            'export default '+json.dumps(data,separators=(',',':'))+'\n').encode()


def publish(table,selected,stats):
    ignore=json.loads(ROAD.read_text('utf-8-sig'))
    if CANDIDATES.read_bytes()!=payload(table) or ROAD.stat().st_mtime<CANDIDATES.stat().st_mtime:
        raise ValueError('Run scripts/municipal-road.mjs again on the current candidates.')
    export={}
    metadata={}
    for key,(version,count,owners,shapes,ids,groups) in table.items():
        skip=set(ignore.get(str(key),[]))
        stats['excluded_road']+=len(skip)
        kept=[o for o,g in zip(owners,groups) if g not in skip]
        clean=[m for m,g in zip(shapes,ids) if g not in skip]
        if not kept:
            continue
        models=[]
        for g,(area,matches,buildings) in enumerate(selected[key]):
            if g in skip:
                continue
            for name,m,metrics in buildings:
                stats.update(metrics)
                models.append((area,name,[h for _,_,h,_,_ in matches]))
        if len(clean)!=len(models):
            raise ValueError('Missing source labels')
        metadata[key]=(count,models)
        stats['models']+=len(clean)
        stats['outlines']+=len(kept)
        stats['triangles']+=sum(len(m[2])//3 for m in clean)
        export[key]=[version,count,kept,clean]
    result=payload(export)
    TARGET.write_bytes(result)
    (MUNICIPAL/'metadata.pkl').write_bytes(pickle.dumps(metadata,protocol=5))
    details=dict(stats,bytes=len(result),tiles=len(export),sha256=sha256(result).hexdigest(),
                 check_mae=stats['error_cm']*.01/max(1,stats['checks']))
    (MUNICIPAL/'report.json').write_text(json.dumps(details,indent=2))
    print(details)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('communes',nargs='*')
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--publish',action='store_true')
    args=parser.parse_args()
    MESHES.mkdir(exist_ok=True,parents=True)
    begun=time.monotonic()
    entries={}
    total=Counter()
    for part in args.communes or communes():
        path=MESHES/(part+'.pkl')
        if args.resume and path.exists() and path.stat().st_mtime>=max(
                Path(__file__).stat().st_mtime,(GROUPS/path.name).stat().st_mtime):
            entries[part]=pickle.loads(path.read_bytes())
        else:
            entries[part]=compile_meshes(part)
            temp=path.with_suffix('.partial')
            temp.write_bytes(pickle.dumps(entries[part],protocol=5))
            temp.replace(path)
        stats=entries[part][1]
        total.update(stats)
        print(part,dict(stats),f'{time.monotonic()-begun:.1f} s',flush=True)
    print(dict(total))
    if args.communes:
        return
    extras=(ASSETS/'landmark-extra.js').read_text(encoding='utf8')
    exclusions=json.loads(re.search(r'const replacedOSM=(\{[^\n]*\})',extras).group(1))
    selected,table,stats=assemble(entries,exclusions)
    if args.publish:
        publish(table,selected,stats)
    else:
        path=CANDIDATES.with_suffix('.partial')
        path.write_bytes(payload(table))
        path.replace(CANDIDATES)
        print(len(table),'sectors,',CANDIDATES.stat().st_size,'bytes',dict(stats))


if __name__=='__main__':
    main()
