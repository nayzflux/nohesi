"""Reconcile OSM walking paths with surveyed street cross-sections.

Run from the root after scripts/fetch-pcrs.py --stairs and pack-lyon.py.
Input: Métropole de Lyon, PCRS Marche escalier, Licence Ouverte 2.0
https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-marche-escalier
"""
import base64
import json
from pathlib import Path
import sys
import zlib
from collections import Counter, defaultdict
from itertools import combinations

sys.path.insert(0, '.geo/lib')
import numpy as np
from pyproj import Transformer
import shapely as geo


def ways():
    source = Path('src/map/tiles.js').read_text(encoding='utf-8')
    tiles = json.loads(source.split('export default ')[1].strip().rstrip(';'))
    for key, value in tiles.items():
        paths = json.loads(zlib.decompress(base64.b64decode(value)))[4]
        for i, path in enumerate(paths):
            yield int(key), i, path


def survey(name):
    with np.load(f'.geo/pcrs-{name}.npz') as data:
        xyz, offsets = data['coords'], data['offsets']
    lon, lat = Transformer.from_crs(2154, 4326, always_xy=True).transform(*xyz[:, :2].T)
    xyz[:, 0] = (lon - 4.83365) * 77800
    xyz[:, 1] = (45.7578 - lat) * 111140
    return xyz, offsets


def edges():
    xyz, offsets = survey('stairs')
    with np.load('.geo/pcrs-stairs.npz') as data:
        # 02 = private building access. It can be a shop threshold, not
        # necessarily an outdoor stair, even very close to a walking path.
        public = data['types'] == '03'
    keep = np.repeat(public, np.diff(offsets))
    keep[offsets[1:]-1] = False
    i = np.flatnonzero(keep)
    segments = np.stack((xyz[i], xyz[i+1]), axis=1)
    return segments[np.hypot(*(xyz[i+1,:2]-xyz[i,:2]).T) > .72]


def flight(records, length):
    # A surveyed riser crosses the walking axis. Its midpoint and its
    # length are more reliable than an arbitrary OSM centre and default width.
    cross = []
    for j, (u, v), (a, b), (y, h) in records:
        if a*b >= 0 or abs(u-v) > .29*abs(a-b) or abs(a-b) > 10:
            continue
        t, d = (u+v)/2, (a+b)/2
        if not -.2 <= t <= length+.2 or abs(d) > min(1.45, .4*abs(a-b)):
            continue
        z = (y+h)/2 if 140 < min(y,h) and abs(y-h) < .14 and max(y,h)<550 else 0
        cross.append((t, d, abs(a-b), z, j))
    if len(cross) < 2:
        return
    if len(cross) == 2:
        # Some surveys only describe the perimeter of a flight. Trust its
        # measured end sections, never manufacture intermediate PCRS steps.
        (u,a,w,y,i),(v,b,s,h,j) = sorted(cross)
        if (min(y,h)>140 and abs(w-s)<.3 and abs(a-b)<.35 and v-u>.8*length
                and .12<abs(h-y)/(v-u)<.72):
            return [i,j], np.array([a,b]), (w+s)/2, [], [round(y*100),round(h*100)]
        return
    shift, width = np.median([r[1:3] for r in cross], axis=0)
    row = []
    for t, d, w, h, j in sorted(cross):
        if abs(w-width) > .25*width or abs(d-shift) > .45:
            continue
        if not row or t-row[-1][0] > .155:
            row.append((t, d, w, h, j))
    if len(row) < 3 or row[-1][0]-row[0][0] < .48*length:
        return
    gaps = np.diff([r[0] for r in row])
    if np.sum(gaps < .72) < .6*len(gaps) or gaps.max() > 3.5:
        return
    # Fit the longitudinal trend only. This avoids jagged handrails from
    # alternating half-treads without erasing measured landing depths.
    t, d, w, y, ids = np.array(row).T
    slope = np.sum((t-t.mean())*(d-d.mean())) / np.sum((t-t.mean())**2)
    ends = d.mean() + slope*(np.array([0, length])-t.mean())
    if abs(slope) > .18 or max(abs(ends)) > 1.45:
        return
    known = np.flatnonzero(y)
    levels = []
    if len(known) > 1:
        lo, hi = known[0], known[-1]
        if t[hi]-t[lo] > .65*length and .03 < abs(y[hi]-y[lo])/length < .76:
            levels = [round(y[lo]*100), round(y[hi]*100)]
    cuts = [round(100*t0) for t0 in t if .14 < t0 < length-.14]
    return ids, ends, float(np.median(w)), cuts, levels


