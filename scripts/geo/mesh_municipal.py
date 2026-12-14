"""Photograph municipal expansion geometry from already cached Lyon 2023 leaves.

Never contacts a service. Read municipal/metadata.pkl and municipal/frames
from the game export. Additional records live in municipal/mesh and
municipal/depth. They use the precise newly exported frame, not the legacy
rounded survey. An unchanged frame is not duplicated.

  python -B scripts/geo/mesh_municipal.py --plan
  python -B scripts/geo/mesh_municipal.py --tiles 10987 10988
  python -B scripts/geo/mesh_municipal.py
  python -B scripts/geo/mesh_municipal.py --verify

Each run adds only previously absent records. Regenerate in a fresh cache
if the source game geometry or slot order changes.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import pickle
import time

from mesh_tiles import CACHE, WORK, MeshCity
from mesh_rectify import encode_observation, rectify
from facade_images import SCALE, read_png, write_cache
from facade_frames import FRAMES
import cv2
import numpy as np


MUNICIPAL = WORK.parent / 'municipal'


def changed(tile, original_count, prior):
    """Match the model/footprint conventions in facade_survey.py exactly."""
    for model in tile['models']:
        if model['id'] < original_count:
            continue
        for slot, row in enumerate(model['walls']):
            dx,dz,p,l,r,base,top,signed,covered,street = row
            width = r-l
            if covered < .38*width*(top-base):
                continue
            origin = l*dx-p*dz, l*dz+p*dx
            yield ('models',model['id'],slot), (origin, (dx,dz), width, base, top, 1 if signed>0 else -1, .9)
    old = {item['key']: item for item in prior.get('footprints', [])}
    counts = Counter(item['key'] for item in tile['footprints'])
    for item in tile['footprints']:
        if counts[item['key']] != 1:
            continue  # no unambiguous (group,key,slot) at a shared first corner
        base,top = item['base'],item['eave']
        previous = old.get(item['key'])
        if previous and (previous['base'],previous['eave']) == (base,top):
            if [r[:5] for r in previous['walls']] == [r[:5] for r in item['walls']]:
                continue
        areas = defaultdict(float)
        for ring,x,z,u,v,_ in item['walls']:
            areas[ring] += x*v-u*z
        for slot, (ring,x,z,u,v,_) in enumerate(item['walls']):
            width = math.hypot(u-x,v-z)
            if width <= 0:
                continue
            direction = ((u-x)/width,(v-z)/width)
            facing = (-1 if areas[ring]>0 else 1)*(1 if ring==0 else -1)
            yield ('footprints',item['key'],slot), ((x,z), direction, width, base, top, facing, 2.5)


class Coverage:
    """Conservative city grid to avoid opening every frame against every leaf."""
    def __init__(self, city):
        self.grid = set()
        # Read names only, without decoding JPEGs or touching unobserved areas.
        for path in CACHE.glob('Tile-*/tileset.json'):
            names = {p.name for p in path.parent.glob('*.b3dm')}
            if not names:
                continue
            for key, (x,z,r,b,_,_) in city.sector(path.relative_to(CACHE).as_posix()):
                if key.rsplit('/',1)[1] not in names:
                    continue
                for i in range(math.floor((x-6)/20),math.floor((r+6)/20)+1):
                    for j in range(math.floor((z-6)/20),math.floor((b+6)/20)+1):
                        self.grid.add((i,j))

    def intersects(self, wall):
        (x,z),(dx,dz),width,*_ = wall
        n = math.ceil(width/6)
        for k in range(n):
            dist = (k+.5)*width/n
            if (math.floor((x+dx*dist)/20), math.floor((z+dz*dist)/20)) in self.grid:
                return True
        return False


def observations(city, coverage, root, path, original_count, plan, verify, stats):
    tile = json.loads(path.read_bytes())
    original = FRAMES / path.name
    prior = json.loads(original.read_bytes()) if original.exists() else {}
    name = path.with_suffix('.pkl').name
    wall_path = root / 'mesh' / name
    depth_path = root / 'depth' / name
    views = pickle.loads(wall_path.read_bytes()) if wall_path.exists() else {}
    depths = pickle.loads(depth_path.read_bytes()) if depth_path.exists() else {}
    if not views.keys() <= depths.keys():
        raise ValueError(f'Missing existing municipal depth for {name}')
    if verify:
        new = dict(changed(tile, original_count, prior))
        if views.keys() != depths.keys() or not views.keys() <= new.keys():
            raise ValueError(f'Stale municipal wall keys for {name}')
        for key, entry in views.items():
            w = new[key]
            expected = (round((w[4]-w[3])*SCALE), round(w[2]*SCALE))
            image, mask = read_png(entry)
            mm = cv2.imdecode(np.frombuffer(depths[key],np.uint8),cv2.IMREAD_UNCHANGED)
            if (mask.shape != expected or mm is None or mm.dtype != np.uint16 or
                not np.array_equal(mask>0,mm>0) or np.any(image[mask==0]) or not entry[1]):
                raise ValueError(f'Bad municipal observation {name} {key}')
            coverage_ratio = cv2.countNonZero(mask)/mask.size
            if coverage_ratio < .30:
                raise ValueError(f'Poor municipal coverage {name} {key}')
            stats['verified'] += 1
            stats[key[0]] += 1
            stats['visible55'] += coverage_ratio >= .55
            stats['bytes'] += len(entry[0]) + len(depths[key])
        return
    queue = []
    for key, wall in changed(tile, original_count, prior):
        stats['new_slots'] += 1
        if key in views:
            stats['existing'] += 1
            continue
        width,height = wall[2],wall[4]-wall[3]
        if width < 2.8 or height < 3 or width*height > 30000:
            continue
        stats['eligible'] += 1
        if not coverage.intersects(wall):
            continue
        stats['candidates'] += 1
        queue.append((key,wall))
    if plan:
        return
    before = len(views)
    queue.sort(key=lambda item: tuple(math.floor(t/30) for t in item[1][0]))
    for key,wall in queue:
        try:
            image,mask,used,depth = rectify(city,*wall,scale=SCALE,with_depth=True,
                partials=True,include_complete=True,min_fraction=.30)
        except FileNotFoundError:
            continue
        fraction = cv2.countNonZero(mask)/mask.size
        if fraction < .30:
            continue
        views[key],depths[key] = encode_observation(image,mask,used,depth)
        stats['saved'] += 1
        stats['visible55'] += fraction >= .55
        stats[key[0]] += 1
        stats['bytes'] += len(views[key][0]) + len(depths[key])
    if len(views)>before:
        # facade_compile reads colour first. Publish depth first so that
        # both old and newly visible keys always have a valid depth image.
        write_cache(depth_path, depths)
        write_cache(wall_path, views)
        stats['written_tiles'] += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles',type=int,nargs='+')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--plan',action='store_true')
    modes.add_argument('--verify',action='store_true')
    parser.add_argument('--root',type=Path,default=MUNICIPAL)
    args = parser.parse_args()
    base = args.root
    meta = pickle.loads((base/'metadata.pkl').read_bytes())
    paths = sorted((base/'frames').glob('*.json'),key=lambda p:int(p.stem))
    if args.tiles:
        paths = [p for p in paths if int(p.stem) in args.tiles]
    if args.verify:
        names = {path.stem for path in (base/'mesh').glob('*.pkl')}
        if not names or names != {path.stem for path in (base/'depth').glob('*.pkl')}:
            raise ValueError('Missing municipal image or depth files')
        paths = [p for p in paths if p.stem in names]
        if not args.tiles and len(paths)!=len(names):
            raise ValueError('Missing municipal frame files')
    if not paths:
        raise FileNotFoundError('Export municipal wall frames before projection')
    cv2.setNumThreads(1)
    if not args.plan and not args.verify:
        for folder in ('mesh','depth'):
            (base/folder).mkdir(exist_ok=True,parents=True)
    stats = Counter()
    start = time.monotonic()
    city = None if args.verify else MeshCity(fetch=False)
    coverage = None if args.verify else Coverage(city)
    for i,path in enumerate(paths,1):
        first = meta.get(int(path.stem),(math.inf,))[0]
        observations(city,coverage,base,path,first,args.plan,args.verify,stats)
        if i%50 == 0 or i == len(paths):
            print(f'{i}/{len(paths)} tiles, {time.monotonic()-start:.1f} s',dict(stats),flush=True)


if __name__ == '__main__':
    main()
