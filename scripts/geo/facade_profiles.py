"""Read irregular window spacing from surveyed 2018 CityGML walls.

Run after facade_survey.py, then run facade_openings.py. Cache only the
1D projections of visible windows, never photographic rasters.
"""
import argparse
from multiprocessing import Pool
import pickle
import time

from facade_common import WORK, ROOT
import cv2
import numpy as np
from facade_detect import SCALE, lab, distance
from facade_rectify import City, rectify

CACHE = ROOT / '.geo' / 'facade-profiles'
city = None


def setup():
    global city
    cv2.setNumThreads(1)
    city = City()


def projections(wall):
    r = wall['record']
    image, mask, used = rectify(city, wall['origin'], wall['direction'], wall['width'],
                                wall['base'], wall['top'], wall['facing'], wall['reach'], SCALE)
    if not used:
        return None
    tone = r['colour']
    pixels = lab(cv2.GaussianBlur(image, (3, 3), 0))
    near = min(12, max(5.5, 11 * float(tone[0]) / 72))
    delta = distance(pixels, tone)
    valid = mask > 0
    # Rooftops and vegetation in the foreground aren't a blank wall.
    local = cv2.boxFilter((valid & (delta < near)).astype(np.float32), -1, (33, 35))
    cover = cv2.boxFilter(valid.astype(np.float32), -1, (33, 35))
    visible = valid & (local > .3 * np.maximum(cover, .3))
    visible = cv2.morphologyEx(visible.astype(np.uint8), cv2.MORPH_OPEN, np.ones((13, 13), np.uint8)) > 0
    dark = visible & (pixels[..., 0] < tone[0] - near * 1.15)
    dark = cv2.morphologyEx(dark.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    # Exclude retail frontage and basement from both profiles.
    stop = int(round((wall['top'] - wall['base'] - r['sill'] + .35) * SCALE))
    if stop < 6:
        return None
    dark[stop:] = False
    visible[stop:] = False
    if dark.sum() < 15:
        return None
    return tuple(np.stack([dark.sum(axis=axis), visible.sum(axis=axis)]).astype(np.uint16)
                 for axis in (0, 1))


def extract(path):
    out = {}
    tile = pickle.loads(path.read_bytes())
    for group in ('models', 'footprints'):
        for b in tile[group]:
            for i, wall in enumerate(b['walls']):
                r = wall.get('record')
                if not r or r['state'] != 'seen' or not r.get('n') or max(r['n'],r['m']) > 64:
                    continue
                profiles = projections(wall)
                if profiles is not None:
                    out[group, b.get('id', b.get('key')), i] = profiles
    (CACHE / path.name).write_bytes(pickle.dumps(out, protocol=5))
    return len(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    paths = sorted((WORK / 'survey').glob('*.pkl'), key=lambda p: int(p.stem))
    if args.resume:
        paths = [p for p in paths if not (CACHE / p.name).is_file()]
    # Start with the centre of Lyon and work outwards.
    paths.sort(key=lambda p: abs(round(int(p.stem) / 1000)))
    total, start = 0, time.time()
    with Pool(args.jobs, setup) as pool:
        for i, count in enumerate(pool.imap_unordered(extract, paths, chunksize=8), 1):
            total += count
            if i % 200 == 0 or i == len(paths):
                print(i, 'of', len(paths), 'tiles,', total, 'walls,', round(time.time()-start), 's', flush=True)
