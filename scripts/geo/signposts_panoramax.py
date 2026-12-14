"""Cache anonymous Panoramax sight lines, never pictures. Run from repo root."""
import argparse
from collections import Counter
import gzip
import json
import math
import os
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

WORK = Path(os.environ.get('LYON_SIGNPOSTS', 'F:/lyon-work/signposts'))
# Two public STAC endpoints. Both publish semantic tags under Licence Ouverte.
SEARCH = {
    'ign': ('panoramax.ign.fr', '"semantics.osm|traffic_sign" IN '
            "('FR:B1','FR:B1;FR:M9v','FR:AB4','FR:AB3a','FR:B14[30]',"
            "'FR:B14[50]','FR:B30','FR:B52','FR:C20a','FR:B6a1','FR:A13a')"),
    'signal': ('panoramax.openstreetmap.fr', '"semantics.osm|highway"=\'traffic_signals\''),
}
CODES = set('B1 AB4 AB3a B14[30] B14[50] B14[70] B30 B52 C20a B6a1 A13a B27a C113 C115 B6d B2a B2b C13a C1a A13b B21a1'.split())
LIMIT = 1500


def observations(feature):
    p = feature['properties']
    serial = p.get('pers:interior_orientation') or {}
    if serial.get('field_of_view') != 360 or p.get('view:azimuth') is None:
        return
    w, h = serial['sensor_array_dimensions']
    if w < 3000 or abs(w/h-2) > .001:
        return
    lon, lat = feature['geometry']['coordinates'][:2]
    x, z = (lon-4.83365)*77800, (45.7578-lat)*111140
    year = int(p['datetime'][:4])
    if year < 2022 or year > 2026:
        return
    for annotation in p.get('annotations', []):
        labels = {s['key']: s['value'] for s in annotation['semantics']}
        signal = labels.get('osm|highway') == 'traffic_signals'
        tag = labels.get('osm|traffic_sign', '')
        code = 'signal' if signal else tag.removeprefix('FR:')
        if code == 'B1;FR:M9v':
            code = 'B1,M9v2'
        elif not signal and code not in CODES:
            continue
        cert = float(labels.get(f'classification_confidence[osm|traffic_sign={tag}]',0))
        det = float(labels.get(f'detection_confidence[osm|traffic_sign={tag}]',
                               labels.get('detection_confidence[osm|traffic_sign=yes]',0)))
        shape = annotation['shape']
        if not shape or shape['type'] != 'Polygon':
            continue
        xs, ys = zip(*shape['coordinates'][0])
        a, b = 360*(max(xs)-min(xs))/w, 180*(max(ys)-min(ys))/h
        elev = 90-90*(min(ys)+max(ys))/h
        az = (p['view:azimuth']+180*(min(xs)+max(xs))/w-180)%360
        if not (.23 < a < 38 and .23 < b < 55 and -28 < elev < 52):
            continue
        # A sight line has no picture, account, track, EXIF or timestamp ID.
        vals = [x,z,az,a,b,elev,cert,det,float(p.get('quality:horizontal_accuracy') or 4)]
        if all(map(math.isfinite, vals)):
            yield [code,year,*[round(m,4) for m in vals]]


def search(source, box):
    domain, selector = SEARCH[source]
    params = urlencode(dict(bbox=','.join(map(str,box)),limit=LIMIT,filter=selector))
    req = Request(f'https://{domain}/api/search?{params}',
                  headers={'Accept-Encoding':'gzip','User-Agent':'RhoneRush/1 (sign survey)'})
    for i in range(5):
        time.sleep(2**i*.5)
        try:
            with urlopen(req, timeout=100) as response:
                body = response.read()
                if response.headers.get('Content-Encoding')=='gzip':
                    body = gzip.decompress(body)
                return json.loads(body)['features']
        except HTTPError as exc:
            if exc.code not in (429,500,502,503,504) or i==4:
                raise
            time.sleep(int(exc.headers.get('Retry-After','5')))
        except (URLError,TimeoutError):
            if i==4:
                raise


def collect(source, box, name, fetch=False):
    # The semantic endpoint can truncate without a next link. Bisect saturated
    # requests and de-duplicate sight lines on the inclusive boundaries.
    dest = WORK/f'{source}-{name}.json.gz'
    if dest.exists():
        data=json.loads(gzip.decompress(dest.read_bytes()))
        if data['box']!=box or tuple(data['search'])!=SEARCH[source]:
            raise ValueError(f'Cache differs: {dest}')
    elif fetch:
        rows=search(source,box)
        full=len(rows)>=LIMIT
        data=dict(box=box,search=SEARCH[source],pictures=len(rows),full=full,
                  rays=[] if full else [r for f in rows for r in observations(f)])
        print(source,name,'pictures',len(rows),'rays',len(data['rays']),flush=True)
        tmp=dest.with_suffix('.tmp')
        tmp.write_bytes(gzip.compress(json.dumps(data).encode(),mtime=0))
        tmp.replace(dest)
        del rows
    else:
        raise FileNotFoundError(dest)
    if not data['full']:
        yield from data['rays']
        return
    a,b,c,d=box
    if len(name)>14:
        raise ValueError(f'Saturated search cell: {box}')
    if (c-a)*.7 > d-b:
        m=round((a+c)/2,8)
        children=[[a,b,m,d],[m,b,c,d]]
    else:
        m=round((b+d)/2,8)
        children=[[a,b,c,m],[a,m,c,d]]
    for i,child in enumerate(children):
        yield from collect(source,child,name+str(i),fetch)


def read(source, fetch=False):
    # 3 x 3 children cover the complete game and a margin for sight lines.
    for i in (1,0,2):
        for j in (1,0,2):
            a,b=4.758+.057*i,45.687+.041*j
            box=[round(p,4) for p in (a,b,a+.057,b+.041)]
            yield from collect(source,box,f'{i}{j}',fetch)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--fetch',action='store_true')
    args.add_argument('source',choices=SEARCH,nargs='+')
    opts=args.parse_args()
    WORK.mkdir(exist_ok=True,parents=True)
    for source in opts.source:
        data=set(tuple(r) for r in read(source,opts.fetch))
        print(source,len(data),Counter(x[0] for x in data))
