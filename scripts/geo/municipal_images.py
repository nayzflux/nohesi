"""Additional orthogonal views from the playable 2018 municipal sheets.

A new CityGML model uses only photos bearing that exact gml:id. For the
remaining OSM shells, require footprint, level and wall-plane agreement.
The final export never includes RGB images or address strings.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import pickle
import time

from facade_images import CACHE, SCALE, WORK, write_cache, City, rectify, cv2, np
from facade_common import DISTRICTS
from facade_survey import models, footprints
from municipal_fit import MUNICIPAL, outline, solids, communes, geo, GEOSException
from municipal_sources import indexed

FRAMES=MUNICIPAL/'frames'
SURVEY=MUNICIPAL/'survey'
VIEWS=MUNICIPAL/'rectified'
PAGES=MUNICIPAL/'pages'
JOBS=MUNICIPAL/'tasks'
FACTS=MUNICIPAL/'facts.pkl'


def stocks():
    owners=[]
    shapes=[]
    calendar={}
    for area in communes():
        # Restrict the spatial join to unsupported shells outside the
        # districts already surveyed by the original Lyon pipeline.
        data=pickle.loads(indexed(area).read_bytes())
        dates={}
        for name,facts in data['buildings']:
            value=facts.get('APPDATMIN','')
            if value.isdigit() and 800<int(value)<=2018:
                dates[name]=int(value)
        calendar[area]=dates
        del data
        if area in DISTRICTS:
            continue
        for name,(xyz,faces) in solids(area).items():
            low,high=xyz[:,1].min(),xyz[:,1].max()
            if high<low+2.35:
                continue
            try:
                shape=outline(xyz,faces)
            except GEOSException:
                continue
            if not shape or shape.area<8 or not shape.is_valid:
                continue
            owners.append((area,name,low,high))
            shapes.append(shape)
    return calendar,geo.STRtree(shapes),owners


def fit_owner(item,tree,owners):
    # A common street alignment is insufficient to identify a house.
    # Require the observed shell to cover most of the plan at the same Z.
    if item['clearance'] or item['eave']<item['base']+2.5:
        return
    loops=defaultdict(list)
    for i,x,z,*_ in item['walls']:
        loops[i].append((x,z))
    if not loops or len(loops[0])<3:
        return
    polygon=geo.Polygon(loops[0],list(loops.values())[1:])
    if polygon.area<10 or not polygon.is_valid:
        return
    candidates=tree.query(polygon)
    if not len(candidates):
        return
    nearby=tree.geometries[candidates]
    try:
        areas=geo.area(geo.intersection(polygon,nearby))
    except GEOSException:
        return
    matches=defaultdict(list)
    for j,area in enumerate(areas):
        if area<min(nearby[j].area,polygon.area)*.56 or area<6:
            continue
        region,owner,low,high=owners[candidates[j]]
        if abs(low-item['base'])>3.1 or abs(high-item['top'])>max(5,(high-low)*.27):
            continue
        matches[region].append((area,owner))
    if not matches:
        return
    region=max(matches,key=lambda r:sum(a for a,n in matches[r]))
    if sum(a for a,n in matches[region])<polygon.area*.58:
        return
    return region,[n for _,n in sorted(matches[region],reverse=True)]


def prepare():
    metadata=pickle.loads((MUNICIPAL/'metadata.pkl').read_bytes())
    dates,tree,owners=stocks()
    print(len(owners),'candidate 2018 buildings outside Lyon',flush=True)
    stats=Counter()
    tasks=defaultdict(dict)
    surveyKeys=[]
    paths=sorted(FRAMES.glob('*.json'),key=lambda p:int(p.stem))
    for path in paths:
        key=int(path.stem)
        surveyKeys.append(key)
        before=WORK/'survey'/f'{key}.pkl'
        old=pickle.loads(before.read_bytes()) if before.is_file() else {'models':[],'footprints':[]}
        data=json.loads(path.read_bytes())
        tile={'key':key}
        first,entries=metadata.get(key,(0,[]))
        lookup={m['key']:m for m in data['footprints']}
        for group,attr,fresh in [('models','id',models(data,measure=False)),
                                 ('footprints','key',footprints(data,measure=False))]:
            current=[]
            seen=set()
            prior={b[attr]:b for b in old[group]}
            for row in fresh:
                ident=row[attr]
                if ident in seen:
                    continue
                seen.add(ident)
                base=prior.get(ident)
                # Keep the reference frame of the existing 2018 and 2023
                # photos. The compiler remounts both in the exact new frame.
                if base and len(base['walls'])==len(row['walls']):
                    current.append(base)
                else:
                    current.append(row)
                if group=='models':
                    if not first<=ident<first+len(entries):
                        continue
                    area,name,_=entries[ident-first]
                    ids=[name]
                    stats['models']+=1
                else:
                    matched=fit_owner(lookup[ident],tree,owners)
                    if matched is None:
                        continue
                    area,ids=matched
                    stats['footprints']+=1
                year=dates[area].get(ids[0])
                if year:
                    current[-1]['common']['year']=year
                tasks[area].setdefault(key,[]).append((group,ident,ids,row['walls']))
            tile[group]=current
        write_if_changed(SURVEY/f'{key}.pkl',tile)
    for area in communes():
        write_if_changed(JOBS/(area+'.pkl'),tasks[area])
    write_cache(FACTS,(surveyKeys,{area:list(byTile) for area,byTile in tasks.items()}))
    print(len(surveyKeys),'frames',dict(stats),flush=True)


def write_if_changed(path,value):
    raw=pickle.dumps(value,protocol=5)
    if path.exists() and path.read_bytes()==raw:
        return
    write_cache(path,value)


def extract(area,resume):
    cv2.setNumThreads(1)
    then=time.monotonic()
    work=JOBS/(area+'.pkl')
    queue=pickle.loads(work.read_bytes())
    if not queue:
        return area,0,0,0
    digest=sha256(Path(__file__).read_bytes()+Path(__file__).with_name('facade_rectify.py').read_bytes())
    directory=PAGES/area
    directory.mkdir(exist_ok=True,parents=True)
    city=None
    count=0
    size=0
    for key,buildings in queue.items():
        dest=directory/f'{key}.pkl'
        source=digest.copy()
        source.update(pickle.dumps(buildings,protocol=5))
        signature=source.digest()
        if resume and dest.exists():
            stamp,images=pickle.loads(dest.read_bytes())
            if stamp==signature:
                count+=len(images)
                size+=dest.stat().st_size
                continue
        if city is None:
            city=City([area])
            registry={name:i for i,(name,_,_) in enumerate(city.buildings)}
        images={}
        for group,ident,names,walls in buildings:
            ids=[registry[name] for name in names if name in registry]
            if not ids:
                continue
            for i,w in enumerate(walls):
                width=w['width']
                height=w['top']-w['base']
                if width<2 or height<2.5 or width*height>30000:
                    continue
                reach=.36 if group=='models' else 1.65
                bgr,mask,used=rectify(city,w['origin'],w['direction'],width,w['base'],w['top'],
                                      w['facing'],reach,SCALE,owners=ids)
                if not used or cv2.countNonZero(mask)<(.16 if group=='models' else .42)*mask.size:
                    continue
                ok,png=cv2.imencode('.png',np.dstack((bgr,mask)),[cv2.IMWRITE_PNG_COMPRESSION,1])
                if not ok:
                    raise ValueError(f'Failed image of {area} {key} {ident} wall {i}')
                images[(group,ident,i)]=(png.tobytes(),used)
        write_cache(dest,(signature,images))
        size+=dest.stat().st_size
        count+=len(images)
    return area,count,size,round(time.monotonic()-then,2)


def compile_views():
    survey,entries=pickle.loads(FACTS.read_bytes())
    total=count=0
    for key in survey:
        images={}
        for area,records in entries.items():
            if key in records:
                _,shots=pickle.loads((PAGES/area/f'{key}.pkl').read_bytes())
                if set(images).intersection(shots):
                    raise ValueError(f'Ambiguous owner in {key}, {area}')
                images.update(shots)
        write_if_changed(VIEWS/f'{key}.pkl',images)
        total+=len(images)
        count+=int(bool(images))
    print(total,'additional photos in',count,'sectors',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--reuse-plan',action='store_true',help='Only when all building frames are unchanged')
    parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args()
    for path in (SURVEY,JOBS,PAGES,VIEWS):
        path.mkdir(exist_ok=True,parents=True)
    if not args.reuse_plan:
        prepare()
    if args.prepare_only:
        return
    started=time.monotonic()
    order=sorted(communes(),key=lambda n:-(JOBS/(n+'.pkl')).stat().st_size)
    with ProcessPoolExecutor(args.jobs) as pool:
        for area,count,size,elapsed in pool.map(extract,order,[args.resume]*len(order)):
            print(area,count,'views',size//1000000,'MB',elapsed,'s',flush=True)
    compile_views()
    print(f'{time.monotonic()-started:.1f} s',flush=True)


if __name__=='__main__':
    main()
