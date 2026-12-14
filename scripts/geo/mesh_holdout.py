"""Verify the offline partial-visibility rule against complete 2023 observations.

Run python -B scripts/geo/mesh_holdout.py --tiles 0 -1 -1000 --count 30.
Each trial hides one whole source leaf in memory. All source files, images
and cached depth maps remain untouched.
"""
import argparse
from collections import Counter
import pickle
from mesh_tiles import CACHE, WORK, MeshCity
from mesh_rectify import rectify
from facade_images import SCALE, walls
import cv2
import numpy as np


class Withheld:
    def __init__(self, path, leaf):
        self.path = path
        self.leaf = leaf

    def __truediv__(self, name):
        if name == self.leaf:
            return self
        return self.path / name

    def is_file(self):
        return False


def measure(city, tile, limit):
    observations = pickle.loads((CACHE / 'walls' / f'{tile}.pkl').read_bytes())
    survey = pickle.loads((WORK / 'survey' / f'{tile}.pkl').read_bytes())
    stats = Counter()
    for key, _, wall in walls(survey):
        view = observations.get(key)
        if not view or len(view[1]) < 2:
            continue
        args = (city, wall['origin'], wall['direction'], wall['width'], wall['base'],
                wall['top'], wall['facing'], wall['reach'], SCALE)
        try:
            photo, mask, used, depth = rectify(*args, with_depth=True)
        except FileNotFoundError:
            continue
        if len(used) < 2 or cv2.countNonZero(mask) < .55*mask.size:
            continue
        root = city.store.path
        for leaf in used:
            try:
                city.store.path = Withheld(root, leaf)
                image, partial, remaining, mm = rectify(*args, with_depth=True, partials=True,
                                                         min_fraction=.30)
            except FileNotFoundError:
                continue
            finally:
                city.store.path = root
            visible = partial > 0
            if visible.mean() < .30:
                continue
            if leaf in remaining:
                raise ValueError('Withheld leaf influenced the partial render')
            stats['walls'] += 1
            stats['visible_partial'] += int(visible.sum())
            stats['visible_full'] += cv2.countNonZero(mask)
            stats['new_accepts'] += int(np.sum(visible & (mask == 0)))
            both = visible & (mask != 0)
            stats['different_depth'] += int(np.sum(both & (mm != depth)))
            stats['different_rgb'] += int(np.sum(both & np.any(image != photo, axis=2)))
            break
        if stats['walls'] >= limit:
            break
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles', type=int, nargs='+', required=True)
    parser.add_argument('--count', type=int, default=30, help='Maximum trials per tile')
    args = parser.parse_args()
    cv2.setNumThreads(1)
    city = MeshCity(fetch=False)
    totals = Counter()
    for tile in args.tiles:
        stats = measure(city, tile, args.count)
        print(tile, dict(stats), flush=True)
        totals.update(stats)
    print('All', dict(totals))
    if not totals['walls'] or totals['different_depth'] or totals['different_rgb']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
