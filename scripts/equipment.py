"""Extract measured PCRS equipment in game coordinates. Run from repo root.
python scripts/equipment.py [--offline], then node scripts/equipment.mjs --write.
The cache stores only the two classified subsets of the municipal WFS.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote

sys.path.insert(0, '.geo/lib')
import numpy as np
from pyproj import Transformer
import shapely

ROOT = Path('.geo/equipment')
PAGE = 20000
BOX = "BBOX(geom,836560,6511350,849980,6525240,'EPSG:2154')"
FILTERS = {
    'point': "(idnatureaffleurant='07' AND idnaturereseau IN ('ELECECL','ELEC','MULT','COM','ELECSLT')) OR "
             "(idnatureaffleurant='06' AND idnaturereseau='ELECSLT') OR "
             "(idnatureaffleurant='05' AND idnaturereseau='INCE')",
    'enveloppe': "(idnatureaffleurant='01' AND idnaturereseau='ASSAEP') OR "
                 "(idnatureaffleurant='03' AND idnaturereseau='ASSA')",
}
WFS = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?service=WFS'
       '&version=2.0.0&request=GetFeature&typeNames=metropole-de-lyon:pub_pcrs.affleurant{layer}pcrs'
       '&outputFormat=application/json&srsName=EPSG:2154'
       '&propertyName=geom,idnatureaffleurant,idnaturereseau&sortBy=gid'
       '&CQL_FILTER={query}&count={page}&startIndex=')


def fetch(layer, offline):
    url = WFS.format(layer=layer, query=quote(BOX+' AND ('+FILTERS[layer]+')'), page=PAGE)
    manifest = dict(url=url, source='https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-affleurant-'+layer,
                    licence='Licence Ouverte 2.0', producer='Métropole de Lyon', pages=[])
    total, start, previous = None, 0, -1
    while total is None or start < total:
        target = ROOT / f'{layer}-{start}.json.gz'
        if target.exists():
            raw = gzip.decompress(target.read_bytes())
        elif offline:
            raise FileNotFoundError(target)
        else:
            raw = subprocess.check_output(['curl.exe' if sys.platform == 'win32' else 'curl',
                                           '-fsS','--compressed','--retry','2','--max-time','180',url+str(start)])
        page = json.loads(raw)
        if total is None:
            total = int(page['numberMatched'])
        if (total != int(page['numberMatched']) or not page['crs']['properties']['name'].endswith('EPSG::2154')
                or page['numberReturned'] != min(PAGE, total-start) or len(page['features']) != page['numberReturned']):
            raise ValueError(f'Unexpected WFS page at {start}')
        for feature in page['features']:
            prefix, gid = feature['id'].rsplit('.',1)
            if prefix != 'pub_pcrs.affleurant'+layer+'pcrs' or int(gid) <= previous:
                raise ValueError(f'Unordered WFS response {feature["id"]}')
            previous = int(gid)
        if not target.exists():
            temp = target.with_suffix('.tmp')
            temp.write_bytes(gzip.compress(raw,compresslevel=3,mtime=0))
            temp.replace(target)
        manifest['pages'].append(dict(start=start, timestamp=page['timeStamp'],sha256=hashlib.sha256(raw).hexdigest()))
        start += page['numberReturned']
        print(layer, start, '/', total, flush=True)
        yield from page['features']
    (ROOT/f'{layer}-sources.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')


def pieces(f):
    code = f['properties']['idnaturereseau']
    g = f['geometry']
    parts = g['coordinates'] if g['type'].startswith('Multi') else [g['coordinates']]
    for p in parts:
        if g['type'].endswith('Point'):
            kind = {'INCE':2, 'ELECSLT':1}.get(code,0)
            yield [kind, p[0],p[1],p[2] if len(p)>2 else 0]
        elif g['type'].endswith('Polygon'):
            ring = np.asarray(p[0])
            shape = shapely.Polygon(ring[:,:2])
            if not .05 <= shape.area <= 2:
                continue
            rect = shapely.oriented_envelope(shape)
            if not rect.area:
                continue
            xy = np.array(rect.exterior.coords)
            edges = np.diff(xy[:3],axis=0)
            sizes = np.linalg.norm(edges,axis=1)
            w, d = sorted(sizes)
            if w < .18 or d > 1.65:
                continue
            # 3 rectangular inlet grate, 4 round manhole, 5 rectangular cover.
            kind = 3 if code == 'ASSAEP' else 4 if w/d>.88 and shape.area/rect.area<.9 else 5
            z = float(np.median(ring[:,2])) if ring.shape[1]>2 else 0
            centre = shape.centroid
            dx, dy = edges[sizes.argmax()]
            yield [kind,centre.x,centre.y,z,w,d,dx,dy]
        else:
            raise ValueError(g['type'])


def extract(layer, offline):
    counts = Counter()
    rows = []
    for f in fetch(layer,offline):
        props=f['properties']
        counts[props['idnaturereseau']+' '+props['idnatureaffleurant']] += 1
        rows.extend(pieces(f))
    data = np.array(rows)
    tr = Transformer.from_crs(2154,4326,always_xy=True)

    def convert(x,y):
        lon, lat = tr.transform(x,y)
        return (lon-4.83365)*77800, (45.7578-lat)*111140

    x,z = convert(data[:,1],data[:,2])
    if layer == 'enveloppe':
        a,b = convert(data[:,1]+data[:,6],data[:,2]+data[:,7])
        data[:,6] = np.arctan2(a-x,-(b-z)) % np.pi
        data = data[:,:7]
    data[:,1],data[:,2] = x,z
    data = data[(x>=-5760)&(x<7200)&(z>=-5760)&(z<7680)]
    if not np.isfinite(data).all():
        raise ValueError('Non-finite equipment position')
    data.astype('<f8').tofile(ROOT/f'{layer}.f64')
    print(counts,'in game',len(data),'with Z',int(np.count_nonzero(data[:,3])),flush=True)


if __name__ == '__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--offline',action='store_true')
    args.add_argument('--layer',choices=FILTERS)
    options=args.parse_args()
    ROOT.mkdir(exist_ok=True,parents=True)
    for name in ([options.layer] if options.layer else FILTERS):
        extract(name,options.offline)
