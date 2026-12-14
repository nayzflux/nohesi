"""Rebuild the Lyon roof observations without network or photographs in the game.

1. Prepare the local ortho.py and lyon_survey.py caches, then roof-lidar.py.
2. Run python -B scripts/roof-survey.py. --ready surveys the subset of tiles
   whose 25 cm LiDAR grids are already prepared. --redo refreshes the cache.
3. Run python -B scripts/roof-wings.py to resolve complex stepped covers.
4. After volumes.py, run python -B scripts/roof-multi.py for measured panels.
5. After exporting municipal.js run python -B scripts/roof-survey.py --municipal.
   When only the municipal export changes, repeat just steps 5 and 6.
6. Run python -B scripts/roof-pack.py after the full city pass.

Inputs: Grand Lyon CityGML 2018, orthophotography and LiDAR 2023
(Métropole de Lyon / CRAIG, Licence Ouverte 2.0), OSM footprints.
"""
import argparse
from collections import Counter
import gzip
from pathlib import Path
import pickle
import time

from roof_source import Patch, WORK, block, cv, footprint_key, np, source
from roof_geometry import fit, fitted_height, orientation, plan
from roof_analysis import features, swatches
import roof_municipal

OUT = WORK / 'blocks'


def signature(xyz, indices):
    # Do not silently apply per-triangle records to a different mesh.
    h = 2166136261
    for data in (xyz, indices):
        for value in data:
            h = ((h ^ (value & 65535)) * 16777619) & 0xffffffff
    return h


def model(xyz, index):
    points = np.asarray(xyz).reshape(-1, 3) / 10
    indices = np.asarray(index).reshape(-1, 3)
    patch = Patch(points[:, [0, 2]], .25)
    if patch.w * patch.h > 2_500_000:
        return
    result = plan(patch, points, indices)
    if result is None:
        return
    planes, surface, groups, faces, ridges = result
    laser = patch.get(True)
    image = patch.finer().get()
    common, colours = swatches(image, groups, planes, (laser,surface))
    if common is None:
        return
    details = features(patch, image, planes, groups, surface, laser, faces, colours)
    # Reuse the building tone on tiny slivers but keep the orientation of
    # their laid courses. Skip plates completely hidden by other roof pans.
    visible = np.bincount(faces.ravel(), minlength=len(indices)+1)
    spans = []
    for i, (angle, slope, members) in enumerate(planes[1:], 1):
        use = [t for t in members if visible[t+1]]
        if not use:
            continue
        colour, style = colours.get(i, common)
        if i not in colours and not (style & 3) and slope > .15:
            style = style | 3
        spans.append((colour, style, angle, round(slope * 64), use))
    return (signature(xyz, index), common, spans, ridges, details)


def footprint(contours):
    rings = [np.asarray(c).reshape(-1, 2)/10 for c in contours]
    patch = Patch(rings[0], .25)
    if patch.w * patch.h > 2_500_000 or min(patch.w, patch.h) < 10:
        return
    mask = patch.region(rings)
    if np.count_nonzero(mask) < 110:
        return
    inner = cv.erode(mask, np.ones((5, 5), 'B'))
    laser = patch.get(True)
    angle = orientation(rings[0])
    form = fit(patch, rings, laser, inner, angle)
    slope = form[1] * 2 / (min(patch.shape) * patch.step) if form else 0
    planes = [None, (angle, slope, [])]
    groups = (mask > 0).astype('i')
    # For roofs with no supported 3D silhouette only the tone is needed.
    image = patch.finer().get() if form else patch.get()
    common, colours = swatches(image, groups, planes)
    if common is None:
        return
    details = []
    if form and form[3] < .28 and len(colours) and groups.sum() >= 400:
        y, x = np.nonzero(mask)
        xyz = np.column_stack([x, y]) * patch.step + patch.start
        surface = np.zeros(patch.shape, 'f')
        surface[y, x] = fitted_height(xyz, rings, angle, form)
        details = features(patch, image, planes, groups, surface, laser, groups, colours)
    return common, angle, form, details


def survey_models(meshes, start=0):
    city = {}
    for i, (bridge, xyz, indices) in enumerate(meshes,start):
        if bridge:
            continue
        record = model(xyz, indices)
        if record:
            city[i] = record
    return city


