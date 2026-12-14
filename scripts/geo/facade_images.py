"""Rectified wall observations for offline fitting and review only.

Run after facade_survey.py. The optional 2023 mesh reader uses the same
12 samples/m and clipping frame. Coordinates are always measured along
the wall in its original direction, y from the top of the visible frame.
Photographs and occlusion masks live outside the game repository.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path
import pickle
import sys
import time

from facade_common import ROOT, WORK
sys.path[:0] = [str(ROOT / '.geo/lib'), str(WORK.parent / 'ortho/lib')]
import cv2
import numpy as np
from facade_rectify import City, rectify

SCALE = 12
CACHE = WORK / 'rectified-12'
MESH = Path(os.environ.get('LYON_MESH', str(WORK.parent / 'mesh-2023'))) / 'walls'
city = None


def initialize():
    global city
    cv2.setNumThreads(1)
    city = City()


def walls(tile):
    """Stable keys, independent of the order in which the user visits tiles."""
    for group in ('models', 'footprints'):
        for building in tile[group]:
            ident = building.get('id', building.get('key'))
            for slot, wall in enumerate(building['walls']):
                yield (group, ident, slot), building, wall


def read_png(entry):
    if not entry:
        return None
    bgra = cv2.imdecode(np.frombuffer(entry[0], np.uint8), cv2.IMREAD_UNCHANGED)
    if bgra is None or bgra.ndim != 3 or bgra.shape[2] != 4:
        raise ValueError('Expected BGRA wall observation')
    return bgra[:, :, :3].copy(), bgra[:, :, 3].copy()


def write_cache(path, data):
    tmp = path.with_suffix('.partial')
    tmp.write_bytes(pickle.dumps(data, protocol=5))
    tmp.replace(path)


def extract(path):
    tile = pickle.loads(path.read_bytes())
    views, samples = {}, 0
    for key, building, wall in walls(tile):
        w, h = wall['width'], wall['top'] - wall['base']
        if w < 2 or h < 2.5 or w*h > 30000:
            continue
        if not wall.get('record') and not building['common'].get('photographed'):
            continue
        image, mask, used = rectify(city, wall['origin'], wall['direction'], w,
                                    wall['base'], wall['top'], wall['facing'], wall['reach'], SCALE)
        if not used or cv2.countNonZero(mask) < .12 * mask.size:
            continue
        # The black triangles outside the surveyed polygon are transparent,
        # not windows. Keep the polygon for measurement right up to a gable.
        ok, png = cv2.imencode('.png', np.dstack((image, mask)), [cv2.IMWRITE_PNG_COMPRESSION, 1])
        if not ok:
            raise OSError('Failed to cache facade ' + str(key))
        views[key] = png.tobytes(), used
        samples += mask.size
    target = CACHE / path.name
    write_cache(target, views)
    return len(views), samples, target.stat().st_size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', default=2, type=int)
    parser.add_argument('--resume', action='store_true', help='Only with unchanged sources')
    parser.add_argument('--tiles', type=int, nargs='*')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    paths = sorted((WORK / 'survey').glob('*.pkl'), key=lambda p: abs(int(p.stem)))
    if not paths:
        raise SystemExit('Missing CityGML wall survey')
    if args.tiles:
        paths = [p for p in paths if int(p.stem) in args.tiles]
    if args.resume:
        paths = [p for p in paths if not (CACHE / p.name).is_file()]
    started = time.monotonic()
    count = samples = size = 0
    with ProcessPoolExecutor(args.jobs, initializer=initialize) as pool:
        for i, (n, px, length) in enumerate(pool.map(extract, paths), 1):
            count += n
            samples += px
            size += length
            if i in (1, 5, 20) or i % 100 == 0 or i == len(paths):
                print(f'{i}/{len(paths)} tiles, {count} observations, {samples/1e6:.1f} MP, '
                      f'{size/1e6:.1f} MB, {time.monotonic()-started:.1f} s', flush=True)


if __name__ == '__main__':
    main()
