"""BD TOPO® IGN via WFS. Téléchargements par petites emprises, séquentiels et bornés."""
from pathlib import Path
import argparse, datetime as dt, gzip, hashlib, json, os, time
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import requests
import shapely as sh
from citydata import DATA,atomic_bytes,atomic_json
IGN=DATA/'ign'
WFS='https://data.geopf.fr/wfs/ows'
LAYER='BDTOPO_V3:batiment'
TERMS='https://geoservices.ign.fr/bdtopo'
COUNT=4500
MAX_BYTES=340_000_000

def cells():
    source=json.loads((DATA/'index.json').read_bytes())['features']
    zone=sh.union_all([sh.geometry.shape(p['geometry']) for p in source],grid_size=.1)
    w,s,e,n=zone.bounds
    boxes=[]
    span=3000
    for x in range(int(w//span)*span,int(e)+1,span):
        for y in range(int(s//span)*span,int(n)+1,span):
            bbox=x,y,x+span,y+span
            if zone.intersects(sh.box(*bbox)):boxes.append(bbox)
    def distance(b):
        x,y=b[0]+span/2,b[1]+span/2
        return min((x-a)**2+(y-b)**2 for a,b in [(844500,6519500),(841500,6516900),(843000,6519100)])
    return sorted(boxes,key=distance)

def page(session,bbox,start,fetch):
    base=f'batiment_{bbox[0]}_{bbox[1]}_{start}'
    path=IGN/(base+'.geojson.gz')
    meta=IGN/(base+'.source.json')
    if path.exists() and meta.exists():
        return json.loads(meta.read_bytes())
    if not fetch:raise FileNotFoundError(path)
    used=sum(p.stat().st_size for p in IGN.glob('*.gz'))
    if used>=MAX_BYTES:raise OverflowError('Volume BD TOPO autorisé atteint')
    params=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames=LAYER,
                outputFormat='application/json',srsName='EPSG:2154',
                bbox=','.join(str(v) for v in bbox)+',EPSG:2154',count=COUNT,startIndex=start)
    for attempt in range(4):
        try:
            time.sleep(1.0)
            with session.get(WFS,params=params,timeout=(20,125),stream=True) as resp:
                if resp.status_code==429:
                    raise RuntimeError('WFS IGN 429, interrompre les demandes')
                resp.raise_for_status()
                raw=resp.raw.read(decode_content=False)
                url=resp.url
            wire=len(raw)
            if raw[:2]!=b'\x1f\x8b':
                raw=gzip.compress(raw,compresslevel=2,mtime=0)
            d=json.loads(gzip.decompress(raw))
            n=len(d['features'])
            expected=int(d['numberMatched'])
            if n!=int(d['numberReturned']) or not d['crs']['properties']['name'].endswith('2154'):raise ValueError('Réponse WFS inattendue')
            ids={f['properties']['cleabs'] for f in d['features']}
            if len(ids)!=n: raise ValueError('Identifiants BD TOPO dupliqués')
            if not n and start<expected:raise ValueError('Pagination vide')
            out=dict(file=path.name,url=url,credit='IGN, BD TOPO®',license='etalab-2.0',source=TERMS,
                     retrieved=dt.datetime.now(dt.timezone.utc).isoformat(),server_time=d.get('timeStamp'),
                     bytes=wire,size=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                     bbox=bbox,start=start,matched=expected,returned=n)
            atomic_bytes(path,raw)
            atomic_json(meta,out)
            return out
        except (OSError,requests.RequestException,ValueError) as err:
            print('Erreur de lecture',bbox,start,str(err),flush=True)
            if attempt==3:raise
            time.sleep(4*(1+attempt))

def acquire(fetch,limit):
    IGN.mkdir(parents=True,exist_ok=True)
    records=[]
    todo=cells()
    with requests.Session() as session:
        session.headers.update({'Accept-Encoding':'gzip','User-Agent':'LyonCityModel/1.0 (BD TOPO comparison)'})
        for i,bbox in enumerate(todo[:limit],1):
            start=0
            while True:
                rec=page(session,bbox,start,fetch)
                records.append(rec)
                start+=rec['returned']
                if start>=rec['matched']:break
            print(i,len(todo),bbox[:2],start,'bâtiments,',round(sum(q['bytes'] for q in records)/1e6,2),'Mo',flush=True)
    if not limit:atomic_json(IGN/'index.json',records)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true')
    a.add_argument('--limit',type=int)
    args=a.parse_args()
    acquire(args.fetch,args.limit)

