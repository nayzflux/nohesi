"""Public entrance points and candidate physical stores. See commerce.md."""
import argparse
import base64
import csv
import gzip
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import zlib
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = Path(os.environ.get('LYON_WORK', 'F:/lyon-work')) / 'commerce'
BAN = 'https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-69.csv.gz'
WFS = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?SERVICE=WFS&VERSION=2.0.0'
       '&request=GetFeature&outputFormat=application/json&SRSNAME=EPSG:2154&typename=metropole-de-lyon:')
PLU = WFS+'plu_h_opposable.plucommersurf'
# Filter before transfer. No names of legal units, representatives, identifiers, contact details, etc.
TYPES = {
    '10.71C': 'bakery', '10.71D': 'pastry', '47.11B': 'convenience', '47.11C': 'convenience',
    '47.11D': 'supermarket', '47.21Z': 'greengrocer', '47.22Z': 'butcher', '47.24Z': 'pastry',
    '47.25Z': 'wine', '47.26Z': 'tobacco', '47.29Z': 'grocery', '47.41Z': 'computer',
    '47.42Z': 'mobile_phone', '47.43Z': 'electronics', '47.61Z': 'books', '47.62Z': 'newsagent',
    '47.64Z': 'sports', '47.71Z': 'clothes', '47.72A': 'shoes', '47.73Z': 'pharmacy',
    '47.75Z': 'cosmetics', '47.76Z': 'florist', '47.77Z': 'jewelry', '47.78A': 'optician',
    '56.10A': 'restaurant', '56.10C': 'fast_food', '56.30Z': 'bar', '96.01B': 'dry_cleaning',
    '96.02A': 'hairdresser', '96.02B': 'beauty',
}
SIRENE = WFS+'insee.sirene&propertyName=the_geom,enseigne,adresse,insee,activitenaf,datemaj&CQL_FILTER='+urllib.parse.quote(
    "enseigne IS NOT NULL AND denomination IS NOT NULL AND employeur=true AND activitenaf IN (" +
    ','.join(map(repr, TYPES))+")")


def fetch():
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, url in [('adresses-69.csv.gz', BAN), ('plu.json', PLU), ('sirene.json', SIRENE)]:
        path = CACHE/name
        if not path.exists():
            tmp = path.with_suffix('.tmp')
            with urllib.request.urlopen(url, timeout=100) as response:
                tmp.write_bytes(response.read())
                print(name, response.headers.get('Last-Modified'), tmp.stat().st_size)
            if name.endswith('.json'):
                features(tmp)
            tmp.replace(path)


def features(path):
    data = json.loads(path.read_bytes())
    if int(data['numberMatched']) != len(data['features']) or not data['crs']['properties']['name'].endswith('2154'):
        raise ValueError(f'Incomplete or unexpected projection: {path}')
    return data['features']


def local(lon, lat):
    return (lon-4.83365)*77800, (45.7578-lat)*111140


def addresses():
    with gzip.open(CACHE/'adresses-69.csv.gz', 'rt', encoding='utf8') as fp:
        for a in csv.DictReader(fp, delimiter=';'):
            x, z = local(float(a['lon']), float(a['lat']))
            if not (-5760 <= x < 7200 and -5760 <= z < 7680) or not a['numero'].isdigit():
                continue
            if a['type_position'] != 'entrée' or not a['nom_voie'] or not int(a['numero']):
                continue
            yield a, x, z


def index():
    streets = defaultdict(set)
    cities = {}
    for a, x, z in addresses():
        city = re.sub(r' Arrondissement$', '', a['nom_commune'])
        zone = cities.setdefault((city, a['code_postal']), len(cities))
        streets[a['nom_voie'], zone].add((int(a['numero']), a['rep'].strip(), round(10*x), round(10*z)))
    rows = []
    count = 0
    for (name, zone), points in sorted(streets.items()):
        row = [name, zone]
        x = z = 0
        # Per-street deltas, no global flattening of individual address records in game.
        for n, rep, ax, az in sorted(points):
            row.extend((f'{n} {rep}' if rep else n, ax-x, az-z))
            x, z = ax, az
            count += 1
        rows.append(row)
    raw = json.dumps([list(cities), rows], ensure_ascii=False, separators=(',', ':')).encode()
    encoded = base64.b64encode(zlib.compress(raw, 9)).decode()
    (ROOT/'src/map/commerce-addresses.js').write_text(
        "// Base Adresse Nationale 69 (IGN, Licence Ouverte 2.0) · scripts/geo/commerce_sources.py\n"
        f"export default '{encoded}'\n", encoding='utf8')
    print(f'{count} entrances on {len(streets)} streets, {len(cities)} postal zones, {len(encoded):,} bytes')


