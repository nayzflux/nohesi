"""Fit stepped Lyon OSM buildings to local 25 cm Métropole / CRAIG 2023
laser grids. Run after roof-lidar.py. No network access or image requests.

python -B scripts/volumes.py --ready   # only while LAS grids are arriving
python -B scripts/volumes.py           # final pass, requires all local grids
python -B scripts/volumes.py --check   # compare against the packed geometry
"""
import argparse
import base64
from collections import Counter
import hashlib
from functools import lru_cache
import json
from pathlib import Path
import zlib

from roof_source import Patch, WORK, RAW, block, cv, footprint_key, np, source
from roof_geometry import fit, fitted_height, orientation, basis
from volumes_parts import PBF, crown, partition, swept_roof, tower_planes
import shapely as geo

CACHE = WORK.parent / 'volumes'
OUTPUT = Path('src/map/volumes.js')
STEP = .25


def quantise(shape):
    rings = []
    for boundary in [shape.exterior, *shape.interiors]:
        r = np.rint(np.asarray(boundary.coords)[:-1] * 10).astype(int)
        r = r[(r != np.roll(r, 1, axis=0)).any(axis=1)]
        if len(r) < 3 or len(r) > 90:
            return None
        rings.append(r)
    p = geo.Polygon(rings[0]/10, [r/10 for r in rings[1:]])
    if not p.is_valid or p.is_empty:
        return None
    return p, [r.ravel().tolist() for r in rings]


def polygon(rings):
    r = [np.asarray(c).reshape(-1, 2)/10 for c in rings]
    return geo.Polygon(r[0], r[1:])


def patch_mask(patch, shape):
    return patch.region([np.asarray(r.coords) for r in [shape.exterior, *shape.interiors]]) > 0


def planes(measurements):
    """Find actual plateaus, excluding intermediate heights on pitched roofs."""
    heights = np.rint(measurements*10).astype(int)
    density = np.convolve(np.bincount(heights), [1, 1, 1, 1, 1], mode='same')
    modes = []
    for _ in range(4):
        peak = int(density.argmax())
        if density[peak] < max(75, len(measurements)*.095):
            break
        nearby = measurements[np.abs(heights-peak) <= 3]
        center = np.median(nearby)
        if np.median(np.abs(nearby-center)) < .135:
            modes.append(round(float(center)*10)/10)
        density[max(0, peak-22):peak+23] = 0
    return sorted(modes)


def regularise(contour, axis):
    """Align edges close to the footprint axes, keeping real diagonals."""
    p = geo.Polygon(contour)
    if not p.is_valid:
        p = p.buffer(0)
    if p.geom_type != 'Polygon' or p.area < 24:
        return None
    p = p.simplify(.58)
    vertices = np.asarray(p.exterior.coords)[:-1] @ axis.T
    lo, hi = vertices.min(0), vertices.max(0)
    if p.area > .92*np.prod(hi-lo):
        x, y = lo
        X, Y = hi
        return geo.Polygon(np.array([[x,y],[X,y],[X,Y],[x,Y]]) @ axis)
    diff = np.roll(vertices, -1, axis=0) - vertices
    snap = np.abs(diff) < np.minimum(.58, np.abs(diff[:, ::-1])*.16)
    xy = vertices.copy()
    for i, d in zip(*np.nonzero(snap)):
        j = (i+1) % len(xy)
        if not (snap[i-1, d] or snap[j, d]):
            xy[i, d] = xy[j, d] = (vertices[i, d]+vertices[j, d])*.5
    shape = geo.Polygon(xy @ axis)
    return shape if shape.is_valid else p


