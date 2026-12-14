"""Spatial audit of the actual rendered walls vs. both photographic inputs."""
from facade_common import WORK,ROOT
from collections import defaultdict, Counter
import gzip
import json
from pathlib import Path
import pickle
import sys
import time

import numpy as np
from districts import districts, name, LYON
from municipal_fit import source, block, surface, footprint_key, geo
from panorama import project
from facade_images import walls
from concurrent.futures import ThreadPoolExecutor

CACHE = ROOT/'.geo'/'atlas'
FRAMES = WORK.parent/'municipal'
OUTPUT = WORK.parent/'vision'/'paired'
MASK = 1 << 24
names = [f'{year}{suffix}' for year in (18,23) for suffix in ('','-regional')]


def pack_id(kind,k):
    return int(k) | (MASK if kind=='footprints' else 0)


def load_proposals(t):
    target = CACHE/'walls'/t.name
    pages = [OUTPUT/('proposals-'+kind)/t.name for kind in names]
    if target.exists() and all(not p.exists() or p.stat().st_mtime < target.stat().st_mtime for p in [t,*pages]):
        return
    survey = pickle.loads(t.read_bytes())
    views, stamps = [set(),set()],set()
    for i,p in enumerate(pages):
        if p.is_file():
            stamp, detected = pickle.loads(p.read_bytes())
            stamps.add(stamp)
            views[i//2].update(detected)
    if len(stamps)>1:
        raise ValueError(f'Inconsistent model in {t.name}')
    out = defaultdict(list)
    for k,b,w in walls(survey):
        ident=pack_id(*k[:2])
        status=(int(k in views[0])|2*int(k in views[1]))
        direction=complex(*w['direction'])
        start=complex(*w['origin'])
        end=start+direction*w['width']
        out[ident].append((k[2],status,round(start.real*10),round(start.imag*10),round(end.real*10),round(end.imag*10)))
    target.write_bytes(pickle.dumps(dict(out),protocol=5))


def cache_proposals():
    (CACHE/'walls').mkdir(exist_ok=True,parents=True)
    inputs=sorted((FRAMES/'survey').glob('*.pkl'))
    start=time.monotonic()
    with ThreadPoolExecutor(4) as threads:
        for i,_ in enumerate(threads.map(load_proposals,inputs),1):
            if i%250==0:print(i,len(inputs),round(time.monotonic()-start,1),flush=True)


if __name__=='__main__' and '--proposals' in sys.argv:
    cache_proposals()

def shape_store():
    """Only keep visible outlines. Do not count CityGML and its superseded OSM twice."""
    directory=CACHE/'buildings'
    directory.mkdir(exist_ok=True,parents=True)
    tiles,municipal,renewals,models=map(source,('tiles','municipal','renewals','models'))
    start=time.monotonic()
    count=0
    for i,k in enumerate(sorted(tiles)):
        data=block(tiles,k)
        rows=block(models,k)
        hidden=set()
        if k in municipal:
            _,first,remap,extra=block(municipal,k)
            assert first==len(rows)
            hidden={a for a,_ in remap}
            rows.extend(extra)
        shapes={}
        for j,(bridge,xyz,indices,*_) in enumerate(rows):
            if bridge or not indices:continue
            val=project(xyz,indices)
            if val:
                p,lo,hi=val
                if not p.is_valid:p=geo.make_valid(p)
                if p.area:shapes[j]=(p,lo,hi)
        for j,(h,style,pitched,rings,*_) in enumerate(data[3]+renewals.get(k,[])):
            if j in hidden:continue
            p=surface(rings)
            if not p.is_valid:p=geo.make_valid(p)
            if p.area:
                shapes[footprint_key(rings)|MASK]=(p,None,h)
        count+=len(shapes)
        (directory/f'{k}.pkl').write_bytes(pickle.dumps(shapes,protocol=5))
        if i%500==0:print(i,len(tiles),count,round(time.monotonic()-start,1),flush=True)
    print(count,'projected volumes')


def outline(p, tolerance, scale=1):
    out=[]
    for part in geo.get_parts(p.simplify(tolerance)):
        if part.geom_type!='Polygon' or part.area<1:continue
        for ring in [part.exterior,*part.interiors]:
            out.append(np.rint(np.asarray(ring.coords)[:-1].reshape(-1)*scale).astype(int).tolist())
    return out


def base():
    """Keep local game coordinates. z increases to the south."""
    import base64,zlib
    js=(ROOT/'src/map/streets.js').read_text(encoding='utf-8')
    streets=json.loads(zlib.decompress(base64.b64decode(js.split('"')[1])))[0]
    paths=[]
    names=[]
    table={}
    for title,width,flags,lanes,points,*_ in streets:
        if title not in table:
            table[title]=len(names)
            names.append(title)
        line=geo.LineString(np.asarray(points).reshape((-1,3))[:,:2]*.1).simplify(.66)
        paths.append([table[title],width,*np.rint(np.asarray(line.coords).reshape(-1)).astype(int).tolist()])
    waters=[]
    greens=[]
    tiles=source('tiles')
    for k in sorted(tiles):
        for kind,rings,*_ in block(tiles,k)[2]:
            if kind not in ('water','green'):continue
            p=surface(rings)
            if not p.is_valid:p=geo.make_valid(p)
            if kind=='water' and p.area>120:waters.append(p)
            if kind=='green' and p.area>600:greens.append(p)
    water=geo.union_all(waters,grid_size=.1)
    data={'water':outline(water,1),'parks':outline(geo.union_all(greens,grid_size=.2),2),
          'streets':paths,'names':names}
    (CACHE/'base.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    print(len(paths),len(names),'roads',len(waters),'water shapes')

if __name__=='__main__' and '--shapes' in sys.argv:
    shape_store()
    base()

def records(version):
    directory=ROOT/'.geo'/('coverage-'+version)
    missing_geometry=0
    inputs=sorted((CACHE/'walls').glob('*.pkl'))
    for i,source_file in enumerate(inputs):
        tile=int(source_file.stem)
        shapes=pickle.loads((CACHE/'buildings'/source_file.name).read_bytes())
        raw=pickle.loads(source_file.read_bytes())
        file=directory/f'{tile}.json.gz'
        mounted=defaultdict(dict)
        if file.exists():
            for kind,idx,slot,x,z,w,h,year,joined,n in json.loads(gzip.decompress(file.read_bytes())):
                photo=idx | (MASK if kind else 0)
                mounted[photo][slot]=(year,joined,n)
        elif raw:
            raise ValueError(f'Missing render audit {tile}')
        # A survey slot can join a neighbour on one smooth facade. Count
        # the physical plane once for wall metrics, not once per triangle.
        for idx,walls_here in raw.items():
            shape=shapes.get(idx)
            if shape:
                p=shape[0]
                x,z=p.centroid.coords[0]
                contours=outline(p,.28,10)
            else:
                x,z=np.mean(np.asarray(walls_here)[:,2:4],axis=0)*.1
                contours=[]
                missing_geometry+=1
            by_slot=mounted.get(idx,{})
            statuses=[o[1] for o in walls_here]
            old=sum(bool(s&1) for s in statuses)
            new=sum(bool(s&2) for s in statuses)
            any_view=sum(bool(s) for s in statuses)
            applied=sum(1 for year,joined,n in by_slot.values() if year and not joined)
            scan=sum(1 for year,joined,n in by_slot.values() if year==23 and not joined)
            n_open=sum(n for year,joined,n in by_slot.values() if year and not joined)
            # Inline the original survey segments for inspectable individual sides.
            wall_draw=[]
            for slot,s,x1,z1,x2,z2 in walls_here:
                yr=by_slot.get(slot,(0,))[0]
                wall_draw.extend([s+4*(yr==18)+8*(yr==23),x1-round(x*10),z1-round(z*10),x2-x1,z2-z1])
            rel=[[c-round((x if q%2==0 else z)*10) for q,c in enumerate(line)] for line in contours]
            yield [round(x*10),round(z*10),tile,idx,len(walls_here),any_view,old,new,applied,scan,n_open,
                   len(by_slot),rel,wall_draw]
    print('unmatched geometries:',missing_geometry)


def district_numbers(data):
    areas=districts()
    coords=np.array([row[:2] for row in data])*.1
    assignment=np.full(len(data),-1)
    groups=[]
    for i,(code,p) in enumerate(areas.items()):
        geo.prepare(p)
        selected=(assignment<0)&geo.intersects_xy(p,coords[:,0],coords[:,1])
        assignment[selected]=i
        label='Lyon '+str(int(code[-1]))+('er' if code[-1]=='1' else 'e') if code in LYON else name(code)
        groups.append([code,label,outline(p,2.)])
    for i,r in enumerate(data):
        r.append(int(assignment[i]))
    if np.any(assignment<0):
        print('centroids overhanging world boundary',sum(assignment<0))
    return groups


def metrics(data):
    return {'volumes':len(data), 'imagery':sum(r[5]>0 for r in data),
            'year18':sum(r[6]>0 for r in data),'year23':sum(r[7]>0 for r in data),
            'applied':sum(r[8]>0 for r in data),'recent':sum(r[9]>0 for r in data),
            'walls':sum(r[4] for r in data),'inputs':sum(r[5] for r in data),
            'scans':sum(r[7] for r in data),'drawn':sum(r[8] for r in data),
            'from23':sum(r[9] for r in data),'openings':sum(r[10] for r in data),
            'excluded':sum(r[11]==0 for r in data)}


def model(version):
    data=list(records(version))
    groups=district_numbers(data)
    local=[r for r in data if r[-1]>=0 and groups[r[-1]][0] in LYON]
    if len(data)<100000: raise ValueError('incomplete input survey')
    totals={'map':metrics(data),'lyon':metrics(local)}
    for i,(code,label,_) in enumerate(groups):
        totals[code]=metrics([r for r in data if r[-1]==i])
    (CACHE/(version+'-metrics.json')).write_text(json.dumps(totals,indent=2),encoding='utf8')
    print(totals['map'],totals['lyon'],flush=True)
    (CACHE/(version+'-objects.pkl')).write_bytes(pickle.dumps((data,groups),protocol=5))
    return data,groups

if __name__=='__main__' and '--model' in sys.argv:
    model(sys.argv[sys.argv.index('--model')+1])

def publish(version,output):
    import base64
    from heritage_catalog import catalogue
    data,groups=pickle.loads((CACHE/(version+'-objects.pkl')).read_bytes())
    base=json.loads((CACHE/'base.json').read_bytes())
    payload={'layers':base,'version':version,'objects':data,'areas':groups,**catalogue(data)}
    blob=json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    html=Path(__file__).with_name('atlas.html').read_text(encoding='utf8')
    data=base64.b64encode(gzip.compress(blob,compresslevel=5,mtime=0)).decode()
    if html.count('__PAYLOAD__')!=1:raise ValueError('Missing atlas payload')
    output.write_text(html.replace('__PAYLOAD__',data),encoding='utf8')
    print(output,len(blob),len(data),len(payload['models']),len(payload['sites']))

if __name__=='__main__' and '--publish' in sys.argv:
    v,d=sys.argv[sys.argv.index('--publish')+1:][:2]
    publish(v,Path(d))
