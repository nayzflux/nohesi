"""Reconcile municipal street furniture with the PCRS. See fittings.md."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, '.geo/lib')
import numpy as np
from pyproj import Transformer
import requests
import shapely as geo

CACHE = Path(os.environ.get('LYON_FITTINGS', 'F:/lyon-work/fittings'))
WFS = 'https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
LAYERS = {
    'shelter': 'pvo_patrimoine_voirie.pvomobilierurbain',
    'fountain': 'adr_voie_lieu.adrfontaineornem_latest',
    'tap': 'eau.bornefontaine',
    'point': 'pub_pcrs.habillagepointpcrs',
    'line': 'pub_pcrs.habillagelignespcrs',
}
PAGE = 10000
to_wgs = Transformer.from_crs(2154, 4326, always_xy=True)


def local(x, z):
    a, b = to_wgs.transform(x, z)
    return (a - 4.83365) * 77800, (45.7578 - b) * 111140


def inside(x, z):
    return -5760 <= x < 7200 and -5760 <= z < 7680


def read(name, fetch=False):
    params = dict(service='WFS', version='2.0.0', request='GetFeature',
                  typeNames='metropole-de-lyon:' + LAYERS[name], outputFormat='application/json',
                  srsName='EPSG:2154', count=PAGE, sortBy='gid')
    if name in ('line', 'point'):
        params['bbox'] = '836560,6511350,849980,6525240,EPSG:2154'
    page_id, last, total = 0, -1, None
    records = []
    while total is None or page_id < total:
        target = CACHE / f'{name}-{page_id}.json.gz'
        params['startIndex'] = page_id
        if target.exists():
            raw = gzip.decompress(target.read_bytes())
        elif not fetch:
            raise FileNotFoundError(f'Offline: missing {target}')
        else:
            from requests.adapters import HTTPAdapter
            from urllib3.util.retry import Retry
            with requests.Session() as session:
                session.mount('https://', HTTPAdapter(max_retries=Retry(
                    total=3, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504))))
                r = session.get(WFS, params=params, timeout=160)
                r.raise_for_status()
                raw = r.content
        page = json.loads(raw)
        if total is None:
            total = int(page['numberMatched'])
        batch = page['features']
        if (not total or total != int(page['numberMatched'])
                or not page['crs']['properties']['name'].endswith('EPSG::2154')
                or len(batch) != min(total-page_id, PAGE) or len(batch) != page['numberReturned']):
            raise ValueError(f'Inconsistent WFS snapshot: {target}')
        for f in batch:
            gid = f['properties']['gid']
            if gid <= last:
                raise ValueError(f'Non-unique WFS feature: {target} gid={gid}')
            last = gid
        if not target.exists():
            temporary = target.with_suffix('.tmp')
            temporary.write_bytes(gzip.compress(raw, compresslevel=3, mtime=0))
            temporary.replace(target)
        records.append(dict(name=target.name, time=page['timeStamp'],
                            sha256=hashlib.sha256(raw).hexdigest()))
        page_id += len(batch)
        if fetch:
            print(name, page_id, '/', total, flush=True)
        yield from batch
    if fetch:
        params.pop('startIndex')
        (CACHE / f'{name}-source.json').write_text(json.dumps(dict(
            url=WFS, params=params, pages=records), indent=2))


def census(fetch):
    for name in LAYERS:
        counts = Counter()
        for feature in read(name, fetch):
            props, shape = feature['properties'], feature['geometry']
            if not shape:
                counts['empty'] += 1
                continue
            p = shape['coordinates']
            while p and isinstance(p[0], list):
                p = p[0]
            counts[(props.get('famillemobilier') or props.get('idcategoriethematique'),
                    inside(*local(*p[:2])), len(p) > 2 and 135 < p[2] < 500)] += 1
        print(name, counts, flush=True)


def cache_pcrs(refresh):
    p = CACHE/'fitting-survey.npz'
    if not p.exists() or refresh:
        coords, code, offsets = [], [], [0]
        for item in read('line'):
            feature = item['geometry']
            category = int(item['properties']['idcategoriethematique'])
            if not feature or category not in (3, 5, 6):
                continue
            c = feature['coordinates']
            for path in c if feature['type']=='MultiLineString' else [c]:
                if len(path) >= 2:
                    coords.extend(pt if len(pt)==3 else [*pt[:2],0] for pt in path)
                    offsets.append(len(coords))
                    code.append(category)
        points = [pt if len(pt)==3 else [*pt[:2],0] for item in read('point')
                  if item['properties']['idcategoriethematique']=='03' and item['geometry']
                  for pt in [item['geometry']['coordinates']]]
        np.savez(p, lines=np.asarray(coords), codes=np.array(code), offsets=np.array(offsets),
                 points=np.asarray(points))
    with np.load(p) as data:
        return data['lines'], data['codes'], data['offsets'], data['points']


def cache_osm(refresh):
    # Keep fountains and openings outside the game’s sparse point schema.
    p = CACHE/'fitting-osm.json'
    if not p.exists() or refresh:
        sys.path.insert(0,'scripts')
        from lyon_enclosures import osmium, gates, xy, radius

        class Furniture(osmium.SimpleHandler):
            def __init__(self):
                super().__init__()
                self.data = dict(gates=[], fountains=[], stops=[], racks=[])

            def node(self, n):
                if not n.tags or not inside(*xy(n)):
                    return
                t = n.tags
                if t.get('amenity')=='fountain':
                    self.data['fountains'].append([dict(t), [xy(n)]])
                if t.get('barrier') in gates or t.get('entrance','no')!='no':
                    self.data['gates'].append([*xy(n), radius(t)])
                if t.get('highway')=='bus_stop':
                    self.data['stops'].append([*xy(n),t.get('shelter','')])
                if t.get('amenity')=='bicycle_parking':
                    self.data['racks'].append(xy(n))

            def way(self, w):
                if not w.tags:
                    return
                t = w.tags
                water = t.get('amenity')=='fountain' or t.get('water')=='fountain'
                gate = t.get('barrier') in gates
                bike = t.get('amenity')=='bicycle_parking'
                if not (water or gate or bike):
                    return
                line = [xy(n) for n in w.nodes if n.location.valid()]
                if not line or not inside(*line[0]):
                    return
                if gate:
                    middle = np.mean(line, axis=0)
                    self.data['gates'].append([*middle, np.linalg.norm(line-middle,axis=1).max()+.6])
                if bike:
                    self.data['racks'].extend(line)
                if water:
                    self.data['fountains'].append([dict(t),line])

        features = Furniture()
        features.apply_file('.geo/lyon.osm.pbf',locations=True)
        p.write_text(json.dumps(features.data, separators=(',',':')))
    return json.loads(p.read_bytes())


def footprints(refresh):
    from shapely import Polygon
    p = CACHE/'fitting-rectangles.npy'
    if not p.exists() or refresh:
        rows = []
        with gzip.open('.geo/inventory/footprints.json.gz') as f:
            for ring in json.load(f):
                if len(ring) < 4:
                    continue
                path = np.asarray(ring)
                x = (path[:,0]-4.83365)*77800
                z = (45.7578-path[:,1])*111140
                if not inside(x[0],z[0]) or max(np.ptp(x),np.ptp(z))<.8:
                    continue
                poly = Polygon(np.column_stack([x,z]))
                if not .13 <= poly.area < 15:
                    continue
                box = poly.minimum_rotated_rectangle
                if not box.area or poly.area/box.area < .68:
                    continue
                vectors = np.diff(np.asarray(box.exterior.coords)[:3],axis=0)
                lengths = np.linalg.norm(vectors,axis=1)
                dx,dz = vectors[lengths.argmax()]
                rows.append([*box.centroid.coords[0],*sorted(lengths),np.arctan2(dx,-dz)%np.pi])
        np.save(p,rows)
    return np.load(p)


def furniture_rows(xy):
    """Undirected runs of regularly spaced, nearly collinear PCRS points.

    Pairs cannot determine spacing. Require a middle point and points on
    either side. Use the strongest matching triple when rows intersect.
    """
    from scipy.spatial import cKDTree
    distance,indices=cKDTree(xy).query(xy,k=7,distance_upper_bound=4.5)
    result = np.zeros(len(xy))
    score = np.full(len(xy), np.inf)
    angle = np.zeros(len(xy))
    for j in range(1,6):
        for k in range(j+1,7):
            valid=(distance[:,j]>.56)&(distance[:,k]<4.5)&(distance[:,k]<distance[:,j]*1.3)
            i=np.flatnonzero(valid)
            a,b=indices[i,j],indices[i,k]
            left,right=xy[a]-xy[i],xy[b]-xy[i]
            cosine=(left*right).sum(axis=1)/(distance[i,j]*distance[i,k])
            # Nearly aligned (about 7 degrees), cross-track error below 11 cm.
            axis=xy[b]-xy[a]
            length=np.linalg.norm(axis,axis=1)
            offset=np.abs(left[:,0]*right[:,1]-left[:,1]*right[:,0])/np.maximum(.01,length)
            ok=(cosine<-.992)&(offset<.11)
            phi=np.arctan2(axis[:,0],-axis[:,1])%np.pi
            cost=offset+distance[i,k]/distance[i,j]-1
            for ids in (i,a,b):
                use=ok&(cost<score[ids])
                dst=ids[use]
                result[dst],score[dst],angle[dst]=length[use]*.5,cost[use],phi[use]
    return result,angle


def as_segments(lines):
    pts,index=geo.get_coordinates(lines,return_index=True)
    mask=index[:-1]==index[1:]
    return np.stack([pts[:-1][mask],pts[1:][mask]],axis=1),index[:-1][mask]


def barriers(coords,codes,offsets,osm):
    """Keep long, near-continuous solids on measured fences and planting lines."""
    import pickle
    from rasterio.windows import Window
    import rasterio
    root=Path(os.environ.get('LYON_LIDAR','F:/lyon-lidar'))
    mask=(codes==5)|(codes==6)
    points=coords[np.repeat(mask,np.diff(offsets)),:2]
    shapes=geo.linestrings(points,indices=np.repeat(np.arange(sum(mask)),np.diff(offsets)[mask]))
    long=geo.length(shapes)>=3.6
    shapes=geo.simplify(shapes[long],.135)
    seg,idx=as_segments(geo.segmentize(shapes,5))
    kind=codes[mask][long][idx]
    ok=np.linalg.norm(seg[:,0]-seg[:,1],axis=1)>=2.25
    seg,kind=seg[ok],kind[ok]
    sample=seg[:,0,None,:]+np.linspace(.08,.92,6)[None,:,None]*(seg[:,1,None,:]-seg[:,0,None,:])
    height=np.zeros(sample.shape[:2])
    base=np.zeros(sample.shape[:2])
    with rasterio.open(root/'mnt_1m.tif') as mnt, rasterio.open(root/'mns_1m.tif') as mns:
        if (mnt.crs.to_epsg()!=2154 or mns.crs!=mnt.crs or mnt.transform!=mns.transform
                or mnt.shape!=mns.shape or mnt.res!=(1.,1.)):
            raise ValueError('Need aligned MNT/MNS 1m EPSG:2154')
        x=np.floor(sample[:,:,0]-mnt.bounds.left).astype(int)
        y=np.floor(mnt.bounds.top-sample[:,:,1]).astype(int)
        for top in range(0,mnt.height,768):
            bottom=min(top+768,mnt.height)
            i,j=np.where((x>=0)&(x<mnt.width)&(y>=top)&(y<bottom))
            window=Window(0,top,mnt.width,bottom-top)
            base[i,j]=mnt.read(1,window=window)[y[i,j]-top,x[i,j]]
            height[i,j]=mns.read(1,window=window)[y[i,j]-top,x[i,j]]-base[i,j]
    fence=kind==5
    support=((height>.57)&(height<3.2)).sum(axis=1)
    h=np.median(height,axis=1)
    ok=((base.min(axis=1)>140)&(base.max(axis=1)<480)&(np.ptp(base,axis=1)<.7)
        &(support>=5)&(h>.78)&(h<np.where(fence,2.4,2.8))
        &(np.std(height,axis=1)<np.where(fence,.32,.6)))
    print('MNS-supported barriers',Counter(kind[ok]),flush=True)
    xy=np.stack(local(seg[ok,:,0],seg[ok,:,1]),axis=2)
    xy=np.round(xy,1)
    fence,h,base=fence[ok],h[ok],base[ok]
    shapes=geo.linestrings(xy)
    good=np.ones(len(xy),bool)
    def exclude(obstacles,dist):
        if not len(obstacles) or not len(shapes):
            return
        i,j=geo.STRtree(obstacles).query(shapes,predicate='dwithin',distance=np.max(dist))
        overlap=geo.distance(shapes[i],np.array(obstacles)[j])<=np.broadcast_to(dist,len(obstacles))[j]
        good[i[overlap]]=False

    gates=np.array(osm['gates'])
    exclude(geo.points(gates[:,:2]),np.minimum(8,gates[:,2])+.5)
    exclusions=[]
    widths=[]
    for k,path,w,bridge,_ in pickle.loads(Path('.geo/paths.pkl').read_bytes()):
        if bridge:
            continue
        exclusions.append(path)
        widths.append(min(5,max(.65,(w or {'cycleway':2.7,'steps':2.45,'pedestrian':4,
                                        'tram':3.3,'rail':3.3}.get(k,1.75))/2))+.47)
    exclude(exclusions,np.array(widths))
    for i in np.flatnonzero(good):
        if not all(inside(*pt) for pt in xy[i]):
            continue
        x,z,u,v=xy[i].ravel()
        yield [4 if fence[i] else 7, round(x*10),round(z*10),round(u*10),round(v*10),
               round(h[i]*10),round(np.median(base[i])*10)]


def roadside(coords,codes,offsets,pts,osm):
    import pickle
    from scipy.spatial import cKDTree
    xy=np.column_stack(local(*pts[:,:2].T))
    spacing,axis=furniture_rows(xy)
    # A generic point can be a bicycle hoop or a shared bike dock.
    # Exclude cycling equipment even on the opposite side of a tile.
    velov=json.loads(Path('.geo/inventory/velov.json').read_bytes())['features']
    velo_xy=np.array([p['geometry']['coordinates'][:2] for p in velov if p['geometry']])
    velo_xy=(velo_xy-[4.83365,45.7578])*[77800,-111140]
    known=pickle.loads(Path('.geo/points.pkl').read_bytes())
    posts=cKDTree([(x,z) for k,x,z,*_ in known if k=='bollard'])
    racks=cKDTree([(x,z) for k,x,z,*_ in known if k=='bicycle_parking'])
    safe=((spacing>0)&(cKDTree(velo_xy).query(xy)[0]>14)&(posts.query(xy)[0]>1)
          &((xy>=[-5760,-5760])&(xy<[7200,7680])).all(axis=1))
    bicycle=cKDTree(osm['racks']).query(xy)[0]
    bike=(spacing<=1.26)&(bicycle<2)&(racks.query(xy)[0]>2.5)
    post=(spacing>=1.55)&(bicycle>3.2)
    candidates=np.flatnonzero(safe&(bike|post))
    survey=geo.points(pts[candidates,:2])
    # Require parallelism to a mapped edge, not just proximity. A row of
    # parcel markers crossing a driveway is not evidence of bollards.
    def match(lines,dist):
        seg,_=as_segments(geo.simplify(lines,.065))
        span=seg[:,1]-seg[:,0]
        long=np.linalg.norm(span,axis=1)>1.3
        seg,span=seg[long],span[long]
        index=geo.STRtree(geo.linestrings(seg))
        i,j=index.query(survey,predicate='dwithin',distance=dist)
        # Compare bearings to a tolerance of 15 degrees. This includes
        # grid convergence between Lambert-93 and local east / south.
        bearing=np.arctan2(span[j,0],span[j,1])
        along=np.abs(np.cos(bearing-axis[candidates[i]]))>.966
        good=np.zeros(len(candidates),bool)
        good[i[along]]=True
        return good

    with np.load('.geo/pcrs.npz') as data:
        outlines=geo.linestrings(data['coords'][:,:2],indices=np.repeat(
            np.arange(len(data['offsets'])-1),np.diff(data['offsets'])))
    kerb=match(outlines,1.23)
    del outlines
    pts03=coords[np.repeat(codes==3,np.diff(offsets)),:2]
    lines=geo.linestrings(pts03,indices=np.repeat(np.arange(sum(codes==3)),np.diff(offsets)[codes==3]))
    parallel=match(lines,1.33)
    print('PCRS patterns',len(candidates),'kerb',kerb.sum(),'03',parallel.sum(),flush=True)
    for i in candidates[(kerb|parallel|bike[candidates])]:
        x,z=xy[i]
        alt=pts[i,2]
        yield [12 if bike[i] else 11,round(x*10),round(z*10),round(x*100),round(z*100),
               round(np.degrees(axis[i])*10)%1800,0,0,'',round(alt*10) if 140<alt<470 else 0]


def records(name):
    for f in read(name):
        if not f['geometry']:
            continue
        x,z = local(*f['geometry']['coordinates'][:2])
        if inside(x,z):
            yield float(x),float(z),f['properties']


def shelters(osm):
    """One typed observation may own a rectangle and one existing bus stop."""
    import re
    import pickle
    import unicodedata
    from scipy.spatial import cKDTree
    from difflib import SequenceMatcher

    def clean(name):
        text = unicodedata.normalize('NFKD',name or '').encode('ascii','ignore').decode().lower()
        return re.sub('[^a-z0-9]+','',text.replace('saint','st'))

    def match(a,b):
        a,b = clean(a),clean(b)
        if not a or not b:
            return False
        return min(len(a),len(b))>=4 and (a in b or b in a or SequenceMatcher(None,a,b).ratio()>.72)

    stops = [(x,z,n) for k,x,z,n,*_ in pickle.loads(Path('.geo/points.pkl').read_bytes()) if k=='bus_stop']
    stop_index = cKDTree([s[:2] for s in stops])
    tagged = {(round(x*10),round(z*10)):s for x,z,s in osm['stops']}
    official = []
    for f in json.loads(Path('.geo/tcl-arrets.json').read_bytes())['features']:
        lon,lat=f['geometry']['coordinates'][:2]
        x,z=(lon-4.83365)*77800,(45.7578-lat)*111140
        if inside(x,z):
            official.append((x,z,f['properties']['nom']))
    tcl = cKDTree([s[:2] for s in official])
    boxes = footprints(False)
    index = cKDTree(boxes[:,:2])
    assets = list(records('shelter'))
    sizes = {'Abri publicitaire':1,'Abri non publicitaire':2,
             'Abri taxi publicitaire':3,'Abri taxi non publicitaire':4,
             'MU 2m²':5,'MU 8m²':6,"MU 2m² + dispo Vélo'V":7}
    pairs, candidates = [],[]
    for i,(x,z,t) in enumerate(assets):
        code=sizes.get(t['famillemobilier'])
        if not code:
            continue
        if code<=2:
            for j in stop_index.query_ball_point([x,z],11):
                u,v,n=stops[j]
                d=np.hypot(u-x,v-z)
                yes=match(t['nom_abri'],n)
                if d<=2.4 or yes:
                    pairs.append((d+(0 if yes else 2),i,j))
        for j in index.query_ball_point([x,z],1.85 if code<=4 else 1.35):
            u,v,w,d,_=boxes[j]
            if ((code<=4 and .95<=w<=1.93 and 2.45<=d<=4.2) or
                (code==6 and .19<=w<=.65 and 2.92<=d<=3.81) or
                (code in (5,7) and .12<=w<=.39 and 1.14<=d<=1.62)):
                candidates.append((np.hypot(u-x,v-z),i,j))

    def assign(entries):
        used, owners = set(),{}
        for _,i,j in sorted(entries):
            if i not in owners and j not in used:
                owners[i]=j
                used.add(j)
        return owners,used

    measured,_=assign(candidates)
    associated,carried=assign(pairs)
    count=Counter()
    for i,(x,z,t) in enumerate(assets):
        code=sizes.get(t['famillemobilier'])
        if not code:
            continue
        # Rows keep the stop identifier (dm) separate from the observed
        # rectangle centre (cm). Angles in tenths of a degree, -1 if unknown.
        u,v,w,d,a=x,z,0,0,-1
        if i in measured:
            u,v,w,d,yaw=boxes[measured[i]]
            a=round(np.degrees(yaw)*10)%1800
        name=''
        if code<=2:
            n=t['nom_abri']
            endorsed=any(match(n,official[j][2]) for j in tcl.query_ball_point([x,z],12))
            count['TCL name + position']+=endorsed
            if i in associated:
                sx,sz,_=stops[associated[i]]
                count['existing stop']+=1
                if np.hypot(sx-u,sz-v)>5.5:
                    if i not in measured or not endorsed:
                        continue
                x,z=sx,sz
            elif endorsed and i in measured and stop_index.query([x,z])[0]>8:
                name=n
                count['new stop']+=1
            else:
                continue
        elif code<=4:
            name='TAXI'
        elif i not in measured:
            # Unknown orientation of a free-standing case can project it
            # through the kerb, particularly on the larger 8 m² units.
            continue
        count['footprint' if i in measured else 'point']+=1
        yield [code,round(x*10),round(z*10),round(u*100),round(v*100),a,round(w*100),round(d*100),name]
    for j,(x,z,n) in enumerate(stops):
        key=round(x*10),round(z*10)
        if j not in carried and tagged.get(key)=='no':
            yield [0,*key]
            count['post only']+=1
    print('street inventory',count,flush=True)


def fountains(osm):
    from scipy.spatial import cKDTree
    from math import dist
    places=[]
    for t,line in osm['fountains']:
        x,z=np.mean(line[:-1] or line,axis=0)
        places.append((x,z,t,line))
    index=cKDTree([s[:2] for s in places])
    neighbours=cKDTree([s[:2] for s in places if len(s[3])==1])
    taps=json.loads(Path('.geo/inventory/tap.json').read_bytes())['features']
    positions=np.array([p['geometry']['coordinates'][:2] for p in taps if p['geometry']])
    water=cKDTree((positions-[4.83365,45.7578])*[77800,-111140])
    count=Counter()
    for x,z,t in records('tap'):
        dist0=water.query([x,z])[0]
        if dist0<=3.5:
            count['existing tap']+=1
        else:
            count['new tap']+=1
            yield [13,round(10*x),round(10*z)]
    used=[]
    for x,z,t in records('fountain'):
        gap,j=index.query([x,z])
        nx,nz,tags,line=places[j]
        if gap>3 or tags.get('drinking_water')=='yes' or water.query([x,z])[0]<1.4:
            count['ambiguous']+=1
            continue
        if any(dist((nx,nz),o)<.5 for o in used):
            continue
        used.append((nx,nz))
        u,v=nx,nz
        width,depth,yaw=1.84,1.84,-1
        if tags.get('fountain')=='splash_pad':
            if len(line)>1:
                continue
            code,width,depth=8,.49,.49
        elif len(line)>=4 and line[0]==line[-1]:
            shape=geo.Polygon(line)
            if shape.area<.5:
                continue
            rect=shape.minimum_rotated_rectangle
            edges=np.diff(np.asarray(rect.exterior.coords)[:3],axis=0)
            lengths=np.linalg.norm(edges,axis=1)
            width,depth=sorted(lengths)
            # Do not shrink large sculpted fountains into generic basins.
            if width<.82 or depth>3.9 or shape.area<rect.area*.65:
                count['large or complex']+=1
                continue
            dx,dz=edges[lengths.argmax()]
            yaw=round(np.degrees(np.arctan2(dx,-dz))*10)%1800
            u,v=rect.centroid.coords[0]
            code=9 if shape.area/rect.area<.88 else 10
        elif len(line)==1:
            if len(neighbours.query_ball_point([nx,nz],4.6))>2:
                # Clusters with no mapped basin have uncertain ground geometry.
                continue
            code=9
        else:
            continue
        count['spray' if code==8 else 'basin']+=1
        yield [code,round(u*10),round(v*10),round(u*100),round(v*100),yaw,
               round(width*100),round(depth*100)]
    print('water inventory',count,flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--refresh', action='store_true')
    parser.add_argument('--census', action='store_true')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    if args.fetch or args.census:
        census(args.fetch)
    if not args.census:
        osm=cache_osm(args.refresh)
        if args.refresh:
            footprints(True)
        lines,codes,offsets,pts=cache_pcrs(args.refresh)
        points=list(shelters(osm))+list(fountains(osm))
        points.extend(roadside(lines,codes,offsets,pts,osm))
        fences=list(barriers(lines,codes,offsets,osm))
        print('candidates',Counter(p[0] for p in points), Counter(b[0] for b in fences),flush=True)
        (CACHE/'candidates.json').write_text(json.dumps(dict(points=points,panels=fences),separators=(',',':')))