def tier(patch, laser, train, level, parent, angle, tolerance=.42, *, refine=False):
    """Raster support -> simplified upper footprint, clipped against the
    *preceding* tier. Check containment again after game quantisation."""
    kernel = np.ones((5, 5), 'B')
    valid = train.astype('f')
    high = (train & (laser >= level-tolerance)).astype('f')
    count = cv.filter2D(valid, -1, kernel.astype('f'))
    votes = cv.filter2D(high, -1, kernel.astype('f'))
    shape = ((count >= 3) & (votes >= count*.55)).astype('B')
    shape = cv.morphologyEx(shape, cv.MORPH_CLOSE, kernel)
    shape = cv.morphologyEx(shape, cv.MORPH_OPEN, kernel)
    contours, hierarchy = cv.findContours(shape, cv.RETR_CCOMP, cv.CHAIN_APPROX_SIMPLE)
    clip = parent.buffer(-.15, join_style=2)
    records, accepted = [], []
    for ci, contour in enumerate(contours):
        if hierarchy[0, ci, 3] >= 0 or cv.contourArea(contour)*STEP**2 < 24:
            continue
        raw = patch.start + contour.reshape(-1, 2)*patch.step
        p = regularise(raw, basis(angle))
        if p is None:
            continue
        # A lower terrace or a light well can sit entirely inside the
        # setback. Keep it open if plenty of lower returns support it.
        for hole in np.flatnonzero(hierarchy[0, :, 3] == ci):
            if cv.contourArea(contours[hole])*STEP**2 < 24:
                continue
            raw = patch.start + contours[hole].reshape(-1, 2)*patch.step
            court = regularise(raw, basis(angle))
            if court is None or not p.contains(court):
                continue
            support = train & patch_mask(patch, court)
            if support.sum() >= 65 and np.mean(laser[support] < level-1.6) > .85:
                p = p.difference(court)
        if refine and len(p.exterior.coords)>48:
            # Decimate the laser contour first. Intersecting it afterwards
            # restores the breakpoints of the original street boundary.
            p = p.simplify(.83)
        for part in geo.get_parts(p.intersection(clip)):
            if part.geom_type != 'Polygon' or part.area < 24:
                continue
            packed = quantise(part.simplify(.09))
            if not packed and refine:
                packed = quantise(part.simplify(.24))
            if not packed:
                continue
            q, rings = packed
            if (not parent.contains(q) or q.buffer(-1.15).is_empty
                    or any(q.intersects(other) for other in accepted)):
                continue
            selected = train & patch_mask(patch, q)
            if selected.sum() < 70 or np.mean(laser[selected] >= level-tolerance-.03) < .86:
                continue
            records.append(rings)
            accepted.append(q)
    if not records or len(records) > 8:
        return None
    return records, geo.union_all(accepted)


def parapet(patch, shape, measured, height):
    """Require a raised edge around the outline, spread across the roof.
    A vent or a tree return on one side must not create an entire parapet."""
    if shape.interiors or shape.area < 140:
        return None
    mask = patch_mask(patch, shape).astype('B')
    near = cv.dilate(mask, np.ones((3, 3), 'B'))
    inside = cv.erode(mask, np.ones((5, 5), 'B'))
    rim = (near > inside) & (measured > 0)
    values = measured[rim]-height
    elevated = values[(values >= .25) & (values < 1.05)]
    if len(elevated) < max(.16*len(values), shape.length*.45):
        return None
    raised = float(np.median(elevated))
    high = rim & (np.abs(measured-height-raised) < .145)
    # Locate supports along the perimeter in metres rather than pixels of
    # bounding box, which would overweight the long faces of a warehouse.
    boundary = shape.exterior
    samples = geo.line_interpolate_point(boundary, np.arange(0, shape.length, .75))
    col, row = patch.pixel(geo.get_coordinates(samples)).T
    close = cv.dilate(high.astype('B'), np.ones((5, 5), 'B'))
    ok = close[row.clip(0, patch.h-1), col.clip(0, patch.w-1)]
    if ok.mean() < .68 or min(part.mean() for part in np.array_split(ok, 4)) < .43:
        return None
    inner = shape.buffer(-.24, join_style=2)
    if inner.is_empty or inner.geom_type != 'Polygon' or inner.interiors:
        return None
    pair = quantise(inner)
    if not pair or not shape.contains(pair[0]):
        return None
    return [round(raised*10), pair[1][0]]


