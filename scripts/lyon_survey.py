"""Sample the shared CRAIG LAZ archive, one 500 m cell at a time.

Run from the repo root. Keep the point clouds on LYON_LIDAR, never in dist.
The public global_2023 files have Lambert-93 LAS headers (check every file).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import math
import os
import pickle
import re
import subprocess
import sys
import time

sys.path.insert(0, '.geo/lib')
import laspy
import numpy as np
from pyproj import Transformer

URL = 'https://drive.opendata.craig.fr/public.php/webdav/altimetrie/2023_grand_lyon/02_Semis_classe/global_2023/'
cache = Path(os.environ.get('LYON_LIDAR', 'F:/lyon-lidar'))
raw = cache / 'global_2023'
reduced = cache / 'survey-1m'
to_l93 = Transformer.from_crs(4326, 2154, always_xy=True)


def candidates(offline=False):
    index = Path('.geo/lidar-index.xml')
    if not index.exists():
        if offline:
            raise FileNotFoundError(f'Offline: missing {index}. Restore the CRAIG index or run without --offline.')
        subprocess.run(['curl', '-fsSL', '-X', 'PROPFIND', '-H', 'Depth: 1', '-u', 'opendata:',
                        URL, '-o', str(index)], check=True)
    sizes = {name: int(size) for name, size in re.findall(
        r'(\d{4}-\d{5})\.laz.*?<d:getcontentlength>(\d+)', index.read_text('utf8'))}
    if not sizes:
        raise ValueError(f'No LAZ records in {index}. Check the cached CRAIG index.')
    weights = {}
    for pts, ys, tags in pickle.loads(Path('.geo/TRONCON_DE_ROUTE.pkl').read_bytes()):
        if tags['ETAT'] != 'En service':
            continue
        for x, z in pts:
            if not (-5760 <= x < 7200 and -5760 <= z < 7680):
                continue
            e, n = to_l93.transform(4.83365 + x/77800, 45.7578 - z/111140)
            name = f'{int(e//500)*5}-{int(n//500)*5+5}'
            if name in sizes:
                priority = (int(tags['POS_SOL']) != 0) * 100000 + (tags['IMPORTANCE'] in '12') * 20000
                weights[name] = max(weights.get(name, -1e6), priority - math.hypot(x, z))
    names = sorted(weights, key=weights.get, reverse=True)
    return [(name, sizes[name]) for name in names]


def fetch(name, size, offline):
    target = raw / (name + '.laz')
    if target.exists():
        if target.stat().st_size != size:
            raise ValueError(f'Unexpected file size for shared {target}')
        return target
    if offline:
        return
    part = target.with_suffix('.laz.part')
    subprocess.run(['curl', '-fsSL', '--retry', '3', '--max-time', '180', '-u', 'opendata:',
                    URL + target.name, '-o', str(part)], check=True)
    if part.stat().st_size != size:
        raise ValueError(f'Incomplete download {part}')
    part.rename(target)
    return target


def reduce_cloud(path):
    left, top = (int(x)*100 for x in path.stem.split('-'))
    # Centimetres NGF. Zero is reserved for an empty pixel. Keep two independent
    # low returns so a deck (class 1) never replaces the bare earth (class 2).
    empty = 65535
    ground = np.full(250000, empty, 'uint16')
    deck = ground.copy()
    roof = np.zeros_like(ground)
    trees = roof.copy()
    water = roof.copy()
    points = 0
    with laspy.open(path) as las:
        header = las.header
        if not (np.allclose(header.scales, .01) and np.allclose(header.offsets, 0)
                and left-1 <= header.mins[0] <= header.maxs[0] <= left+501
                and top-501 <= header.mins[1] <= header.maxs[1] <= top+1):
            raise ValueError(f'Unsupported units or tile bounds {path}')
        for p in las.chunk_iterator(1000000):
            points += len(p)
            col = np.clip(p.X // 100 - left, 0, 499)
            row = np.clip(top - 1 - p.Y // 100, 0, 499)
            pixel = row*500 + col
            cls = np.asarray(p.classification)
            h = p.Z.astype('uint16')
            valid = (p.Z > 14000) & (p.Z < 55000)
            for code, arr, op in [(1, deck, np.minimum), (2, ground, np.minimum),
                                  (6, roof, np.maximum), (9, water, np.maximum)]:
                mask = valid & (cls == code)
                op.at(arr, pixel[mask], h[mask])
            mask = valid & ((cls == 4) | (cls == 5) | (cls == 8))
            np.maximum.at(trees, pixel[mask], h[mask])
    ground[ground == empty] = 0
    deck[deck == empty] = 0
    part = reduced / (path.stem + '.part.npz')
    np.savez_compressed(part, counts=points, layers=np.stack([ground, deck, roof, trees, water]).reshape(5,500,500))
    part.rename(reduced / (path.stem + '.npz'))
    return points


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    files = candidates(args.offline)[:args.limit]
    raw.mkdir(exist_ok=True, parents=True)
    reduced.mkdir(exist_ok=True, parents=True)
    print('Road tiles', len(files), 'GB', round(sum(w for k,w in files)/1e9, 2), flush=True)
    started = time.monotonic()
    errors = []
    missing = []
    # Read a single public HTTP stream at a time. Reduce the previous tile in parallel.
    with ThreadPoolExecutor(max_workers=1) as pool:
        prev = None
        for i, (name, size) in enumerate(files):
            if (reduced / (name + '.npz')).exists():
                continue
            try:
                path = fetch(name, size, args.offline)
                if not path:
                    missing.append(name)
                    continue
                if prev:
                    try:
                        prev.result()
                    except Exception as error:
                        errors.append(str(error))
                        print(error, flush=True)
                prev = pool.submit(reduce_cloud, path)
                print(i+1, name, round(time.monotonic()-started), 's', flush=True)
            except Exception as error:
                print(name, error, flush=True)
                errors.append(name)
        if prev:
            prev.result()
    if missing:
        print(f'Offline: missing {len(missing)}/{len(files)} road tiles (neither LAZ nor reduced NPZ): '
              + ', '.join(missing), file=sys.stderr, flush=True)
        if len(missing) == len(files):
            raise FileNotFoundError(f'No selected tiles in {raw} or {reduced}')
    if errors:
        raise RuntimeError(errors)


if __name__ == '__main__':
    main()
