"""Survey the facades of every building of the game from the 2018 city model.

For each wall listed by scripts/facade-walls.mjs: rectify its photograph,
read the grid of openings and the render colour, then reconcile the walls of
a building (storey height, sill level, colours) and guess the hidden ones.

Usage: python scripts/geo/facade_survey.py            every tile, in parallel
       python scripts/geo/facade_survey.py --sheet KEY [KEY ...]   contact sheets
"""
import json
import math
import pickle
import sys
import time
from collections import Counter, defaultdict
from multiprocessing import Pool

from scipy.spatial import cKDTree

import cv2
import numpy as np

from facade_common import WORK, DISTRICTS
from facade_detect import SCALE, analyse, lab, lab_to_rgb
from facade_layout import columns, rows, ground, consolidate, foliage, GROUND
from facade_rectify import City, rectify

city = None
roofs = {}


def setup():
    global city
    cv2.setNumThreads(1)
    city = City(DISTRICTS)
    city.roofs = defaultdict(list)
    for i in np.flatnonzero(city.roof):
        city.roofs[city.owner[i]].append(i)


def photograph(origin, direction, width, base, top, facing, reach):
    image, mask, used = rectify(city, origin, direction, width, base, top, facing, reach, scale=2 * SCALE)
    size = (max(1, image.shape[1] // 2), max(1, image.shape[0] // 2))
    image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    mask = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST)
    return image, mask, used


def roof(owner):
    """Median colour of the roof of a CityGML building, and its pitched share."""
    if owner in roofs:
        return roofs[owner]
    tones, areas, pitched = [], [], 0.0
    for i in city.roofs.get(owner, []):
        ring, uv = city.rings[i], city.uv[i]
        image = city.image(city.sheet[i])
        if image is None:
            continue
        nxt = np.roll(ring, -1, axis=0)
        area = np.linalg.norm(np.cross(ring, nxt).sum(axis=0)) / 2
        h, w = image.shape[:2]
        points = np.stack([uv[:, 0] * w, (1 - uv[:, 1]) * h], axis=1)
        low = np.maximum(np.floor(points.min(axis=0)).astype(int), 0)
        high = np.minimum(np.ceil(points.max(axis=0)).astype(int) + 1, [w, h])
        if (high - low).min() < 3 or area < 1.5:
            continue
        patch = image[low[1]:high[1], low[0]:high[0]]
        cover = np.zeros(patch.shape[:2], np.uint8)
        cv2.fillPoly(cover, [np.round(points - low).astype(np.int32)], 255)
        cover = cv2.erode(cover, np.ones((5, 5), np.uint8))
        if cover.sum() < 255 * 12:
            continue
        tones.append(np.median(lab(patch)[cover > 0], axis=0))
        areas.append(area)
        pitched += area * (abs(city.normal[i, 1]) < 0.985)
    if not tones:
        roofs[owner] = None
    else:
        tones, areas = np.array(tones), np.array(areas)
        order = np.argsort(tones[:, 0])
        middle = order[np.searchsorted(np.cumsum(areas[order]), areas.sum() / 2)]
        near = np.linalg.norm(tones - tones[middle], axis=1) < 12
        colour = (tones[near] * areas[near, None]).sum(axis=0) / areas[near].sum()
        roofs[owner] = (colour, float(pitched / areas.sum()), float(areas.sum()))
    return roofs[owner]


def building(walls, keep=False):
    """walls: dicts with origin, direction, width, base, top, facing, reach, street.
    Adds to each its reading and layout; returns the shared traits."""
    owners = Counter()
    for wall in walls:
        height = wall['top'] - wall['base']
        wall['d'] = wall['columns'] = wall['rows'] = None
        if wall['width'] < 2 or height < 2.5:
            continue
        image, mask, used = photograph(wall['origin'], wall['direction'], wall['width'], wall['base'],
                                       wall['top'], wall['facing'], wall['reach'])
        for i in used:
            owners[int(city.owner[i])] += 1
        if not used:
            continue
        wall['image'], wall['mask'] = image, mask
        d = analyse(image, mask)
        if d is None:
            continue
        wall['d'] = d
        wall['columns'] = columns(d, wall['width'])
        wall['rows'] = rows(d, height, wall['street'] - wall['base'])
    common = consolidate(walls)
    if 'colour' in common:
        # A wall hidden by a roof or a tree reads the colour of what hides it.
        # Look again for the render of the rest of the building.
        for wall in walls:
            d = wall['d']
            if d is None or 'image' not in wall:
                continue
            tone = d['colour']
            foreign = tone[1] > 13 and tone[2] > 10 or tone[1] < -6 or tone[0] < 26 or d['visible'] < 0.45
            if foreign and np.linalg.norm((tone - common['colour']) * [0.5, 1, 1]) > 12:
                again = analyse(wall['image'], wall['mask'], tone=common['colour'])
                height = wall['top'] - wall['base']
                if again is not None and again['area'] >= 6:
                    wall['d'] = again
                    wall['columns'] = columns(again, wall['width'])
                    wall['rows'] = rows(again, height, wall['street'] - wall['base'])
                else:
                    wall['d'] = wall['columns'] = wall['rows'] = None
        common = consolidate(walls) | {'colour': common['colour']}
    common['photographed'] = bool(owners)
    if owners:
        # Facts of the cadastral building that supplied most of the walls.
        main = owners.most_common(1)[0][0]
        facts = city.buildings[main][1]
        common['year'] = int(facts.get('APPDATMIN') or 0) if (facts.get('APPDATMIN') or '').lstrip('-').isdigit() else 0
        common['shops'] = int(facts.get('NBCOMIN') or 0) if (facts.get('NBCOMIN') or '').lstrip('-').isdigit() else 0
        best = None
        for owner, _ in owners.most_common(3):
            found = roof(owner)
            if found and (best is None or found[2] > best[2]):
                best = found
        if best:
            common['roof'], common['pitched'] = best[0], best[1]
    return common


LAYOUT = ('pitch', 'ww', 'storey', 'wh', 'phase', 'colour')


def settle(buildings, keep=False):
    """Write the record of every wall. A photographed building none of whose
    walls could be read (hidden in a narrow street, behind trees) borrows the
    proportions of the nearest building that could."""
    donors = [b for b in buildings if all(k in b['common'] for k in LAYOUT)]
    tree = cKDTree([b['centre'] for b in donors]) if donors else None
    for b in buildings:
        common = b['common']
        missing = [k for k in LAYOUT if k not in common]
        if missing and common['photographed'] and tree is not None:
            distance, nearest = tree.query(b['centre'])
            if distance < 90:
                lent = donors[nearest]['common']
                if 'storey' in missing or 'phase' in missing:
                    # Sills only line up with a storey height from the same source.
                    missing = set(missing) | {'storey', 'phase', 'wh'}
                common = b['common'] = {**common, **{k: lent[k] for k in missing}, 'borrowed': True}
        for wall in b['walls']:
            if not keep:
                wall.pop('image', None)
                wall.pop('mask', None)
            wall['record'] = record(wall, common)
            d = wall.pop('d')
            if keep:
                wall['d'] = d


def record(wall, common):
    """Final layout of a wall in its own frame, or None (today's style)."""
    d = wall['d']
    width, height = wall['width'], wall['top'] - wall['base']
    street = wall['street'] - wall['base']
    out = {'state': None}
    if width < 2 or height < 2.5:
        return None
    if d is not None and foliage(d['colour']):
        d = None
    # A facade shows dark upright openings. A roof seen at an angle does not.
    if d is not None and (d['upright'] < 0.58 or d.get('dark', 0) < 0.5) and d.get('void', 0) >= 0.05:
        d = None
    seen = d is not None and d['quality'] >= 0.45 and d['cover'] >= 0.35 and wall['columns']
    blind = (d is not None and not seen and d['visible'] >= 0.5 and d['cover'] >= 0.5 and d['area'] >= 10
             and d.get('void', 1) < 0.05 and d['busy'] < 0.06)
    if blind and 'colour' in common and d['colour'][1] > 9 and d['colour'][2] > 9:
        # Tiles of the roof in front, unless the building itself is that colour.
        blind = np.linalg.norm((d['colour'] - common['colour']) * [0.5, 1, 1]) < 14
    own = d is not None and d['visible'] >= 0.3 and d['area'] >= 8
    if own and not seen and 'colour' in common:
        # Unverified walls keep their own tone only when it is that of the
        # building: a roof in front of a hidden wall is not its render.
        own = np.linalg.norm((d['colour'] - common['colour']) * [0.5, 1, 1]) < 12
    if own:
        out['colour'] = d['colour']
    elif 'colour' in common:
        out['colour'] = common['colour']
    else:
        return None
    if blind:
        out.update(state='blind', n=0, m=0)
        return out
    if seen:
        out.update(wall['columns'], state='seen')
    elif 'pitch' in common:
        pitch, ww = common['pitch'], common['ww']
        n = max(1, int((width - 0.5) / pitch))
        if width < ww + 0.7:
            out.update(state='blind', n=0, m=0)
            return out
        out.update(state='lent' if common.get('borrowed') else 'guess', n=n, pitch=pitch, ww=ww,
                   first=(width - (n - 1) * pitch) / 2)
    else:
        return None
    own = wall['rows'] if seen else None
    if own and own['m'] >= 2:
        out.update(m=own['m'], sill=own['sill'], storey=own['storey'], wh=own['wh'])
    elif 'phase' in common:
        storey, wh = common['storey'], common['wh']
        # Sills level with the rest of the building, from the shops to the eaves.
        sill = (common['phase'] - wall['base']) % storey
        if own:
            sill += storey * round((own['sill'] - sill) / storey)
            m = 1
            while sill + m * storey + wh <= height - 0.2:
                m += 1
        else:
            while sill < street + GROUND:
                sill += storey
            m = int((height - 0.25 - wh - sill) / storey) + 1
        while sill - storey >= street + GROUND:
            sill -= storey
            m += 1
        if m < 1:
            out.update(state='blind', n=0, m=0)
            return out
        out.update(m=m, sill=sill, storey=storey, wh=wh)
    elif own:
        out.update(m=1, sill=own['sill'], storey=0.0, wh=own['wh'])
    else:
        return None
    if d is not None:
        out['void'] = ground(d, height, street, out['sill'])
        out['q'] = d['quality']
        if seen and 'opening' in d:
            out['fit'] = fit(out, d, height)
    return out


def fit(r, d, height):
    """Agreement between the drawn windows and the openings of the photograph,
    where the facade is in view: (precision, recall)."""
    drawn = np.zeros(d['facade'].shape, np.uint8)
    for i in range(r['n']):
        for j in range(r['m']):
            u, v = r['first'] + i * r['pitch'], r['sill'] + j * r['storey']
            cv2.rectangle(drawn, (int(round((u - r['ww'] / 2) * SCALE)), int(round((height - v - r['wh']) * SCALE))),
                          (int(round((u + r['ww'] / 2) * SCALE)), int(round((height - v) * SCALE))), 1, -1)
    drawn = (drawn > 0) & d['facade']
    real = cv2.dilate(d['opening'].astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    both = (drawn & real).sum()
    return float(both / max(1, drawn.sum())), float((drawn & d['opening']).sum() / max(1, d['opening'].sum()))


def models(tile, keep=False, measure=True):
    out = []
    for model in tile['models']:
        walls = []
        for dx, dz, plane, left, right, base, top, signed, covered, street in model['walls']:
            walls.append({'origin': (left * dx - plane * dz, left * dz + plane * dx), 'direction': (dx, dz),
                          'width': right - left, 'base': base, 'top': top, 'facing': 1 if signed > 0 else -1,
                          'reach': 0.9, 'street': max(base, street), 'covered': covered})
        common = building(walls, keep) if measure else {}
        out.append({'id': model['id'], 'common': common, 'walls': walls, 'centre': (model['x'], model['z'])})
    return out


def footprints(tile, keep=False, measure=True):
    out = []
    for item in tile['footprints']:
        areas = defaultdict(float)
        for r, ax, az, bx, bz, street in item['walls']:
            areas[r] += (ax * bz - bx * az) / 2
        walls = []
        for r, ax, az, bx, bz, street in item['walls']:
            length = math.hypot(bx - ax, bz - az)
            # Outside is to the right of an anticlockwise ring, to the left in a courtyard.
            facing = (-1 if areas[r] > 0 else 1) * (1 if r == 0 else -1)
            walls.append({'origin': (ax, az), 'direction': ((bx - ax) / (length or 1), (bz - az) / (length or 1)),
                          'width': length, 'base': item['base'], 'top': item['eave'], 'facing': facing,
                          'reach': 2.5, 'street': max(item['base'], street) if not item['clearance'] else item['base']})
        common = building(walls, keep) if measure else {}
        centre = np.mean([w['origin'] for w in walls], axis=0) if walls else (0, 0)
        out.append({'key': item['key'], 'common': common, 'walls': walls, 'centre': tuple(centre)})
    return out


def survey(key):
    path = WORK / 'walls' / (key + '.json')
    tile = json.loads(path.read_text())
    started = time.time()
    result = {'key': key, 'models': models(tile), 'footprints': footprints(tile)}
    settle(result['models'] + result['footprints'])
    (WORK / 'survey').mkdir(exist_ok=True)
    (WORK / 'survey' / (key + '.pkl')).write_bytes(pickle.dumps(result, protocol=5))
    states = Counter(w['record']['state'] if w.get('record') else 'none'
                     for group in ('models', 'footprints') for b in result[group] for w in b['walls'])
    return key, dict(states), time.time() - started


def draw(wall):
    """Preview of a record at the scale of the rectified photograph."""
    r = wall.get('record')
    h, w = wall['mask'].shape
    out = np.full((h, w, 3), 70, np.uint8)
    if not r:
        return out
    red, green, blue = lab_to_rgb(r['colour'])
    out[:] = (blue, green, red)
    height = wall['top'] - wall['base']
    for i in range(r['n']):
        for j in range(r['m']):
            u, v = r['first'] + i * r['pitch'], r['sill'] + j * r['storey']
            a = (int(round((u - r['ww'] / 2) * SCALE)), int(round((height - v - r['wh']) * SCALE)))
            b = (int(round((u + r['ww'] / 2) * SCALE)), int(round((height - v) * SCALE)))
            cv2.rectangle(out, a, b, (245, 240, 235), -1)
            cv2.rectangle(out, (a[0] + 1, a[1] + 1), (b[0] - 1, b[1] - 1), (78, 62, 50), -1)
    street = int((height - (wall['street'] - wall['base'])) * SCALE)
    cv2.line(out, (0, street), (w, street), (0, 0, 255), 1)
    return out


def sheet(key, limit=70, group='models', shuffle=False):
    tile = json.loads((WORK / 'walls' / (key + '.json')).read_text())
    buildings = models(tile, True) if group == 'models' else footprints(tile, True)
    settle(buildings, True)
    cells = []
    walls = [(b.get('id', b.get('key')), k, w) for b in buildings for k, w in enumerate(b['walls']) if 'image' in w]
    walls.sort(key=lambda item: -item[2]['width'] * (item[2]['top'] - item[2]['base']))
    if shuffle:
        # A fair sample of the walls wide enough to matter from the street.
        walls = [item for item in walls if item[2]['width'] >= 6 and item[2].get('record')]
        np.random.default_rng(5).shuffle(walls)
    for name, k, wall in walls[:limit]:
        image, d, r = wall['image'], wall['d'], wall['record']
        over = image.copy()
        if d is not None:
            over[~d['facade']] //= 3
            if 'opening' in d:
                over[d['opening']] = over[d['opening']] // 2 + np.array([0, 0, 127], np.uint8)
        bar = np.full((image.shape[0], 3, 3), 255, np.uint8)
        trio = np.concatenate([image, bar, over, bar, draw(wall)], axis=1)
        if wall['facing'] < 0:
            trio = np.concatenate([image[:, ::-1], bar, over[:, ::-1], bar, draw(wall)[:, ::-1]], axis=1)
        label = f"{name}/{k} {wall['width']:.0f}x{wall['top'] - wall['base']:.0f} "
        label += (r['state'] + (f" {r['n']}x{r['m']}" if r['state'] != 'blind' else '') if r else 'none')
        if r and r.get('fit'):
            label += f" p{r['fit'][0]:.2f} r{r['fit'][1]:.2f}"
        if d is not None:
            label += f" q{d['quality']:.2f} v{d['visible']:.2f}"
        cells.append((trio, label))
    tall, pad, wide = 230, 6, 1900
    lines, line, x = [], [], 0
    for image, label in cells:
        s = tall / image.shape[0]
        image = cv2.resize(image, (max(8, int(image.shape[1] * s)), tall),
                           interpolation=cv2.INTER_NEAREST if s > 1 else cv2.INTER_AREA)[:, :wide]
        image = np.concatenate([np.zeros((16, image.shape[1], 3), np.uint8), image])
        cv2.putText(image, label, (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
        if x + image.shape[1] > wide and line:
            lines.append(line)
            line, x = [], 0
        line.append(image)
        x += image.shape[1] + pad
    lines.append(line)
    page = np.full((len(lines) * (tall + 16 + pad), wide, 3), 40, np.uint8)
    for j, line in enumerate(lines):
        x = 0
        for image in line:
            page[j * (tall + 16 + pad):j * (tall + 16 + pad) + tall + 16, x:x + image.shape[1]] = image
            x += image.shape[1] + pad
    (WORK / 'sheets').mkdir(exist_ok=True)
    for n, start in enumerate(range(0, len(page), 3400)):
        cv2.imwrite(str(WORK / 'sheets' / f"{group}_{key}_{'r' if shuffle else ''}{n}.jpg"), page[start:start + 3400])
    print(key, len(cells), 'walls drawn')


if __name__ == '__main__':
    if '--sheet' in sys.argv:
        setup()
        group = 'footprints' if '--footprints' in sys.argv else 'models'
        for name in sys.argv[2:]:
            if not name.startswith('--'):
                sheet(name, group=group, shuffle='--random' in sys.argv)
    else:
        keys = [p.stem for p in (WORK / 'walls').glob('*.json')]
        done = {p.stem for p in (WORK / 'survey').glob('*.pkl')} if '--resume' in sys.argv else set()
        keys = [k for k in keys if k not in done]
        started = time.time()
        total = Counter()
        with Pool(int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 10, setup) as pool:
            for n, (key, states, seconds) in enumerate(pool.imap_unordered(survey, keys, chunksize=4)):
                total.update(states)
                if n % 100 == 0:
                    print(n, 'of', len(keys), key, round(time.time() - started), 's', dict(total), flush=True)
        print(dict(total), round(time.time() - started), 's')