def analyse(rings, height, datum, laser=None, broad=False):
    footprint = polygon(rings)
    if (not footprint.is_valid or footprint.area < (350 if broad else 180) or height < 4.5
            or height > 140 or len(rings[0]) > 220):
        return None
    coords = [np.asarray(c).reshape(-1, 2)/10 for c in rings]
    patch = Patch(coords[0], STEP, pad=1)
    if min(patch.shape) < 24 or patch.w*patch.h > 2400000:
        return None
    if laser is None:
        laser = patch.get(True)
    y = laser.astype('f')*.01
    mask = patch.region(coords)
    inner = cv.erode(mask, np.ones((7, 7) if broad else (5,5), 'B')) != 0
    available = inner & (y > 0)
    valid = available & (y > datum+3.5) & (y < datum+170)
    if valid.sum() < max(.25*inner.sum(), (.84 if broad else .9)*available.sum(), 330):
        return None
    # Withhold one fifth of the observations before finding planes/edges.
    row, col = np.ogrid[:patch.h, :patch.w]
    test = valid & ((row+2*col)%5 == 0)
    train = valid & ~test
    modes = tower_planes(y,train,datum) if broad else planes(y[train])
    if (not modes or modes[0] < datum+4.4 or test.sum() < 50
            # Neighbouring histogram peaks may drift towards each other
            # after their robust centres are fitted. Reject short steps.
            or any(high-low < 2 for low, high in zip(modes, modes[1:]))
            or min(abs(h-(datum+height)) for h in modes) > max(3.2, height*.27)):
        return None
    error = np.minimum.reduce([np.abs(y[train]-h) for h in modes])
    # For well-separated storeys a metre of plant/ducting cannot move a
    # sample onto the next roof. Use that extra tolerance only when the
    # resulting reduction in withheld error is large (checked below).
    tall = (not broad and np.mean(error < .44) < .72 and footprint.area >= 350 and
            modes[-1]-modes[0] >= 7.5 and modes[-1]-datum >= 16 and
            min(np.diff(modes)) >= 3 and np.mean(error<1.5) >= .73)
    if not (tall or broad) and np.mean(error < .44) < .72:
        return None
    if len(modes) == 1:
        if np.median(error) > .14:
            return None
        rim = parapet(patch, footprint, y, modes[0])
        if not rim:
            return None
        return [round(modes[0]*10), rim, []], dict(rim=1)
    angle = orientation(coords[0])
    parent = footprint
    estimate = np.full(patch.shape, modes[0], 'f')
    levels = []
    for previous,level in zip(modes,modes[1:]):
        tolerance = .48*(level-previous) if broad else 1.15 if tall else .42
        result = tier(patch, y, train, level, parent, angle, tolerance)
        if not result:
            return None
        parts, parent = result
        if parent.area < .07*footprint.area:
            return None
        for p in geo.get_parts(parent):
            estimate[patch_mask(patch, p)] = level
        levels.append([round(level*10), parts])
    # A ridge split into terraces can also produce peaks in a histogram.
    # Each storey must have independent support, and the final profile must
    # outperform the fitted single-roof family on withheld returns.
    residual = np.abs(estimate[test]-y[test])
    # The noisy-tower family allows about one floor of variation on the
    # terraces. Only accept it for a very large gain in absolute metres.
    limit,required,median,local,share = ((3., .75, 1.25, 3., .66) if broad else
                                        (1.5, .77, .55, 1.5, .72) if tall else
                                        (.5, .73, .21, .43, .62))
    if np.mean(residual < limit) < required or np.median(residual) > median:
        return None
    for level in modes:
        support = test & (np.abs(estimate-level) < .1)
        if support.sum() < 14 or np.mean(np.abs(y[support]-level) < local) < share:
            return None
    rc = np.column_stack(np.nonzero(test))[:, ::-1]
    xyz = patch.start + STEP*rc
    single = fit(patch, coords, laser, train, angle)
    flat = np.median(y[train])
    errors = [np.abs(y[test]-flat)]
    if single:
        errors.append(np.abs(y[test]-fitted_height(xyz, coords, angle, single)))
    prior = min(float(e.clip(0, 7).mean()) for e in errors)
    after = float(residual.clip(0, 7).mean())
    if after > prior*.7 or prior-after < .22:
        return None
    if tall and (after > prior*.55 or prior-after < .72
                 or residual.mean() > .6*np.mean(abs(y[test]-datum-height))):
        return None
    if broad:
        reference = min(np.mean(abs(y[test]-datum-height)), *(e.mean() for e in errors))
        if residual.mean() > reference*.56 or reference-residual.mean() < 1.75:
            return None
    # A rim belongs to its measured roof alone. Lower terraces can be
    # interrupted by a higher wall, so only model rims on the highest tier.
    rims = [parapet(patch, polygon(rings), y, modes[-1]) for rings in levels[-1][1]]
    if any(rims):
        levels[-1].append(rims)
    return [round(modes[0]*10), None, levels], dict(
        count=len(residual), before=prior, after=after, topRims=sum(map(bool, rims)),
        tall=bool(tall), broad=broad,
        rawBefore=min(float(e.mean()) for e in errors), rawAfter=float(residual.mean()),
        within50cm=int((residual <= .50).sum()), area=round(footprint.area),
        rise=round(modes[-1]-modes[0], 1))