def ramp(records, length):
    # Require two measured flanks spanning the same path. A single break
    # of slope is insufficient to identify a wheelchair ramp or its width.
    sides = []
    for j, (u, v), (a, b), (y, h) in records:
        if v < u:
            u, v, a, b, y, h = v, u, b, a, h, y
        if (min(length,v)-max(0,u) < .68*length or abs(a-b) > .10*(v-u)
                or not .4 < abs((a+b)/2) < 3.2):
            continue
        f = (np.array([0, length])-u)/(v-u)
        sides.append((j, a + f*(b-a), y+f*(h-y) if min(y,h)>140 and max(y,h)<550 else None))
    for (i, p, a), (j, q, b) in combinations(sides, 2):
        width, shift = np.abs(p-q), (p+q)/2
        if (np.max(p*q) > 0 or max(abs(shift)) > .7 or width.min()<1 or width.max()>5
                or abs(width[0]-width[1]) > .45):
            continue
        if a is not None and b is not None and max(abs(a-b)) > .25:
            continue
        h = a if a is not None else b
        if h is None:
            # The renderer checks the local slope on the same terrain as
            # the path. Do not assign zero-height returns to an underpass.
            if length > 4:
                return [i,j], shift, float(width.mean()), [], []
            continue
        if not .02 < abs(h[1]-h[0])/length < .16:
            continue
        return [i,j], shift, float(width.mean()), [], np.rint(h*100).astype(int).tolist()


def main():
    lines = edges()
    tree = geo.STRtree(geo.linestrings(lines[:,:,:2]))
    matched, used = defaultdict(list), set()
    stats = Counter()
    for tile, index, path in ways():
        kind, _, bridge, points = path[:4]
        if bridge or len(path)>4 or kind not in ('steps','footway','path','pedestrian'):
            continue
        pts = np.array(points).reshape(-1,2)/10
        start, end = pts[0], pts[-1]
        length = np.linalg.norm(end-start)
        if length < (1 if kind=='steps' else 3):
            continue
        axis = (end-start)/length
        normal = np.array([-axis[1],axis[0]])
        if max(abs((pts-start) @ normal)) > .36:
            continue
        ids = tree.query(geo.LineString([start,end]), predicate='dwithin', distance=.15 if kind=='steps' else 3)
        if len(ids)<2:
            continue
        ids.sort()
        local = lines[ids,:,:2]-start
        records = zip(ids, local@axis, local@normal, lines[ids,:,2])
        fit = (flight if kind=='steps' else ramp)(records,length)
        if not fit:
            continue
        refs, shifts, width, cuts, levels = fit
        if used.intersection(refs):
            continue
        used.update(refs)
        fitted = np.array([start,end]) + shifts[:,None]*normal
        record = [index, kind, *points[:2], *points[-2:], round(100*width),
                  np.rint(fitted.ravel()*100).astype(int).tolist(), cuts, levels]
        matched[tile].append(record)
        stats['flights' if kind=='steps' else 'ramps'] += 1
        stats['measured elevations'] += bool(levels)
        stats['tread edges'] += len(cuts)
    if not matched:
        raise ValueError('No matching stairs. Check PCRS projection and source tiles.')
    def encode(data):
        return json.dumps(data, separators=(',', ':'))
    packed = {key: base64.b64encode(zlib.compress(encode(rows).encode(), 9)).decode()
              for key, rows in matched.items()}
    output = ('// Generated by scripts/lyon_steps.py. Métropole de Lyon PCRS / OSM contributors.\n'
              'export default ' + encode(packed) + '\n')
    Path('src/map/step-survey.js').write_text(output, encoding='utf-8')
    print(dict(stats), len(output), 'bytes')


if __name__ == '__main__':
    main()
