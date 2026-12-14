"""Refresh the static street inventories. Run from the repository root.

python scripts/inventory.py --fetch --footprints
python scripts/inventory.py

Source catalogue: https://www.data.gouv.fr/datasets/ followed by
  bancs-de-la-metropole-de-lyon, bornes-fontaine-de-la-metropole-de-lyon
  (ODbL, including OpenStreetMap contributors)
  corbeilles-de-rue-de-la-metropole-de-lyon, silos-a-verre-de-la-metropole-de-lyon,
  silos-dordures-menageres-de-la-metropole-de-lyon, bornes-a-compost-de-la-metropole-de-lyon,
  silos-de-collecte-selective-de-la-metropole-de-lyon, toilettes-publiques-de-la-commune-de-lyon,
  pcrs-de-la-metropole-de-lyon-habillage-enveloppe (Licence Ouverte 2.0).
See src/inventory.js for the compact codes and the default dimensions.
"""
import base64
from collections import Counter, defaultdict
import json
import gzip
import math
import pickle
import sys
import zlib
from pathlib import Path
from urllib.request import urlopen

CACHE = Path('.geo/inventory')
# Public GeoServer layers from the corresponding data.gouv.fr resource URLs.
LAYERS = {
    'bench': 'adr_voie_lieu.adrbanc_latest',
    'basket': 'gin_nettoiement.gincorbeille',
    'tap': 'adr_voie_lieu.adrbornefontaine_latest',
    'toilet': 'lyon.toilettepublique_latest',
    'glass': 'gic_collecte.siloverre',
    'trash': 'gic_collecte.orduresmenageres',
    'recycling': 'gic_collecte.collecteselective',
    'compost': 'gic_collecte.bornecompost',
}


def fetch():
    CACHE.mkdir(parents=True, exist_ok=True)
    for key, layer in LAYERS.items():
        scope = 'ville-de-lyon' if key == 'toilet' else 'metropole-de-lyon'
        url = (f'https://data.grandlyon.com/geoserver/{scope}/ows?SERVICE=WFS&VERSION=2.0.0'
               f'&request=GetFeature&typename={scope}:{layer}&outputFormat=application/json&SRSNAME=EPSG:4326')
        with urlopen(url, timeout=100) as response:
            data = response.read(25_000_000)
        obj = json.loads(data)
        if len(obj['features']) != int(obj['numberMatched']):
            raise RuntimeError(f'{key} response was truncated')
        print(key, len(obj['features']), len(data), flush=True)
        (CACHE / f'{key}.json').write_bytes(data)


def footprints():
    # Category 03 includes street furniture AND unrelated road equipment.
    # Do not infer the equipment type from a polygon alone.
    url = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?SERVICE=WFS&VERSION=2.0.0'
           '&request=GetFeature&typename=metropole-de-lyon:pub_pcrs.habillageenveloppepcrs'
           '&outputFormat=application/json&SRSNAME=EPSG:4326&sortBy=gid'
           '&CQL_FILTER=idcategoriethematique%3D%2703%27')
    CACHE.mkdir(parents=True, exist_ok=True)
    polygons = {}
    start = 0
    while True:
        with urlopen(url+f'&count=10000&startIndex={start}', timeout=120) as response:
            page = json.load(response)
        if not page['features']:
            raise RuntimeError('Empty page')
        for item in page['features']:
            if item['geometry']['type'] == 'Polygon':
                polygons[item['id']] = item['geometry']['coordinates'][0]
        start += len(page['features'])
        print(start, page['numberMatched'], len(polygons), flush=True)
        if start >= int(page['numberMatched']):
            break
    with gzip.open(CACHE / 'footprints.json.gz', 'wt') as f:
        json.dump(list(polygons.values()), f, separators=(',', ':'))


def variant(kind, props):
    if kind == 'bench':
        material = props.get('materiau') or ''
        if 'bois' in material:
            code = 5 if 'béton' in material or 'gabion' in material else 1
        elif 'béton' in material or 'beton' in material:
            code = 2
        elif 'pierre' in material:
            code = 4
        elif 'métal' in material or 'acier' in material:
            code = 3
        else:
            code = 1  # same timber default as the original seat
        return code + (10 if props['dossier'] is False else 0)
    if kind == 'basket':
        ref = props.get('referencemobilier') or ''
        bag = ref.startswith('S_')
        if props['support'] == 'Support double':
            return 23 if bag else 24
        return 21 if bag else 25 if ref == 'B_Tulipe' else 22
    if kind == 'toilet' and props['gestnet'] != 'JCD':
        return None  # Many municipal facilities occupy part of a building.
    return {'tap': 30, 'toilet': 31, 'glass': 32, 'recycling': 33, 'trash': 34, 'compost': 35}[kind]


