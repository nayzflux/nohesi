"""Cache PCRS de la Métropole de Lyon – Licence Ouverte 2.0.

Run from the project root. Only the offline geometry generator needs this cache.
The source describes gutter lines, separators and material boundaries, not just
kerbs. Facades follow the base of walls and are interrupted at doorways.
Zero / absent Z cannot constrain elevation and must not hide valid XY.
Each .npz contains EPSG:2154 XYZ coords[offsets[i]:offsets[i+1]] for one
continuous line. ids[i] identifies the source feature (possibly multipart).
Walls include types[i] (idtypemur) and stair/ramp edges include
types[i] (idcategoriethematique, 02 building / 03 street).
Piers use one line per ring.
polygon_offsets[j]:polygon_offsets[j+1] selects one polygon's rings,
exterior first. The survey gives ground levels, not structure heights.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, '.geo/lib')
import numpy as np


SOURCE = 'https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-'
CACHE = Path('.geo')
PAGE = 20000
# WFS layer, data.gouv.fr slug, optional feature classification.
LAYERS = {
    '': ('limitevoiriepcrs', 'limite-de-voirie', ''),
    'facades': ('facadepcrs', 'facade', ''),
    'walls': ('murpcrs', 'mur', 'idtypemur'),
    'piers': ('pilepontpcrs', 'pile-de-pont', ''),
    'stairs': ('marcheescalierpcrs', 'marche-escalier', 'idcategoriethematique'),
    'rails': ('railpcrs', 'rail', ''),
    'platforms': ('quairailpcrs', 'quai-rail', ''),
    'quays': ('quaifluviomaritimepcrs', 'quai-fluvio-maritime', ''),
}
# Bounds of lyon_sources.bounds transformed to Lambert-93, with > 70 m
# extra on each side so the outermost streets have both verges.
BOX = (836560, 6511350, 849980, 6525240)
WFS = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?service=WFS'
       '&version=2.0.0&request=GetFeature&typeNames=metropole-de-lyon:pub_pcrs.{layer}'
       '&outputFormat=application/json&srsName=EPSG:2154&bbox='
       + ','.join(map(str, BOX)) + ',EPSG:2154&propertyName=geom{fields}&sortBy=gid'
       + f'&count={PAGE}&startIndex=')


def read_page(start, args, prefix, url):
    compressed = prefix not in ('pcrs', 'pcrs-facades')
    suffix = '.json.gz' if compressed else '.json'
    pages = Path(os.environ.get('LYON_WFS', CACHE/'wfs'))
    path = pages / f'{prefix}-page-{start}{suffix}'
    if not path.exists() and not args.refresh and (CACHE/path.name).exists():
        path = CACHE/path.name  # unmodified legacy page cache
    fresh = args.refresh or not path.exists()
    if not fresh:
        raw = gzip.decompress(path.read_bytes()) if compressed else path.read_bytes()
    elif args.offline:
        raise FileNotFoundError(path)
    else:
        # A curl retry writing to stdout appends to a partially received page.
        # Start each retry with a fresh buffer.
        for attempt in range(3):
            try:
                raw = subprocess.check_output(['curl', '-fsS', '--compressed',
                                               '--max-time', '240', url + str(start)])
                break
            except subprocess.CalledProcessError:
                if attempt == 2:
                    raise
    data = json.loads(raw)
    total = int(data['numberMatched'])
    if (total <= start or data['numberReturned'] != min(PAGE, total-start)
            or len(data['features']) != data['numberReturned']
            or not data['crs']['properties']['name'].endswith('EPSG::2154')):
        raise ValueError(f'Incomplete page or wrong CRS at {start}')
    if fresh:
        path.parent.mkdir(exist_ok=True,parents=True)
        tmp = path.with_suffix('.tmp')
        tmp.write_bytes(gzip.compress(raw, compresslevel=2, mtime=0) if compressed else raw)
        tmp.replace(path)
    return data, hashlib.sha256(raw).hexdigest()


def pack_page(features, layer, last, field='', types=None, polygons=None):
    coords, lengths, ids = [], [], []
    for feature in features:
        prefix, key = feature['id'].rsplit('.', 1)
        if prefix != 'pub_pcrs.' + layer:
            raise ValueError(f'Wrong PCRS layer: {prefix}. Retry with --refresh.')
        gid = int(key)
        if gid <= last:
            raise ValueError('Overlapping or unsorted PCRS pages. Retry with --refresh.')
        last = gid
        geom = feature['geometry']
        if polygons is not None:
            if geom['type'] not in ('MultiPolygon', 'Polygon'):
                raise ValueError(f'Unexpected polygon geometry at {gid}')
            parts = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
            lines = []
            for rings in parts:
                if not rings or any(len(r) < 4 or r[0][:2] != r[-1][:2] for r in rings):
                    raise ValueError(f'Invalid PCRS ring at {gid}')
                polygons.append(len(rings))
                lines.extend(rings)
        elif geom['type'] == 'MultiLineString':
            lines = geom['coordinates']
        elif geom['type'] == 'LineString':
            lines = [geom['coordinates']]
        else:
            raise ValueError(f'Unexpected PCRS geometry at {gid}')
        if not lines:
            raise ValueError(f'Empty PCRS geometry at {gid}')
        if field:
            value = feature['properties'][field]
            types.extend(['' if value is None else str(value)] * len(lines))
        for line in lines:
            if len(line) < 2:
                raise ValueError(f'Degenerate PCRS line at {gid}')
            # Keep each piece separate, never join disconnected lines of one object.
            ids.append(gid)
            lengths.append(len(line))
            coords.extend(p if len(p) == 3 else [p[0], p[1], 0] for p in line)
    return np.asarray(coords, dtype='<f8'), lengths, ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for name in LAYERS:
        if name:
            group.add_argument('--' + name, action='store_const', dest='name', const=name,
                               help=f'cache pcrs-{name}.npz instead of pcrs.npz')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--refresh', action='store_true', help='replace cached WFS pages')
    mode.add_argument('--offline', action='store_true', help='require all pages on disk')
    args = parser.parse_args()
    prefix = 'pcrs-' + args.name if args.name else 'pcrs'
    layer, slug, field = LAYERS[args.name or '']
    url = WFS.format(layer=layer, fields=',' + field if field else '')
    source = SOURCE + slug
    types = []
    polygons = [] if args.name == 'piers' else None
    CACHE.mkdir(exist_ok=True)
    blocks, lengths, ids, pages = [], [], [], []
    start, total, last = 0, None, -1
    while total is None or start < total:
        data, digest = read_page(start, args, prefix, url)
        if total is None:
            total = int(data['numberMatched'])
        if total != int(data['numberMatched']):
            raise ValueError('PCRS changed during paging. Retry with --refresh.')
        xyz, sizes, keys = pack_page(data['features'], layer, last, field, types, polygons)
        last = keys[-1]
        blocks.append(xyz)
        lengths.extend(sizes)
        ids.extend(keys)
        pages.append(dict(start=start, timeStamp=data['timeStamp'], sha256=digest))
        start += len(data['features'])
        print(start, '/', total, flush=True)

    coords = np.concatenate(blocks)
    if not np.isfinite(coords).all():
        raise ValueError('Non-finite PCRS coordinates')
    offsets = np.cumsum([0, *lengths], dtype='<i8')
    z = coords[:, 2]
    stats = dict(features=total, lines=len(ids), vertices=len(z), zeroZ=int((z == 0).sum()),
                 plausibleZ=int(((z > 140) & (z < 550)).sum()))
    arrays = dict(coords=coords, offsets=offsets, ids=np.asarray(ids, dtype='<i8'))
    if polygons is not None:
        arrays['polygon_offsets'] = np.cumsum([0, *polygons], dtype='<i8')
        stats['polygons'] = len(polygons)
    if field:
        arrays['types'] = np.asarray(types, dtype=str)
        values, counts = np.unique(arrays['types'], return_counts=True)
        stats[field] = dict(zip(values.tolist(), counts.tolist()))
    tmp = CACHE / f'{prefix}.tmp.npz'
    save = np.savez if args.name in (None, 'facades') else np.savez_compressed
    save(tmp, **arrays)
    tmp.replace(CACHE / f'{prefix}.npz')
    report = dict(source=source, producer='Métropole de Lyon', licence='Licence Ouverte 2.0',
                  url=url, bbox=BOX, crs='EPSG:2154', stats=stats, pages=pages)
    (CACHE / f'{prefix}-report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(stats)


if __name__ == '__main__':
    main()
