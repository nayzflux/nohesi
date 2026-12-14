"""Reproducible architectural inventory. See heritage.md for scope and precision."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import shapely as geo

HERE = Path(__file__).resolve().parent
DEST = HERE / 'heritage.json.gz'


def inventory(path=DEST):
    """Read the offline inventory. Geometries are in game (x,z) metres."""
    with gzip.open(path, 'rt', encoding='utf8') as fp:
        for record in json.load(fp)['features']:
            record['geometry'] = geo.from_wkt(record['geometry'])
            yield record


GEO = Path(os.environ.get('LYON_GEO', HERE.parents[1] / '.geo'))
CACHE = Path(os.environ.get('LYON_WORK', 'F:/lyon-work')) / 'heritage'
WFS = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?SERVICE=WFS&VERSION=2.0.0&request=GetFeature'
       '&outputFormat=application/json&SRSNAME=EPSG:2154&typename=metropole-de-lyon:')
IGN = ('https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&request=GetFeature&outputFormat=application/json'
       '&srsName=EPSG:2154&typename=wfs_sup:generateur_sup_s&CQL_FILTER=suptype%3D%27ac1%27%20AND%20'
       'BBOX(the_geom,836560,6511350,850980,6525240,%27EPSG:2154%27)&count=5000')
POP = 'https://ministere-culture.s3.sbg.io.cloud.ovh.net/POP/'
CODES = {str(69380+i): f'LYON{i}E' for i in range(1, 10)} | {'69266': 'VILLEURBANNE'}
URLS = {
    'plu.json': WFS+'plu_h_opposable.plupaysag',
    'adr_voie_lieu.adrarrond.json': WFS+'adr_voie_lieu.adrarrond',
    'adr_voie_lieu.adrcomgl_2024.json': WFS+'adr_voie_lieu.adrcomgl_2024',
    'ac1-s.json': IGN, 'mh.csv': POP+'merimee.csv', 'acr.csv': POP+'merimee_acr.csv',
    **{town+'.pdf': f'https://pluh.grandlyon.com/data/communes/{town}/pdf/{town}-EBP.pdf'
       for town in CODES.values()},
}


def fetch(offline):
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, url in URLS.items():
        dest = CACHE / name
        if not dest.exists():
            if offline:
                raise FileNotFoundError(dest)
            temp = dest.with_suffix('.tmp')
            subprocess.run(['curl.exe' if os.name == 'nt' else 'curl', '-fsSL', '--compressed', '--retry', '2',
                            '--max-time', '240', url, '-o', str(temp)], check=True)
            temp.replace(dest)


def project(g):
    # The playable vector map uses lyon_sources.local(), not the rotated
    # Lambert grid used by common.py for raster acquisition.
    from shapely.affinity import affine_transform
    return affine_transform(g, [77800, 0, 0, -111140, -4.83365*77800, 45.7578*111140])


def layer(name):
    from pyproj import Transformer
    unproject = Transformer.from_crs(2154, 4326, always_xy=True).transform
    d = json.loads((CACHE/(name+'.json')).read_bytes())
    if int(d['numberMatched']) != len(d['features']) or not d['crs']['properties']['name'].endswith('2154'):
        raise ValueError(f'Incomplete or unexpected projection: {name}')
    if name == 'address':
        import numpy as np
        x, y = unproject(*np.array([f['geometry']['coordinates'] for f in d['features']]).T)
        points = geo.points((x-4.83365)*77800, (45.7578-y)*111140)
        for f, g in zip(d['features'], points):
            yield f['properties'], g
        return
    for f in d['features']:
        g = geo.geometry.shape(f['geometry'])
        g = project(geo.transform(g, unproject, interleaved=False))
        yield f['properties'], g if g.is_valid else geo.make_valid(g)


def suburbs():
    regions = {a['insee']: b for layer_name in ('adr_voie_lieu.adrarrond', 'adr_voie_lieu.adrcomgl_2024')
               for a, b in layer(layer_name) if a['insee'] in CODES}
    assert regions.keys() == CODES.keys()
    for g in regions.values():
        geo.prepare(g)
    return regions


def normalize(s):
    return ' '.join(re.findall('[0-9a-z]+', unicodedata.normalize('NFD', s.lower()).replace('œ', 'oe')
                               .encode('ascii', 'ignore').decode()))


def survey():
    """Cache factual OSM tags and polygons only. Build from the same extract as the game."""
    import osmium
    inp = GEO/'lyon.osm.pbf'
    dig = hashlib.sha256(inp.read_bytes()).hexdigest()
    cached = CACHE/('osm2-'+dig[:16]+'.json.gz')
    if not cached.exists():
        columns = ('name', 'building', 'architect', 'building:architecture', 'start_date', 'height',
                   'building:levels', 'historic', 'heritage', 'ref:mhs', 'ref:FR:merimee', 'wikidata', 'wikipedia',
                   'amenity', 'religion', 'tourism', 'man_made', 'railway', 'leisure',
                   'addr:housenumber', 'addr:street', 'addr:place')
        processor = (osmium.FileProcessor(str(inp)).with_locations().with_areas()
                     .with_filter(osmium.filter.EntityFilter(osmium.osm.NODE | osmium.osm.AREA))
                     .with_filter(osmium.filter.KeyFilter(*columns[1:])))
        factory = osmium.geom.WKBFactory()
        with gzip.open(cached.with_suffix('.tmp'), 'wt', encoding='utf8', compresslevel=2) as fp:
            for obj in processor:
                t = obj.tags
                if t.get('location') == 'underground' or t.get('parking') == 'underground':
                    continue
                node = obj.is_node()
                p = obj.location if node else next(iter(obj.outer_rings()))[0].location
                if not (4.75 < p.lon < 4.93 and 45.69 < p.lat < 45.81):
                    continue
                if node:
                    ref = 'node/'+str(obj.id)
                    geometry = [p.lon, p.lat]
                else:
                    ref = ('way/' if obj.from_way() else 'relation/')+str(obj.orig_id())
                    geometry = factory.create_multipolygon(obj)
                tags = {k:v for k,v in t if k in columns}
                fp.write(json.dumps([ref, tags, geometry], ensure_ascii=False)+'\n')
        cached.with_suffix('.tmp').replace(cached)
    return dig, cached


# Some PDF spans lack ToUnicode. The subset's glyph indices follow Calibri,
# including its non-ASCII numbers. Only translate spans containing such codes.
_GL = str.maketrans(
    "Θ;Ϳ͕ͬ͘ϬϭϮϯϰϱϲϳϴϵ͖͗\x04\x11\x12\x18\x1c&',/:<>DEKWYZ^dhstyz\x7fĂďĐĚĞĨŐŚŝũŬůŵŶŽƉƋƌƐƚƵǀǁǆǇǌΣ\x17\x1d\x1eăąĕğĠġģŠŢƀƶƸƈͲʹ͛\x03",
    "&(),./0123456789:;ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz°ÇÈÉàâçèéêëîïôùûœ--’ ")


def page_data(page):
    import pymupdf
    lines = []
    for block in page.get_text('dict', flags=pymupdf.TEXT_CID_FOR_UNKNOWN_UNICODE)['blocks']:
        for line in block['lines']:
            parts = []
            for span in line['spans']:
                text = span['text']
                if 'Calibri' in span['font'] and re.search(r'[\x03-\x1f\u0100-\u03ff]', text):
                    text = text.translate(_GL).translate(str.maketrans('͚ͨͩΖƺǋ','«»‘’üÿ'))
                parts.append(text)
            lines.append(''.join(parts).strip())
            if re.search('Valeurs?', lines[-1]):
                break
        if lines and 'Valeur' in lines[-1]:
            break
    text = '\n'.join(lines)
    marker = re.search('[EÉ]lément Bâti Patrimonial', text)
    if not marker:
        title = next((b[4] for b in page.get_text('blocks') if 'Elément de Bâti Patrimonial' in b[4]), '')
        if title and 'Typologie' in page.get_text():
            num = re.search(r'(?m)^\d{1,3}(?= Elément|$)', title)[0]
            addr = title.split('Patrimonial')[1].strip().split('\n')[0]
            typ = re.search(r'Typologie\s*:\s*([^\n]+)', page.get_text())[1]
            return num, addr, typ, ''
        return
    address, sep, body = text[marker.end():].partition('Typologie')
    if not sep:
        return
    indices = re.findall(r'(?m)^(\d{1,3})\s*$', text[:marker.start()]+address)
    if not indices:
        return
    addr = re.sub(r'(?m)^\d{1,3}\s*$', '', address)
    body = body.split('Valeur')[0].strip(' :\n')
    typ, _, name = body.partition('Nom')
    def clean(s):
        return ' '.join(s.strip(' :\n').split()).replace('’ ', '’').replace('- ', '-')
    return indices[-1], clean(addr.replace('Références','')), clean(typ).split(' (')[0], clean(name)


def ebp():
    import pymupdf
    result = {}
    for code, town in CODES.items():
        with pymupdf.open(CACHE/(town+'.pdf')) as doc:
            for page in doc:
                row = page_data(page)
                if row:
                    num, address, typ, name = row
                    key = code+'_'+str(int(num))
                    if key in result:
                        raise ValueError(f'Duplicate EBP {key}')
                    result[key] = (address, typ, name, page.number+1)
    return result


EQUIP = {'lieuculte': 'Lieu de culte', 'musee': 'Musée', 'mairie': 'Mairie',
         'garefer': 'Gare ferroviaire', 'gareroutiere': 'Gare routière',
         'cinema': 'Cinéma', 'equiculture': 'Bibliothèque'}
URLS.update({k+'.json': WFS+'adr_voie_lieu.adr'+k for k in EQUIP})
URLS['address.json'] = (WFS+'adr_voie_lieu.adradresse&CQL_FILTER=inseecommune%20IN%20('
                        +','.join('%27'+code+'%27' for code in CODES)
                        +')&count=90000&propertyName=the_geom,identifiant,voie,numero,inseecommune')


def osm_kind(tags, building):
    cult = {'church': 'Église', 'cathedral': 'Cathédrale', 'chapel': 'Chapelle', 'synagogue': 'Synagogue',
            'mosque': 'Mosquée', 'temple': 'Temple', 'monastery': 'Monastère', 'religious': 'Édifice religieux'}
    culture = {'place_of_worship': 'Lieu de culte', 'townhall': 'Mairie', 'theatre': 'Théâtre',
               'arts_centre': 'Centre culturel', 'courthouse': 'Palais de justice', 'cinema': 'Cinéma',
               'library': 'Bibliothèque', 'monastery': 'Monastère', 'planetarium': 'Planétarium'}
    history = {'castle': 'Château', 'manor': 'Manoir', 'fort': 'Fort', 'palace': 'Palais',
               'ruins': 'Ruines', 'city_gate': 'Porte', 'monument': 'Monument',
               'archaeological_site': 'Site archéologique', 'tower': 'Tour', 'aqueduct': 'Aqueduc'}
    if building in cult:
        return cult[building]
    if tags.get('historic') in history:
        return history[tags['historic']]
    if tags.get('amenity') in culture:
        return culture[tags['amenity']]
    if tags.get('tourism') == 'museum':
        return 'Musée'
    if tags.get('man_made') in ('water_tower', 'communications_tower', 'windmill', 'lighthouse'):
        return 'Tour'
    if tags.get('heritage') or tags.get('ref:mhs'):
        return 'Patrimoine'
    if not building:
        return None
    if building in ('train_station','stadium','castle','museum','theatre','government','palace'):
        return {'train_station':'Gare', 'stadium':'Stade', 'castle':'Château', 'museum':'Musée',
                'theatre':'Théâtre', 'government':'Bâtiment public', 'palace':'Palais'}[building]
    if tags.get('leisure') == 'stadium':
        return 'Stade'
    if tags.get('historic') or tags.get('building:architecture') or tags.get('architect'):
        return 'Architecture documentée'
    if tags.get('name'):
        for field, threshold in [('height', 32), ('building:levels', 10)]:
            match = re.match(r'\d+(?:\.\d+)?', tags.get(field,''))
            if match and float(match[0]) >= threshold:
                return 'Tour'
        if tags.get('wikidata') or tags.get('wikipedia') or tags.get('tourism') == 'attraction':
            return 'Édifice documenté'


def official_notices():
    for key in ('mh','acr'):
        with (CACHE/(key+'.csv')).open(encoding='utf-8-sig', newline='') as fp:
            for a in csv.DictReader(fp, delimiter='|'):
                code = a.get('INSEE') or a.get('COG_Insee_lors_de_la_protection')
                if code not in CODES and code != '69123':
                    continue
                rid = a.get('Reference') or a['Reference_de_la_notice']
                name = a.get('Titre_courant') or a.get('Titre_editorial_de_la_notice')
                typ = a.get('Denominations') or a.get('Denomination_de_l_edifice') or 'Édifice'
                coord = a.get('Coordonnees') or a.get('coordonnees_au_format_WGS84')
                point = project(geo.Point(*reversed(list(map(float,coord.split(',')))))) if coord else None
                yield key+':'+rid, name, typ.split(';')[0].capitalize(), a['Adresse_forme_editoriale'], point


def collect(cache):
    # The routing maps are square. Use the actual administrative outlines,
    # including the parts of Villeurbanne that may extend outside a built tile.
    regions = suburbs()
    merged = geo.union_all(list(regions.values()))
    geo.prepare(merged)
    def code_for(g):
        p = g if g.geom_type == 'Point' else g.representative_point()
        if not merged.covers(p):
            return
        return next((key for key, area in regions.items() if area.covers(p)), None)

    entries = []
    def add(ref, g, typ, name='', address='', **extra):
        code = code_for(g)
        if code:
            entries.append(dict(id=ref, geometry=g, insee=code, type=typ or 'Édifice',
                                name=name or '', address=address or '', sources=[ref], **extra))
            return entries[-1]

    fiches = ebp()
    for a,g in layer('plu'):
        uid = a['uid']
        if uid[:5] in CODES:
            addr, typ, name, page = fiches[uid]
            if typ=='null' or not typ:
                typ = 'Édifice patrimonial'
            if not add('plu:'+uid, g, typ, name, addr, page=page):
                raise ValueError(f'Outside area {uid}')
    # AC1 generators can actually be protection perimeters of hundreds
    # of hectares. Do not assign whole districts to a single monument.
    by_ref = defaultdict(list)
    for a,g in layer('ac1-s'):
        if g.area <= 40000:
            row = add('ac1:'+a['idgen'], g, 'Monument historique', a['nomsuplitt'])
            if row:
                # Verified cross-references by act date, location and
                # subject when POP has neither a point nor an OSM link.
                ref = {'1907198946': 'PA00117984', '1907198938': 'PA00118137',
                       '1907198912': 'PA00117869', '1907198918': 'PA69000023',
                       '2212130029': 'PA69000069'}.get(a['idgen'].split('-')[-2])
                if ref:
                    by_ref['mh:'+ref].append(row)
    for k, kind in EQUIP.items():
        for a,g in layer(k):
            add(k+':'+str(a['gid']), g, kind, a['nom'], (a.get('address') or {}).get('streetAddress'))

    print('Local authorities', Counter(r['id'].split(':')[0] for r in entries), flush=True)
    with gzip.open(cache, 'rt', encoding='utf8') as fp:
        for line in fp:
            ref, tags, geom = json.loads(line)
            b = tags.get('building')
            if b in ('no', 'roof', 'garage', 'garages', 'shed', 'construction'):
                b = None
            kind = osm_kind(tags,b)
            if not kind:
                continue
            g = project(geo.Point(*geom) if isinstance(geom,list) else geo.from_wkb(geom))
            if g.area>60000 and not b and not tags.get('ref:mhs'):
                continue  # UNESCO historic district, campuses, etc.
            if not g.is_valid:
                g = geo.make_valid(g)
            addr = tags.get('addr:street') or tags.get('addr:place') or ''
            if addr and tags.get('addr:housenumber'):
                addr = tags['addr:housenumber']+' '+addr
            row = add('osm:'+ref,g,kind,tags.get('name'),addr)
            if row:
                if tags.get('name') == 'Aqueduc romain du Gier' and kind == 'Site archéologique':
                    by_ref['mh:PA00117782'].append(row)
                if tags.get('wikidata'):
                    row['wikidata'] = tags['wikidata']
                for mh in re.findall(r'PA\d+',tags.get('ref:mhs','')):
                    by_ref['mh:'+mh].append(row)

    print('OSM',len(entries),'cumulative targets',len(by_ref),'MH refs',flush=True)
    # Exact street numbers in the municipal building address file. Also use
    # them for labels where a single address falls on a surveyed footprint.
    points, labels, by_address = [], [], defaultdict(list)
    for a,g in layer('address'):
        if not a['identifiant']:
            continue
        label = a['numero']+' '+a['voie']
        by_address[normalize(label)].append(len(points))
        labels.append((label, 'address:'+a['identifiant']))
        points.append(g)
    addresses = geo.STRtree(points)
    for item in entries:
        if item['address']:
            continue
        shape = item['geometry']
        hits = addresses.query(shape, predicate='dwithin', distance=.35)
        if len(hits):
            i = min(hits, key=lambda ix: (points[ix].distance(shape.centroid), labels[ix]))
            item['address'], item['addressRef'] = labels[i]

    missing = []
    notices = {}
    for ref, name, typ, addr, point in official_notices():
        notices[ref] = dict(name=name, type=typ, address=addr)
        owners = by_ref[ref]
        if owners:
            for row in owners:
                row['sources'].append(ref)
                if row['type'] in ('Patrimoine','Monument historique'):
                    row['type'] = typ
                if not row['name'] or row['name'] == 'Immeuble':
                    row['name'] = name
                if addr:
                    row['address'] = addr
                    row.pop('addressRef',None)
            continue
        fallback = {}
        if point is None or not code_for(point):
            match = by_address[normalize(addr.split(';')[0])]
            if len(match)==1:
                point = points[match[0]]
                fallback['addressRef'] = labels[match[0]][1]
            else:
                missing.append((ref, name, addr))
                continue
        add(ref, point, typ, name, addr, **fallback)
    return entries, missing, notices


def combine(items):
    """Match duplicate footprints, then assign point records to one existing site.

    Use a single representative per group, not transitive proximity clustering:
    a multi-building protection does not justify coalescing a whole block.
    """
    exact = [r for r in items if r['geometry'].area > 0]
    pins = [r for r in items if r['geometry'].geom_type == 'Point']
    assert len(exact)+len(pins) == len(items)
    def key(row):
        return row['id'].split(':')[0]
    rank = ['plu','ac1',*EQUIP,'osm','mh','acr']
    def priority(row):
        return (rank.index(key(row)), row['id'])
    def protected(row):
        return {s for s in row['sources'] if s.startswith('mh:')}

    def compatible(first,second):
        a,b = protected(first),protected(second)
        return not a or not b or not a.isdisjoint(b)

    def attach(item, candidate):
        item['sources'].extend(candidate['sources'])
        if candidate.get('address') and (not item['address'] or
                ('addressRef' in item and 'addressRef' not in candidate and protected(candidate))):
            item['address'] = candidate['address']
            item.pop('addressRef',None)
            if 'addressRef' in candidate:
                item['addressRef'] = candidate['addressRef']
        if not item.get('wikidata') and candidate.get('wikidata'):
            item['wikidata'] = candidate['wikidata']
        if candidate['name'] and (not item['name'] or item['name'] in ('Maison','Immeuble','Vestiges')):
            item['name'] = candidate['name']
        if item['type'] in ('Monument historique','Lieu de culte','Patrimoine','Édifice patrimonial'):
            if candidate['type'] not in ('Patrimoine','Édifice documenté','Architecture documentée'):
                item['type'] = candidate['type']
    ordered = sorted(exact,key=priority)
    tree = geo.STRtree([r['geometry'] for r in ordered])
    out = {}
    for i, row in enumerate(ordered):
        g = row['geometry']
        candidate = None
        for j in sorted(tree.query(g)):
            if j not in out:
                continue
            dst = out[j]
            if not compatible(row,dst) or (key(row)==key(dst) and key(row)=='plu'):
                continue
            h = dst['geometry']
            if min(g.area,h.area)<.56*max(g.area,h.area):
                continue
            overlap = g.intersection(h).area
            score = overlap/max(g.area,h.area)
            if score>=.6 and overlap>=.79*min(g.area,h.area):
                candidate = max(candidate or (0,0), (score,-j))
        if candidate:
            attach(out[-candidate[1]],row)
        else:
            out[i]=row
    solitary = []
    for row in sorted(pins,key=priority):
        p = row['geometry']
        choices = []
        for j in tree.query(p, predicate='dwithin', distance=1.5):
            if j in out and compatible(row,out[j]):
                g = out[j]['geometry']
                if protected(row) and out[j]['id'].startswith('ac1:') and not protected(out[j]):
                    # Several neighbouring street numbers can touch the
                    # same listed facade, without belonging to that site.
                    if normalize(row['name']) != normalize(out[j]['name']):
                        continue
                choices.append((p.distance(g),g.area,j))
        if choices:
            attach(out[min(choices)[2]],row)
        else:
            other = next((r for r in solitary if row['name'] and normalize(row['name'])==normalize(r['name'])
                          and p.distance(r['geometry'])<15 and compatible(row,r)), None)
            if other:
                attach(other,row)
            else:
                solitary.append(row)
    result = []
    for row in list(out.values())+solitary:
        row['sources'] = sorted(set(row['sources']))
        if not row['name']:
            row['name'] = row['type'] + (' — '+row['address'] if row['address'] else '')
        row['geometry'] = geo.set_precision(row['geometry'], .01)
        assert not row['geometry'].is_empty and row['geometry'].is_valid
        result.append(row)
    result.sort(key=lambda r:r['id'])
    assert len({r['id'] for r in result}) == len(result)
    return result


def report(rows):
    print('Targets',len(rows),'geometries',Counter(r['geometry'].geom_type for r in rows))
    print('References',Counter(k.split(':')[0] for k in {v for r in rows for v in r['sources']}))
    print('With address',sum(bool(r['address']) for r in rows))
    for code, town in CODES.items():
        subset=[r for r in rows if r['insee']==code]
        print(town,len(subset),sum(r['geometry'].area>0 for r in subset))


def check(path):
    with gzip.open(path, 'rt', encoding='utf8') as fp:
        doc = json.load(fp)
    rows = list(inventory(path))
    ids, references = set(), set()
    for row in rows:
        rid, g = row['id'], row['geometry']
        assert rid not in ids and rid in row['sources']
        assert row['name'] and row['type'] and row['insee'] in CODES
        assert g.is_valid and not g.is_empty and g.geom_type in ('Point','Polygon','MultiPolygon')
        assert not rid.startswith('ac1:') or g.area < 40001
        assert not re.search(r'[\x00-\x1f\ufffd]',row['name']+row['address'])
        assert sum(s.startswith('mh:') for s in row['sources']) <= 1
        ids.add(rid)
        references.update(row['sources'])
    assert {row['insee'] for row in rows} == CODES.keys()
    assert set(doc['catalogue']) - references == {item[0] for item in doc['unlocated']}
    assert references <= doc['catalogue'].keys()
    assert all(src['page'] and src['address'] for k,src in doc['catalogue'].items() if k.startswith('plu:'))
    return rows


def build(offline):
    fetch(offline)
    digest, cache = survey()
    originals, missing, catalogue = collect(cache)
    catalogue.update({r['id']:{k:r[k] for k in ('name','type','address','addressRef','page') if r.get(k)}
                      for r in originals if r['id'] not in catalogue})
    rows = combine(originals)
    report(rows)
    print('Unlocated', missing)
    for item in rows:
        item['geometry'] = geo.to_wkt(item['geometry'], rounding_precision=2)
    manifest = {k:hashlib.sha256((CACHE/k).read_bytes()).hexdigest() for k in sorted(URLS)}
    manifest['lyon.osm.pbf'] = digest
    doc = dict(sha256=manifest, features=rows, catalogue=catalogue, unlocated=missing)
    blob = json.dumps(doc,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')
    DEST.write_bytes(gzip.compress(blob,mtime=0))
    check(DEST)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline',action='store_true',help='Use local cache only')
    parser.add_argument('--report',action='store_true',help='Inspect shipped file without downloading anything')
    args=parser.parse_args()
    if args.report:
        report(check(DEST))
    else:
        sys.path.insert(0,str(GEO/'lib'))
        build(args.offline)