def scan(key, meshes, tiles, city=None):
    shells = {}
    if city is None:
        city = survey_models(block(meshes, key))
    occupied = set()
    for height, style, pitched, rings, landmark, *extra in block(tiles, key)[3]:
        if landmark:
            continue
        handle = footprint_key(rings)
        if handle in occupied:
            # An ambiguous exterior must fall back to the original silhouette.
            shells.pop(handle, None)
            continue
        occupied.add(handle)
        record = footprint(rings)
        if record:
            shells[handle] = record
    return city, shells


def distance(key):
    col = round(key/1000)
    row = key-col*1000
    return (col+.5)**2 + (row+.5)**2, key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    wait = parser.add_mutually_exclusive_group()
    wait.add_argument('--ready', action='store_true')
    wait.add_argument('--watch', type=int, default=0,
                      help='Wait up to this many minutes for remaining roof-lidar.py jobs')
    refresh = parser.add_mutually_exclusive_group()
    refresh.add_argument('--redo', action='store_true')
    refresh.add_argument('--rescan-footprints', action='store_true',
                         help='Reuse the CityGML portion when only changing the OSM fit')
    parser.add_argument('--municipal', action='store_true',
                        help='Survey the appended meshes only, in their own cache')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--tiles', type=int, nargs='+')
    parser.add_argument('--part', help='Independent range, e.g. 1/2')
    args = parser.parse_args()
    if args.municipal and args.rescan_footprints:
        parser.error('Municipal meshes have no OSM survey to refresh')
    tiles, meshes = source('tiles'), source('models')
    municipal = source('municipal') if args.municipal else None
    keys = sorted(args.tiles or (municipal if args.municipal else tiles), key=distance)[:args.limit]
    if args.part:
        first, total = map(int, args.part.split('/'))
        if not (1 <= first <= total):
            parser.error('Invalid part')
        keys = keys[first-1::total]
    directory = roof_municipal.OUT if args.municipal else OUT
    directory.mkdir(exist_ok=True, parents=True)
    start = time.monotonic()
    stats = Counter()
    remaining = set(keys)
    waiting = {}
    def available():
        while remaining:
            for key in keys:
                if key not in remaining or key in waiting and not waiting[key].exists():
                    continue
                yield key
            if not args.watch or time.monotonic() - start > args.watch * 60:
                break
            if remaining:
                time.sleep(20)
    for key in available():
        target = directory / f'{key}.pkl.gz'
        city = None
        if args.municipal:
            ext = roof_municipal.extension(key,municipal,tiles,meshes)
            if not ext.meshes or not args.redo and roof_municipal.cached(target,ext) is not None:
                stats['reused' if ext.meshes else 'removals only'] += 1
                remaining.remove(key)
                continue
        elif target.exists() and not args.redo:
            if args.rescan_footprints:
                city = pickle.loads(gzip.decompress(target.read_bytes()))[0]
            else:
                stats['reused'] += 1
                remaining.remove(key)
                continue
        try:
            if args.municipal:
                city, shells = survey_models(ext.meshes,ext.start), {}
                stats['input meshes'] += len(ext.meshes)
                payload = ext.stamp, city
            else:
                city, shells = payload = scan(key, meshes, tiles, city)
        except FileNotFoundError as e:
            if not (args.ready or args.watch) or 'roof-lidar.py' not in str(e):
                raise
            waiting[key] = Path(e.filename)
            continue
        tmp = target.with_suffix('.partial')
        tmp.write_bytes(gzip.compress(pickle.dumps(payload, protocol=5), compresslevel=2))
        tmp.replace(target)
        remaining.remove(key)
        stats.update(tiles=1, models=len(city), footprints=len(shells),
                     detail=sum(len(m[-1]) for m in [*city.values(), *shells.values()]))
        if stats['tiles'] % 60 == 0:
            print(len(keys)-len(remaining), '/', len(keys), stats, round(time.monotonic()-start, 1), 's', flush=True)
    stats['pending'] = len(remaining)
    print(stats, round(time.monotonic() - start, 1), 's', flush=True)


if __name__ == '__main__':
    main()
