"""Rasterise the local 2023 Grand Lyon / CRAIG LAZ survey, 25 cm samples.

Run python -B scripts/roof-lidar.py after scripts/lyon_survey.py. Raw imagery
and elevation grids remain on the working drive. Licence Ouverte 2.0.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, '.geo/lib')
import laspy
import numpy as np

RAW = Path(os.environ.get('LYON_LIDAR', 'F:/lyon-lidar')) / 'global_2023'
OUT = Path(os.environ.get('LYON_ROOF', 'F:/lyon-work/roof')) / 'heights'


def build(path):
    dest = OUT / (path.stem + '.npy')
    if dest.exists():
        return False
    west, north = (int(value) * 100 for value in path.stem.split('-'))
    h = np.zeros(2000 * 2000, '<u2')
    # One single-threaded LAS reader per worker, with bounded memory. The
    # Rhône survey includes building returns in *unclassified* as well as
    # building class. Omit ground, vegetation, water and flagged noise.
    with laspy.open(path, laz_backend=laspy.LazBackend.Lazrs) as cloud:
        header = cloud.header
        if not (np.allclose(header.scales, .01) and np.allclose(header.offsets, 0)
                and west - 1 <= header.mins[0] <= header.maxs[0] <= west + 501
                and north - 501 <= header.mins[1] <= header.maxs[1] <= north + 1):
            raise ValueError(f'Unsupported units or tile bounds {path}')
        for points in cloud.chunk_iterator(1_000_000):
            cls = np.asarray(points.classification)
            valid = ((cls == 1) | (cls == 6)) & (points.Z > 14000) & (points.Z < 55000)
            col = (points.X[valid] - west * 100) // 25
            row = (north * 100 - 1 - points.Y[valid]) // 25
            inside = (col >= 0) & (col < 2000) & (row >= 0) & (row < 2000)
            np.maximum.at(h, (row * 2000 + col)[inside], points.Z[valid][inside].astype('<u2'))
    tmp = dest.with_suffix('.partial.npy')
    np.save(tmp, h.reshape(2000, 2000))
    tmp.replace(dest)
    return True


def distance(path):
    x, y = map(int, path.stem.split('-'))
    return (x - 8423) ** 2 + (y - 65195) ** 2, path.name


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    files = sorted(RAW.glob('*.laz'), key=distance)[:args.limit]
    if not files:
        raise FileNotFoundError(RAW)
    OUT.mkdir(exist_ok=True, parents=True)
    start = time.monotonic()
    count = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for i, built in enumerate(pool.map(build, files), 1):
            count += built
            if i % 20 == 0 or i in (1, len(files)):
                print(f'{i}/{len(files)}, {count} new grids, {time.monotonic() - start:.1f} s', flush=True)
