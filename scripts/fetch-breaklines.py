"""Cache Métropole de Lyon 3D terrain breaklines, in Lambert-93 with NGF heights.

No network calls from the game. Keep source IDs and survey categories separate
from the game mesh, so an imported edge can be traced back to the original.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, '.geo/lib')
import numpy as np


SOURCE = 'https://data.grandlyon.com/portail/fr/jeux-de-donnees/lignes-rupture-pente-3d-metropole-lyon/info'
LAYER = 'fpc_fond_plan_communaut.fpclignerupture'
PAGE = 10000
CACHE = Path('.geo')
URL = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?service=WFS&version=2.0.0'
       f'&request=GetFeature&typeNames=metropole-de-lyon:{LAYER}&outputFormat=application/json'
       '&srsName=EPSG:2154&bbox=836560,6511350,849980,6525240,EPSG:2154'
       f'&sortBy=gid&count={PAGE}&startIndex=')


def fetch(start, flags):
    pages = Path(os.environ.get('LYON_WFS', CACHE/'wfs'))
    path = pages / f'breaks-{start}.json.gz'
    if not path.exists() and not flags.refresh and (CACHE/path.name).exists():
        path = CACHE/path.name  # unmodified legacy page cache
    fresh = flags.refresh or not path.exists()
    if not fresh:
        raw = gzip.decompress(path.read_bytes())
    elif flags.offline:
        raise FileNotFoundError(path)
    else:
        raw = subprocess.check_output(['curl','-fsS','--compressed','--retry','3','--max-time','120',URL+str(start)])
    page = json.loads(raw)
    total = int(page['numberMatched'])
    if (total <= start or len(page['features']) != min(PAGE, total-start)
            or not page['crs']['properties']['name'].endswith('EPSG::2154')):
        raise ValueError(f'Incomplete data or wrong projection at {start}')
    if fresh:
        path.parent.mkdir(exist_ok=True,parents=True)
        tmp = path.with_suffix('.tmp')
        tmp.write_bytes(gzip.compress(raw, 4))
        tmp.replace(path)
    return page, hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--offline', action='store_true')
    mode.add_argument('--refresh', action='store_true')
    flags = parser.parse_args()
    CACHE.mkdir(exist_ok=True)
    total, start, last = None, 0, -1
    pages, blocks, lengths, ids, types, genres = [], [], [], [], [], []
    while total is None or start < total:
        page, digest = fetch(start, flags)
        if total is None:
            total = int(page['numberMatched'])
        if total != int(page['numberMatched']):
            raise ValueError('Changed survey, retry with --refresh')
        coords = []
        for feature in page['features']:
            attrs = feature['properties']
            gid = int(attrs['gid'])
            if gid <= last or feature['id'] != f'{LAYER}.{gid}':
                raise ValueError('Non-monotonic IDs or wrong WFS layer')
            last = gid
            geometry = feature['geometry']
            if geometry['type'] not in ('LineString','MultiLineString'):
                raise ValueError(geometry['type'])
            parts = geometry['coordinates']
            if geometry['type'] == 'LineString':
                parts = [parts]
            for part in parts:
                if len(part)<2 or any(len(p)!=3 for p in part):
                    raise ValueError(f'Expected an XYZ line at {gid}')
                coords.extend(part)
                lengths.append(len(part))
                ids.append(gid)
                types.append(attrs['type'] or '')
                genres.append(attrs['genre'] or '')
        blocks.append(np.asarray(coords,dtype='<f8'))
        pages.append(dict(start=start, timeStamp=page['timeStamp'], sha256=digest))
        start += len(page['features'])
        print(start, '/', total, flush=True)

    coords = np.concatenate(blocks)
    if not np.isfinite(coords).all():
        raise ValueError('Non-finite terrain coordinates')
    stats = dict(features=total, lines=len(ids), vertices=len(coords), types=Counter(types),
                 genres=Counter(genres), missingZ=int((coords[:,2]<100).sum()))
    tmp = CACHE/'breaklines.tmp.npz'
    np.savez(tmp, coords=coords, offsets=np.cumsum([0,*lengths], dtype='<i8'),
             ids=np.array(ids,dtype='<i8'), types=np.array(types), genres=np.array(genres))
    tmp.replace(CACHE/'breaklines.npz')
    report = dict(source=SOURCE, producer='Métropole de Lyon', licence='Licence Ouverte 2.0',
                  crs='EPSG:2154', url=URL, stats=stats, pages=pages)
    (CACHE/'breaklines-report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(stats)


if __name__ == '__main__':
    main()