def osm_shops():
    import osmium
    import shapely as geo
    from heritage_sources import project

    class Shops(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.items = []
            self.factory = osmium.geom.WKBFactory()

        def item(self, obj, shape):
            t = obj.tags
            typ = t.get('shop') or t.get('amenity')
            if not t.get('shop') and typ not in ('restaurant', 'fast_food', 'cafe', 'bank', 'bar', 'pharmacy'):
                return
            name = t.get('name') or t.get('brand') or ''
            street = t.get('addr:street') or t.get('contact:street') or ''
            number = t.get('addr:housenumber') or t.get('contact:housenumber') or ''
            geometry = shape()
            if geometry is not None:
                self.items.append([name, typ, street, number, geo.to_wkt(geometry, rounding_precision=2)])

        def node(self, n):
            if n.tags:
                self.item(n, lambda: geo.Point(*local(n.location.lon, n.location.lat)))

        def area(self, obj):
            def outline():
                try:
                    return project(geo.from_wkb(self.factory.create_multipolygon(obj)))
                except RuntimeError:
                    return None
            self.item(obj, outline)

    path = ROOT/'.geo/lyon.osm.pbf'
    data = CACHE/'osm-shops.json'
    if not data.exists() or path.stat().st_mtime > data.stat().st_mtime:
        scan = Shops()
        scan.apply_file(str(path), locations=True)
        data.write_text(json.dumps(scan.items, ensure_ascii=False), encoding='utf8')
    return json.loads(data.read_bytes())


def candidates():
    sys.path.insert(0, str(ROOT/'.geo/lib'))
    import pickle
    import shapely as geo
    from pyproj import Transformer
    from heritage_sources import normalize, project
    from math import hypot

    stats = Counter()
    unproject = Transformer.from_crs(2154, 4326, always_xy=True).transform
    rules = defaultdict(list)
    for f in features(CACHE/'plu.json'):
        p = project(geo.transform(geo.geometry.shape(f['geometry']), unproject, interleaved=False))
        rules[f['properties']['type']].append(p)
    zones = [geo.STRtree(rules[k]) for k in ('TOUTACTI', 'STRICT')]

    ban = defaultdict(list)
    for a, x, z in addresses():
        number = (a['numero']+' '+a['rep']).strip()
        address = normalize(number+' '+a['nom_voie'])
        ban[(a['code_insee'], address)].append((x, z, number, a['nom_voie']))

    # Never choose between tenants at one address or arbitrarily place shops
    # inside a mall. Only consider a single entrance in the same commune.
    stores = defaultdict(list)
    for f in features(CACHE/'sirene.json'):
        a = f['properties']
        key = (a['insee'], normalize(a['adresse'] or ''))
        stores[key].append(f)

    def label(s):
        return ''.join(t for t in normalize(s).split() if t not in ('le','la','les','de','du','des','lyon'))

    def family(t):
        for group in ('restaurant fast_food cafe bar pub', 'supermarket convenience grocery deli greengrocer',
                      'hairdresser beauty barber', 'shoes fashion clothes', 'bakery pastry chocolate'):
            if t in group.split():
                return group
        return t

    shops = osm_shops()
    shapes = geo.from_wkt([s[4] for s in shops])
    tree = geo.STRtree(shapes)
    def duplicate(p, name, typ, address):
        for i in tree.query(p, 'dwithin', distance=45):
            other, trade, street, number, _ = shops[i]
            first, second = label(name), label(other)
            if second and (first == second or min(len(first),len(second))>=4 and
                           (first in second or second in first)):
                return True
            same_door = normalize(number+' '+street) == address
            d = p.distance(shapes[i])
            if same_door or d < 3.2 or family(typ) == family(trade) and d < 9:
                return True
        return False

    # Reject the entire protected footprint (including sites matched to one
    # part of a larger shell) before looking at the renderer's wall spans.
    atlas = ROOT/'.geo/atlas'
    protected = defaultdict(set)
    for rec in json.loads((atlas/'heritage-match.json').read_bytes()):
        for k, i in rec['models']+rec['parts']:
            protected[k].add(i)
    volumes = []
    for k, ids in protected.items():
        tile = pickle.loads((atlas/f'buildings/{k}.pkl').read_bytes())
        volumes.extend(tile[i][0] for i in ids if i in tile)
    heritage = geo.STRtree(volumes)

    # A number can be added to an already mapped OSM shop without changing
    # either its sign or its placement. No reuse of an entrance across signs.
    # Resolve back to the exact decimetre tuple used in the packed game:
    # rounding the survey first to cm then dm can shift one axis by 10 cm.
    packed = json.loads((ROOT/'src/map/tiles.js').read_text(encoding='utf8').split('export default ')[1])
    points = {}
    def packed_key(i):
        px, pz = shapes[i].x, shapes[i].y
        tile = str(int(px//240)*1000+int(pz//240))
        if tile not in packed:
            return None
        if tile not in points:
            records = json.loads(zlib.decompress(base64.b64decode(packed[tile])))[5]
            points[tile] = [p for p in records if p[0] == 'shop']
        hits = [f'{p[1]},{p[2]},{p[4]}' for p in points[tile]
                if abs(p[1]-px*10) <= .56 and abs(p[2]-pz*10) <= .56
                and p[4] == shops[i][1] and p[3] == shops[i][0][:30]]
        return hits[0] if len(hits) == 1 else None

    matches = defaultdict(list)
    for key, group in sorted(stores.items()):
        if len(group) != 1 or len(ban.get(key, ())) != 1:
            continue
        x, z, number, street = ban[key][0]
        f = group[0]
        a = f['properties']
        sx, sz = local(*unproject(*f['geometry']['coordinates']))
        if hypot(x-sx,z-sz) > 15 or len(normalize(a['enseigne'])) < 3:
            continue
        typ = TYPES[a['activitenaf']]
        nearby = [i for i in tree.query(geo.Point(x,z), 'dwithin', distance=12)
                  if shapes[i].geom_type == 'Point' and normalize(shops[i][0]) == normalize(a['enseigne'])
                  and family(shops[i][1]) == family(typ)]
        if len(nearby) == 1:
            i = nearby[0]
            if shops[i][3] or shops[i][2] and normalize(shops[i][2]) != normalize(street):
                continue
            tag = packed_key(i)
            if not tag:
                continue
            matches[tag].append([street, number, round(x*10), round(z*10)])
    numbers = {k:v[0] for k,v in sorted(matches.items()) if len(v) == 1}
    raw = json.dumps(numbers, ensure_ascii=False, separators=(',', ':')).encode()
    encoded = base64.b64encode(zlib.compress(raw, 9)).decode()
    (ROOT/'src/map/commerce-numbers.js').write_text(
        "// Sirene (Métropole de Lyon), BAN (IGN), © OSM contributors · scripts/geo/commerce_sources.py\n"
        f"export default '{encoded}'\n", encoding='utf8')
    print(len(numbers), 'OSM addresses cross-checked', len(encoded), 'bytes')

    found = []
    for key, group in sorted(stores.items()):
        if len(group) != 1 or len(ban.get(key, ())) != 1:
            continue
        x, z, number, street = ban[key][0]
        if not (-5759 < x < 7199 and -5759 < z < 7679):
            continue
        f = group[0]
        a = f['properties']
        sx, sz = local(*unproject(*f['geometry']['coordinates']))
        if hypot(x-sx,z-sz) > 15:
            continue
        stats['unique entrance'] += 1
        typ = TYPES[a['activitenaf']]
        name = ' '.join((a['enseigne'] or '').split())
        if not 3 <= len(name) <= 35 or re.search(r'@|https?|\b(?:M|MR|MME|CHEZ M|SAS|SARL|EURL|EI|SASU|ND)\b|\d{5}',name):
            continue
        p = geo.Point(x,z)
        if duplicate(p,name,typ,key[1]):
            continue
        stats['not OSM'] += 1
        if len(heritage.query(p,'dwithin',distance=8)):
            continue
        zone = max((i for i,t in enumerate(zones, 1) if len(t.query(p,'dwithin',distance=1.5))), default=0)
        stats['zone '+str(zone)] += 1
        found.append([round(x,2), round(z,2), street, number, typ, name, zone])
    # BAN can assign different doors to the same shop on a corner.
    unique = [r for r in found if not any(r is not q and hypot(r[0]-q[0],r[1]-q[1])<35 and
                                          label(r[5]) == label(q[5]) for q in found)]
    print(stats, len(unique), 'unambiguous records')
    (CACHE/'candidates.json').write_text(json.dumps(unique, ensure_ascii=False), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--index', action='store_true')
    parser.add_argument('--candidates', action='store_true')
    args = parser.parse_args()
    if args.fetch:
        fetch()
    if args.index:
        index()
    if args.candidates:
        candidates()