def rectangles():
    from lyon_sources import local, inside, geo
    with gzip.open(CACHE / 'footprints.json.gz') as f:
        for ring in json.load(f):
            if len(ring) < 4 or not inside(*local(*ring[0][:2])):
                continue
            shape = geo.Polygon([local(*p[:2]) for p in ring])
            if not .065 < shape.area < 10:
                continue
            box = shape.minimum_rotated_rectangle
            if box.geom_type != 'Polygon' or shape.area < box.area*.68:
                continue
            a,b,c = list(box.exterior.coords)[:3]
            w, d = math.dist(a,b), math.dist(b,c)
            if w > d:
                w,d = d,w
                c = a
            if w < .18 or d > 3.8:
                continue
            angle = round(math.degrees(math.atan2(c[0]-b[0], b[1]-c[1]))) % 180
            heights = [p[2] for p in ring if len(p)>2 and 100<p[2]<500]
            level = round(sum(heights)/len(heights)*10) if heights else 0
            yield (*box.centroid.coords[0], w,d,angle,level)


def build():
    from lyon_sources import local, inside, root
    from scipy.spatial import cKDTree
    # Keep the canonical OSM key when the records agree. Match across tile
    # boundaries before rounding and use a strict one-to-one assignment.
    originals = defaultdict(list)
    for kind,x,z,*_ in pickle.loads((root / 'points.pkl').read_bytes()):
        if kind in ('bench', 'waste_basket', 'drinking_water'):
            originals[kind].append((x,z))
    rows = []
    for kind in LAYERS:
        features = json.loads((CACHE / f'{kind}.json').read_bytes())['features']
        values = {}
        for item in features:
            if not item['geometry']:
                continue
            x,z = local(*item['geometry']['coordinates'][:2])
            code = variant(kind, item['properties'])
            if code and inside(x,z):
                values[round(x*10),round(z*10)] = (x,z,code)
        old = originals.get({'basket':'waste_basket','tap':'drinking_water'}.get(kind,kind))
        if not old:
            rows.extend((kind,*v) for v in values.values())
            continue
        index = cKDTree(old)
        threshold = dict(bench=1.6, basket=3.25, tap=5)[kind]
        pairs = [(math.dist((x,z),old[j]),coord,j) for coord,(x,z,_) in values.items()
                 for j in index.query_ball_point((x,z),threshold)]
        taken, used = set(), set()
        for distance,coord,j in sorted(pairs):
            if j in taken or coord in used:
                continue
            x,z,code = values[coord]
            taken.add(j)
            used.add(coord)
            if kind == 'basket' and distance>.18:
                rows.append((kind,*old[j],-code))  # supersede approximate OSM position
                rows.append((kind,x,z,code))
            else:
                rows.append((kind,*old[j],code))
        for coord,(x,z,code) in values.items():
            if coord not in used and index.query((x,z))[0]>threshold*.65:
                rows.append((kind,x,z,code))
        print(kind, len(old), 'existing,',len(used),'matched',flush=True)

    # PCRS category 03 is ambiguous. Require a nearby typed observation
    # and a plausible plan size before using a footprint's axis or extent.
    footprints = list(rectangles())
    index = cKDTree([r[:2] for r in footprints])
    candidates = []
    for i,(kind,x,z,code) in enumerate(rows):
        if code < 0:
            continue
        radius = .72 if kind in ('basket','tap') else 1.15
        for j in index.query_ball_point((x,z),radius):
            px,pz,w,d,angle,level = footprints[j]
            if kind=='bench':
                valid = .36<=w<=.80 and 1.15<=d<=2.45 and d/w>=2.15
            elif kind=='basket':
                valid = .34<=w<=.64 and d<=(1.15 if code in (23,24) else .66)
            elif kind=='toilet':
                valid = 1.38<=w<=2.45 and 2.10<=d<=3.35
            elif kind=='tap':
                valid = .26<=w<=.49 and d<=.68
            else:
                valid = .72<=w<=1.84 and d<=1.9 and d/w<1.6
            if valid:
                candidates.append((math.hypot(x-px,z-pz),i,j))
    sizes, taken = {}, set()
    for _,i,j in sorted(candidates):
        if i not in sizes and j not in taken:
            sizes[i] = footprints[j]
            taken.add(j)
    print('PCRS results', Counter(rows[i][0] for i in sizes),flush=True)
    tiles=defaultdict(list)
    counts=Counter()
    for i,(kind,x,z,code) in enumerate(rows):
        key = math.floor(x/240)*1000+math.floor(z/240)
        data=[round(x*10), round(z*10),code]
        if i in sizes:
            px,pz,w,d,angle,level = sizes[i]
            # Rotationally symmetric containers have no meaningful heading.
            if d/w<1.12:
                angle=-1
            data.extend([round(w*100),round(d*100),angle,level,round((px-x)*100),round((pz-z)*100)])
        tiles[key].append(data)
        counts[kind if code>0 else 'superseded'] += 1
    packed={}
    for key in sorted(tiles):
        data=json.dumps(sorted(tiles[key]),separators=(',',':')).encode()
        packed[key]=base64.b64encode(zlib.compress(data,9)).decode()
    target=Path('src/map/inventory.js')
    target.write_text('// scripts/inventory.py — Métropole et Ville de Lyon (LO 2.0), OSM contributors (ODbL)\n'
                      + 'export default '+json.dumps(packed,separators=(',',':'))+'\n', encoding='utf8')
    print(counts,target.stat().st_size, 'bytes')


if __name__ == '__main__':
    if '--fetch' in sys.argv:
        fetch()
    if '--footprints' in sys.argv:
        footprints()
    build()
