"""Audit local 2023 observations and joint use of transient source leaves.

python -B scripts/geo/mesh_coverage.py [--tiles -4] [--heritage]

Districts are assigned by facade midpoint. Heritage proximity (six metres
from polygons or 18 metres from point references) is a coverage indicator,
not attribution of a particular architectural feature to a specific site.
The prior state 'seen' denotes an existing direct 2018 opening measurement
in the input survey. Other states do not imply absence of a 2018 photograph.
"""
import argparse
from collections import Counter, defaultdict
import json
import pickle
import re
from mesh_tiles import CACHE, WORK
from mesh_municipal import MUNICIPAL, changed
from mesh_rectify import corridor
from mesh_survey import depth_center
from facade_frames import frame, frames
from facade_images import read_png, walls
from heritage_sources import inventory, suburbs
import shapely
import cv2


def journals(folder):
    unique={}
    stats=Counter()
    for path in sorted(folder.glob('stream-*.jsonl')):
        acquired=set()
        stats['runs']+=1
        with path.open(encoding='utf8') as stream:
            for line in stream:
                if not line.endswith('\n'):
                    stats['incomplete_lines']+=1
                    continue
                entry=json.loads(line)
                if isinstance(entry,dict):
                    if entry.get('version')!=1:
                        raise ValueError(f'Unsupported stream metadata at {path}')
                elif len(entry)==3:
                    name,size,digest=entry
                    if not re.fullmatch('[a-f0-9]{64}',digest) or size<12:
                        raise ValueError(f'Invalid checksum record for {name}')
                    if name in acquired or unique.get(name,digest)!=digest:
                        raise ValueError(f'Repeated or changed mesh leaf {name}')
                    unique[name]=digest
                    acquired.add(name)
                    stats['leaves']+=1
                    stats['source_bytes']+=size
                elif len(entry) in (6,7):
                    tile,key,valid,size,names,_,*limits=entry
                    if not acquired.issuperset(names):
                        raise ValueError(f'Untraced mesh source at {tile} {key}')
                    stats['projections']+=1
                    stats['source_references']+=len(names)
                    stats['usable']+=valid>=size*(limits[0] if limits else .12)
                    stats['clear']+=valid>=size*.55
                else:
                    raise ValueError(f'Unrecognised stream record at {path}')
    stats['distinct_leaves']=len(unique)
    return dict(stats)


def rows(path,extra,current=False):
    tile=int(path.stem)
    if extra:
        data=json.loads((MUNICIPAL/'frames'/f'{tile}.json').read_bytes())
        index=dict(changed(data,0,{}))
    else:
        data=pickle.loads((WORK/'survey'/path.name).read_bytes())
        old={key:wall for key,_,wall in walls(data)}
        precise=frames(data)
        if current:
            latest=json.loads((MUNICIPAL/'frames'/f'{tile}.json').read_bytes())
            original=json.loads((WORK/'frames'/f'{tile}.json').read_bytes())
            still_existing={p['key'] for p in latest['footprints']}
            changed_keys={key[1] for key,_ in changed(latest,float('inf'),original)}
    for ident,entry in pickle.loads(path.read_bytes()).items():
        if extra:
            (x,z),(dx,dz),width,*_=index[ident]
            state='municipal'
        else:
            if current and ident[0]=='footprints' and (
                    ident[1] not in still_existing or ident[1] in changed_keys):
                continue
            w=old[ident]
            aligned=frame(precise,ident,w)
            center=depth_center(w,aligned) if aligned is not None else 0
            x,z=corridor(w['origin'],w['direction'],w['facing'],center)
            dx,dz=w['direction']
            width=w['width']
            prior=w.get('record') or {}
            state=prior.get('state','absent')
        _,mask=read_png(entry)
        yield (tile,*ident[:2]),state,x+dx*width/2,z+dz*width/2,cv2.countNonZero(mask),mask.size


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles',type=int,nargs='+')
    parser.add_argument('--heritage',action='store_true')
    parser.add_argument('--current',action='store_true',help='Exclude replaced original footprints')
    args=parser.parse_args()
    cv2.setNumThreads(1)
    print('Transient sources, all tiles:',journals(CACHE),flush=True)
    regions=suburbs()
    codes=list(regions)
    sectors=shapely.STRtree(list(regions.values()))
    if args.heritage:
        sites=shapely.STRtree([r['geometry'].buffer(18 if r['geometry'].geom_type=='Point' else 6)
                               for r in inventory()])
    stats=defaultdict(Counter)
    structures=defaultdict(set)
    near,clear=set(),set()
    for extra,folder in enumerate((CACHE/'walls',MUNICIPAL/'mesh')):
        for path in folder.glob('*.pkl'):
            if args.tiles and int(path.stem) not in args.tiles: continue
            for owner,state,x,z,n,size in rows(path,extra,args.current):
                point=shapely.Point(x,z)
                which=sectors.query(point,predicate='intersects')
                groups=[codes[which[0]] if len(which) else 'other','all']
                if args.heritage:
                    adjacent=sites.query(point,predicate='intersects')
                    if len(adjacent):
                        near.update(adjacent)
                        if n>=.55*size: clear.update(adjacent)
                        groups.append('near_heritage')
                for group in groups:
                    s=stats[group]
                    s['walls']+=1
                    s['municipal']+=extra
                    s['direct_2018']+=state=='seen'
                    s['clear']+=n>=.55*size
                    s['clear_without_prior_direct_measure']+=n>=.55*size and state!='seen'
                    s['visible_pixels']+=n
                    s['total_pixels']+=size
                    structures[group].add(owner)
    if args.heritage: print('Heritage envelopes with views:',len(near),'with clear views:',len(clear))
    for label in sorted(stats):
        stats[label]['structures']=len(structures[label])
        print(label,json.dumps(stats[label],sort_keys=True))


if __name__=='__main__':
    main()
