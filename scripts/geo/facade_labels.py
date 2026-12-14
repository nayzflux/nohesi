"""Training labels for the offline Lyon aperture detector.

Use only repeatable, well-exposed bands to bootstrap window examples.
A clipped or occluded part of a building is not a negative annotation.
The hand-labelled set also covers entrances, storefronts and blind walls.
Nothing in this module is used for rendering or to patch specific streets.
"""
import json
from pathlib import Path
import pickle
import os

from facade_images import CACHE, WORK, SCALE, ROOT, walls, read_png, write_cache
import cv2
import numpy as np

VISION = Path(os.environ.get('LYON_VISION', str(WORK.parent / 'vision')))
# Isolate experiments from the last successful city compilation.
OUTPUT = Path(os.environ.get('LYON_OBSERVATIONS', str(VISION)))
LABELS = ROOT/'scripts/geo/labels'
EXCLUDED_2018 = frozenset([-1002,0,1000,2000,-2000,-3002,3999,5998,7998,-4991,
                      -3994,6999,-5001,3002,-1006,1007,5004])
# Reserved before inspecting photos. Keep even tiles whose texture coverage
# is insufficient for annotation out of both training sources.
EXCLUDED_MESH = frozenset([-1002,-1006,-2000,0,998,996,6999,-3002,7998,-4992,-5990,
                           -1996,-2989,-5993,-2990,-3989,-6989,3002,2000,3999,5003,6998,4996])
HOLDOUT = {year: ROOT/f'test/fixtures/facade-holdout-{year}.json' for year in (2018,2023)}
RESERVED = frozenset(row['tile'] for p in HOLDOUT.values() for row in json.loads(p.read_bytes()))
EXCLUDED = EXCLUDED_2018 | EXCLUDED_MESH | RESERVED
CLASSES = ('window', 'door', 'shop')


def proposals(image, valid, wall, r):
    # Only existing records whose horizontal and vertical occupancy profiles
    # both agree with the photograph qualify. Refit each box to its own edges.
    h, w = valid.shape
    light = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    pitch = r['pitch']*SCALE
    step = r['storey']*SCALE
    width, height = r['ww']*SCALE, r['wh']*SCALE
    if width > pitch*.79 or height > step*.85 or r['n'] < 2:
        return
    close = cv2.morphologyEx(light, cv2.MORPH_CLOSE,
                              cv2.getStructuringElement(cv2.MORPH_RECT, (int(width*1.65), 5)))
    dark = cv2.subtract(close, light)
    scale = np.percentile(dark[valid>0], 91)
    if scale < 18:
        return
    solid = cv2.morphologyEx((dark >= max(10, .41*scale)).astype(np.uint8),
                             cv2.MORPH_CLOSE, np.ones((3,4), np.uint8))
    _, _, stats, centres = cv2.connectedComponentsWithStats(solid, 8)
    boxes = []
    observed = 0
    lo, hi = h, 0
    for j in range(r['m']):
        mid = h - SCALE*(r['sill'] + j*r['storey'] + .5*r['wh'])
        y0, y1 = max(0, round(mid-.49*step)), min(h, round(mid+.49*step))
        if mid-height*.37 < 0 or mid+height*.37 >= h:
            continue
        band = []
        visible = 0
        for i in range(r['n']):
            cx = SCALE*r['first'] + pitch*i
            x0,x1 = max(0,round(cx-.45*pitch)),min(w,round(cx+.45*pitch))
            part = valid[y0:y1,x0:x1]
            if not part.size or cv2.mean(part)[0] < 205:
                continue
            visible += 1
            near = np.flatnonzero((np.abs(centres[:,0]-cx) < min(6,.23*pitch)) &
                                  (np.abs(centres[:,1]-mid) < min(7,.22*step)))
            for slot in near:
                a,b,c,d,area = map(int,stats[slot])
                if .58*width < c < 1.53*width and .65*height < d < 1.46*height and area > .68*c*d:
                    band.append((a,b,a+c,b+d,0))
                    break
        if visible >= 2 and len(band) >= .78*visible:
            boxes.extend(band)
            lo,hi = min(lo,y0),max(hi,y1)
            observed += visible
        elif hi:
            break
    if len(boxes)<5 or len(boxes)<.87*observed:
        return
    l = max(0,int(SCALE*r['first'] - pitch*.5))
    u = min(w,int(SCALE*r['first'] + pitch*(r['n']-.5)))
    return (l,lo,u,hi), boxes


def hand(paths, cache=CACHE):
    by_tile = {}
    for path in paths:
        for record in json.loads(path.read_text(encoding='utf-8-sig')):
            by_tile.setdefault(int(record['tile']), []).append(record)
    for tile, records in sorted(by_tile.items()):
        images = pickle.loads((cache/f'{tile}.pkl').read_bytes())
        for rec in records:
            key = rec['group'],rec['id'],rec['slot']
            pic, mask = read_png(images[key])
            pic[mask<128] = 125
            boxes = [(*box[:4],CLASSES.index(box[4])) for box in rec['boxes']]
            yield tile, key, pic, tuple(rec['roi']), boxes


def bootstrap():
    cv2.setNumThreads(1)
    # A geographically spread sample, deterministic regardless of file order.
    paths = sorted((WORK/'survey').glob('*.pkl'),key=lambda f:abs(int(f.stem)))
    samples, count = [], 0
    for path in paths:
        if int(path.stem) in EXCLUDED or not (CACHE/path.name).exists():
            continue
        tile = pickle.loads(path.read_bytes())
        data = None
        for key, _, wall in walls(tile):
            r = wall.get('record')
            if not r or r['state']!='seen' or not r.get('fit') or min(r['fit'])<.645 or r['q']<.64:
                continue
            if data is None:
                data = pickle.loads((CACHE/path.name).read_bytes())
            if key not in data:
                continue
            pic, mask = read_png(data[key])
            if not cv2.countNonZero(mask):
                continue
            sample = proposals(pic, mask, wall, r)
            if sample:
                roi, boxes = sample
                pic[mask<128] = 125
                samples.append((int(path.stem),key,cv2.imencode('.png',pic,[16,1])[1].tobytes(),roi,boxes))
                count += len(boxes)
                if len(samples)%250==0:
                    print(len(samples),count,flush=True)
    print(f'{len(samples)} rectified walls, {count} positive windows', flush=True)
    VISION.mkdir(exist_ok=True, parents=True)
    write_cache(VISION/'bootstrap.pkl', samples)


if __name__ == '__main__':
    bootstrap()
