"""Cache PCRS de la Métropole de Lyon – Limite de voirie / Façade, Licence Ouverte 2.0.

Run from the project root. Only the offline geometry generator needs this cache.
The source describes gutter lines, separators and material boundaries, not just
kerbs. Facades follow the base of walls and are interrupted at doorways.
Zero / absent Z cannot constrain elevation and must not hide valid XY.
Each .npz contains EPSG:2154 XYZ coords[offsets[i]:offsets[i+1]] for one
continuous line. ids[i] identifies the source feature (possibly multipart).
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, '.geo/lib')
import numpy as np


SOURCE = 'https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-'
CACHE = Path('.geo')
PAGE = 20000
# Bounds of lyon_sources.bounds transformed to Lambert-93, with > 70 m
# extra on each side so the outermost streets have both verges.
BOX = (836560, 6511350, 849980, 6525240)
WFS = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?service=WFS'
       '&version=2.0.0&request=GetFeature&typeNames=metropole-de-lyon:pub_pcrs.{layer}'
       '&outputFormat=application/json&srsName=EPSG:2154&bbox='
       + ','.join(map(str, BOX)) + ',EPSG:2154&propertyName=geom&sortBy=gid'
       + f'&count={PAGE}&startIndex=')


def read_page(start, args, prefix, url):
    path = CACHE / f'{prefix}-page-{start}.json'
    fresh = args.refresh or not path.exists()
    if not fresh:
        raw = path.read_bytes()
    elif args.offline:
        raise FileNotFoundError(path)
    else:
        raw = subprocess.check_output(['curl', '-fsS', '--compressed', '--retry', '2',
                                       '--max-time', '120', url + str(start)])
    data = json.loads(raw)
    total = int(data['numberMatched'])
    if (total <= start or data['numberReturned'] != min(PAGE, total-start)
            or len(data['features']) != data['numberReturned']
            or not data['crs']['properties']['name'].endswith('EPSG::2154')):
        raise ValueError(f'Incomplete page or wrong CRS at {start}')
    if fresh:
        tmp = path.with_suffix('.tmp')
        tmp.write_bytes(raw)
        tmp.replace(path)
    return data, hashlib.sha256(raw).hexdigest()


def pack_page(features, layer, last):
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
        if geom['type'] == 'MultiLineString':
            lines = geom['coordinates']
        elif geom['type'] == 'LineString':
            lines = [geom['coordinates']]
        else:
            raise ValueError(f'Unexpected PCRS geometry at {gid}')
        if not lines:
            raise ValueError(f'Empty PCRS geometry at {gid}')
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
    parser.add_argument('--facades', action='store_true', help='cache pcrs-facades.npz instead of pcrs.npz')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--refresh', action='store_true', help='replace cached WFS pages')
    mode.add_argument('--offline', action='store_true', help='require all pages on disk')
    args = parser.parse_args()
    prefix = 'pcrs-facades' if args.facades else 'pcrs'
    layer = 'facadepcrs' if args.facades else 'limitevoiriepcrs'
    url = WFS.format(layer=layer)
    source = SOURCE + ('facade' if args.facades else 'limite-de-voirie')
    CACHE.mkdir(exist_ok=True)
    blocks, lengths, ids, pages = [], [], [], []
    start, total, last = 0, None, -1
    while total is None or start < total:
        data, digest = read_page(start, args, prefix, url)
        if total is None:
            total = int(data['numberMatched'])
        if total != int(data['numberMatched']):
            raise ValueError('PCRS changed during paging. Retry with --refresh.')
        xyz, sizes, keys = pack_page(data['features'], layer, last)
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
    tmp = CACHE / f'{prefix}.tmp.npz'
    np.savez(tmp, coords=coords, offsets=offsets, ids=np.asarray(ids, dtype='<i8'))
    tmp.replace(CACHE / f'{prefix}.npz')
    report = dict(source=source, producer='Métropole de Lyon', licence='Licence Ouverte 2.0',
                  url=url, bbox=BOX, crs='EPSG:2154', stats=stats, pages=pages)
    (CACHE / f'{prefix}-report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(stats)


if __name__ == '__main__':
    main()