def analyse_parts(rings, height, datum, pieces=None, laser=None):
    """Some commercial blocks carry the height of the highest antenna on
    the whole footprint. Align neighbouring OSM parts with real plateaux,
    keep the street-level perimeter and reconstruct the upper envelope."""
    footprint = polygon(rings)
    if not footprint.is_valid or footprint.area < 220:
        return None
    parts = partition(footprint) if pieces is None else pieces
    if not parts:
        return None
    patch = Patch(np.asarray(footprint.exterior.coords), STEP, pad=1)
    if patch.w*patch.h > 2400000:
        return None
    if laser is None:
        laser = patch.get(True)
    y = laser.astype('f')*.01
    inside = cv.erode(patch_mask(patch,footprint).astype('B'), np.ones((5,5),'B')) > 0
    usable = inside & (y > datum+3) & (y < datum+190)
    row, col = np.ogrid[:patch.h, :patch.w]
    test = usable & ((row+2*col)%5 == 0)
    train = usable & ~test
    bodies, curves = [], {}
    for part in parts:
        interior = part.buffer(-.55)
        if interior.geom_type != 'Polygon' or interior.is_empty:
            return None
        mask = patch_mask(patch, interior)
        sample = train & mask
        if sample.sum() < max(75, mask.sum()*.23):
            return None
        values = y[sample]
        curve = swept_roof(part, patch.start+np.argwhere(sample)[:,::-1]*STEP, values)
        if curve:
            level = round(min(curve[2])-1.5, 1)
            curves[level] = part, curve
        else:
            # Take the strongest mode, not the tallest plant on a terrace.
            dm = np.rint(values*10).astype(int)
            peak = np.convolve(np.bincount(dm), np.ones(9), mode='same').argmax()
            level = round(float(np.median(values[abs(dm-peak)<=5])), 1)
            if np.mean(abs(values-level) < 1.2) < .3:
                return None
            # A large penthouse or service floor may stand on part of
            # the terrace. It needs both a plateau and a coherent outline.
            higher = values[values > level+4]
            if len(higher) > .21*len(values):
                roof = round(float(np.median(higher)), 1)
                if np.mean(abs(higher-roof) < 1.5) > .55:
                    deck = tier(patch, y, train & patch_mask(patch,part), roof-1.1, part,
                                orientation(np.asarray(part.exterior.coords)))
                    if deck and deck[1].area < .8*part.area:
                        bodies.append((roof,deck[1]))
        bodies.append((level,part))
    # Adjoining offices can share a floor even if the terraces have
    # slightly different build-ups. Do not invent a 30 cm storey.
    for level in sorted(set(h for h,_ in bodies)):
        if level in curves:
            continue
        nearby = [i for i,(h,_) in enumerate(bodies) if level <= h < level+1.5 and h not in curves]
        if len(nearby) > 1:
            common = bodies[max(nearby,key=lambda i:bodies[i][1].area)][0]
            for i in nearby:
                bodies[i] = common, bodies[i][1]
    planes = sorted(set(h for h,_ in bodies))
    low, high = planes[0], planes[-1]
    if (high-low < 4 or low-datum < 4.5 or low in curves or len(planes) > 9
            or any(b-a < 2 for a,b in zip(planes,planes[1:]))):
        return None
    estimate = np.full(patch.shape, low, 'f')
    parent, levels = footprint, []
    for level in planes[1:]:
        outline = geo.union_all([p for h,p in bodies if h >= level])
        clipped = outline.intersection(parent.buffer(-.13,join_style=2))
        shapes, packed = [], []
        for item in geo.get_parts(clipped):
            if item.geom_type != 'Polygon' or item.area < 10:
                continue
            pair = quantise(item.simplify(.08))
            if not pair or not parent.contains(pair[0]) or any(pair[0].intersects(other) for other in shapes):
                return None
            q, raw = pair
            packed.append(raw)
            shapes.append(q)
            estimate[patch_mask(patch,q)] = level
        parent = geo.union_all(shapes)
        if not packed or parent.area < .78*outline.area:
            return None
        entry = [round(level*10),packed]
        if level in curves:
            part, curve = curves[level]
            q = part.intersection(parent)
            if q.geom_type != 'Polygon' or q.area < part.area*.72:
                return None
            cap = crown(q, curve, patch, y, height+datum)
            if not cap:
                return None
            entry.extend([None,cap])
            region = patch_mask(patch,q)
            coords = patch.start + np.argwhere(region)[:,::-1]*STEP
            estimate[region] = np.interp(coords@curve[0], *curve[1:])
        levels.append(entry)
    errors = abs(estimate[test]-y[test])
    target = np.minimum(abs(y[test]-np.median(y[train])), 7)
    prior = float(target.mean())
    after = float(errors.clip(0,7).mean())
    actual = abs(y[test]-(datum+height))
    if (after > min(prior,actual.clip(0,7).mean())*.62 or prior-after < .7
            or np.median(errors) > .9 or np.mean(errors < 2) < .74):
        return None
    return [round(low*10),None,levels], dict(
        count=len(errors), before=prior, after=after, topRims=0, parts=len(parts), crowns=len(curves),
        rawBefore=float(abs(y[test]-np.median(y[train])).mean()), rawAfter=float(errors.mean()),
        extrusion=float(actual.mean()), within50cm=int((errors <= .5).sum()),
        area=round(footprint.area), rise=round(float(estimate.max())-low,1))


def datum_lookup(tiles):
    """Same bilinear ground surface and upper median as architecture.js."""
    @lru_cache(maxsize=24)
    def grid(key):
        step, delta, *_ = block(tiles, key)
        n = 240//step+1
        return step, (np.cumsum(delta)/10).astype('f').reshape(n, n)

    def datum(outline):
        ring = np.asarray(outline).reshape(-1, 2)/10
        levels = []
        for x, z in ring[::max(1, len(outline)//16)]:
            i, j = int(x//240), int(z//240)
            key = i*1000+j
            if key not in tiles:
                return None
            step, h = grid(key)
            u, v = (x-i*240)/step, (z-j*240)/step
            a, b = int(u), int(v)
            w, t = u-a, v-b
            levels.append((h[b, a]*(1-w)+h[b, a+1]*w)*(1-t)
                          + (h[b+1, a]*(1-w)+h[b+1, a+1]*w)*t)
        return float(sorted(levels)[len(levels)//2])
    return datum


def scan(key, tiles, datum):
    entries, stats, occupied = {}, {}, set()
    for height, style, pitched, rings, label, *extra in block(tiles, key)[3]:
        h = footprint_key(rings)
        if h in occupied:
            entries.pop(h, None)
            stats.pop(h, None)
            continue
        occupied.add(h)
        if (extra and extra[0]) or height < 45:
            continue
        if cv.contourArea(np.asarray(rings[0], 'f').reshape(-1, 2)) < 18000:
            continue
        base = datum(rings[0])
        if base is None:
            continue
        result = None if label else analyse(rings, height/10, base)
        if not result and height >= 100:
            result = analyse_parts(rings, height/10, base)
        if not result and not label and height >= 90:
            result = analyse(rings, height/10, base, broad=True)
        if not result:
            continue
        record, info = result
        if record[1] and abs(record[0]*.1-base-height*.1) > 1.65:
            continue
        signature = 2166136261
        for ring in rings:
            for value in [len(ring), *ring]:
                signature = ((signature ^ (value & 65535)) * 16777619) & 0xffffffff
        entries[h] = [signature, height, round(base*10), *record]
        stats[h] = info
    return entries, stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ready', action='store_true')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--sample', type=int, help='Limit to central tiles, do not update game data')
    args = parser.parse_args()
    tiles = source('tiles')
    datum = datum_lookup(tiles)
    CACHE.mkdir(parents=True, exist_ok=True)
    deps = [Path(__file__), Path('scripts/roof_source.py'), Path('scripts/roof_geometry.py'),
            Path('scripts/roof-lidar.py'),Path('scripts/volumes_parts.py')]
    version = hashlib.sha256(b''.join(p.read_bytes() for p in deps))
    with PBF.open('rb') as raw:
        version.update(hashlib.file_digest(raw, 'sha256').digest())
    # A building's ground samples can cross tile boundaries. Also invalidate
    # cached empty blocks when the original survey coverage is extended.
    for key, payload in sorted(tiles.items()):
        version.update(f'{key}:'.encode())
        version.update(payload.encode())
    for path in sorted(RAW.glob('*.laz')):
        stat = path.stat()
        version.update(f'{path.name}:{stat.st_size}:{stat.st_mtime_ns}'.encode())
    tag = version.hexdigest()[:28]
    packed, examples = {}, []
    stats = Counter()
    def order(k):
        i = round(k/1000)
        return (i+.5)**2 + (k-1000*i+.5)**2
    for key in sorted(tiles, key=order)[:args.sample]:
        cached = CACHE / f'{key}.json'
        if cached.exists():
            saved, entries, reports = json.loads(cached.read_text())
        else:
            saved = None
        if saved != tag:
            try:
                entries, reports = scan(key, tiles, datum)
            except FileNotFoundError as e:
                if not args.ready or 'roof-lidar.py' not in str(e):
                    raise
                stats['pending'] += 1
                continue
            cached.write_text(json.dumps([tag, entries, reports], separators=(',', ':')))
        stats['scanned'] += 1
        if not entries:
            continue
        packed[key] = base64.b64encode(zlib.compress(json.dumps(entries, separators=(',', ':')).encode(), 9)).decode()
        for identity, report in reports.items():
            if 'rim' in report:
                stats['parapets'] += 1
            else:
                examples.append(dict(tile=key, id=int(identity), **report))
                stats['tiers'] += 1
                stats['observations'] += report['count']
                stats['topRims'] += report['topRims']
                stats['partGroups'] += int('parts' in report)
                stats['tall'] += int(report.get('tall',False))
                stats['broad'] += int(report.get('broad',False))
                stats['crowns'] += report.get('crowns',0)
                stats['within50cm'] += report['within50cm']
                for label in ('before', 'after', 'rawBefore', 'rawAfter'):
                    stats[label] += report['count']*report[label]
        if stats['scanned'] % 100 == 0:
            print(stats['scanned'], 'tiles, stepped / parapet', stats['tiers'], stats['parapets'], flush=True)
    for label in ('before', 'after', 'rawBefore', 'rawAfter'):
        stats[label] = round(stats[label]/max(1, stats['observations']), 4)
    print(stats)
    path = CACHE / ('sample.json' if args.sample else 'survey.json')
    path.write_text(json.dumps(dict(stats=stats, buildings=examples), indent=2))
    if args.sample:
        return
    if not packed:
        raise ValueError('No valid survey data')
    bundle = ('// Generated by scripts/volumes.py from Lyon LiDAR 2023 and OSM. See public/licences/lyon.txt\n'
              + 'export default ' + json.dumps(packed, separators=(',', ':')) + '\n')
    if args.check:
        if bundle != OUTPUT.read_text('utf8'):
            raise ValueError('Rebuild the volume cache')
    else:
        OUTPUT.write_text(bundle, encoding='utf8')
    print(len(bundle), 'bytes', path)


if __name__ == '__main__':
    main()
