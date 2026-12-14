"""Reconcile Lyon's existing tram track and boarding edges with the PCRS.

Run after pack-lyon.py, station-platforms.py and fetch-pcrs.py --rails / --platforms.
Métropole de Lyon (Licence Ouverte 2.0):
https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-rail
https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-quai-rail
"""
from collections import defaultdict
from itertools import combinations
from lyon_steps import Path, geo, np, survey, ways, json, base64, zlib


def lines(name):
    xyz, starts = survey(name)
    return geo.linestrings(xyz[:, :2], indices=np.repeat(np.arange(len(starts)-1), np.diff(starts)))


def gauge(tree, p, tangent):
    """Intersect the track normal with a pair of opposed, near parallel rails."""
    dx, dz = tangent
    cross = np.array([-dz, dx])
    ray = geo.LineString([p - 1.4*cross, p + 1.4*cross])
    found = []
    for j in tree.query(ray, predicate='intersects'):
        rail = tree.geometries[j]
        hit = rail.intersection(ray)
        if not isinstance(hit, geo.Point):
            continue
        s = rail.project(hit)
        a = rail.interpolate(max(0, s-1))
        b = rail.interpolate(s+1)
        run = (b.x-a.x)*dx + (b.y-a.y)*dz
        if abs(run) < .3:
            continue
        lean = ((b.y-a.y)*dx - (b.x-a.x)*dz)/run
        if abs(lean) < .21:
            found.append(((hit.x-p[0])*(-dz) + (hit.y-p[1])*dx, lean))
    pairs = [(r+l)/2 for (l, a), (r, b) in combinations(sorted(found), 2)
             if l < 0 < r and abs(a-b) < .06 and abs((r-l)-1.435) < .105]
    if not pairs or max(pairs)-min(pairs) > .06 or abs(pairs[0]) > .52:
        return
    return pairs[0]*cross


def match(tree, axis, stops):
    # Preserve the junctions with other ways, especially deck transitions.
    # A single isolated fix at a switch must not bend an entire line.
    if axis.length < 6 or not len(tree.query(axis, predicate='dwithin', distance=1.3)):
        return
    samples = geo.segmentize(axis, 3.5)
    points = np.array(samples.coords)
    nearby = stops.query(axis, predicate='dwithin', distance=30)
    # Keep both the boarding alignment and neighbouring way endpoints
    # straight. Moving one end of a platform can cut through its ramp.
    taper = np.ones(len(points))
    for stop in stops.geometries[nearby]:
        distance = np.hypot(*(points-np.array(stop.coords[0])).T)
        taper = np.minimum(taper, np.clip((distance-20)/10, 0, 1))
    shifts = [None]
    for a, p, b in zip(points, points[1:], points[2:]):
        v = b-a
        shifts.append(gauge(tree, p, v / np.linalg.norm(v)) if np.linalg.norm(v) > .2 else None)
    shifts.append(None)
    aligned = points.copy()
    for i, shift in enumerate(shifts):
        if shift is None:
            continue
        before, after = shifts[i-1], shifts[i+1]
        if not any(other is not None and np.linalg.norm(other-shift) < .24 for other in (before, after)):
            continue
        # Taper the ends into the unchanged map, with bounded lateral drift.
        n = np.linalg.norm(shift)
        if n < .03:
            continue
        d = min(np.linalg.norm(points[i]-points[i-1]), np.linalg.norm(points[i+1]-points[i]))
        aligned[i] += shift * taper[i] * min(1, .14*d/n if before is None or after is None else 1)
    if np.max(np.linalg.norm(aligned-points, axis=1)) < .07:
        return
    line = geo.LineString(aligned).simplify(.025)
    if not line.is_simple or abs(line.length-axis.length) > .02*axis.length:
        return
    return np.rint(np.array(line.coords).ravel()*100).astype(int).tolist()


def platforms(source):
    # Associate existing OSM platform IDs only. Never materialise additional
    # stops from an unlabelled rail edge or a platform belonging to a train.
    traces = json.loads(source.split('traces = ')[1].splitlines()[0])
    tree = geo.STRtree(lines('platforms'))
    edges = {}
    for key, tunnel, points in traces:
        if tunnel:
            continue
        trace = geo.LineString(np.array(points)/10)
        nearby = trace.buffer(.85)
        for j in sorted(tree.query(nearby, predicate='intersects')):
            line = tree.geometries[j]
            if line.intersection(nearby).length < 10:
                continue
            edge = np.rint(np.array(line.simplify(.04).coords).ravel()*100).astype(int).tolist()
            edges.setdefault(key, []).append(edge)
    return edges


def main():
    rails = geo.STRtree(lines('rails'))
    source = Path('src/map/platforms.js').read_text(encoding='utf-8')
    names = json.loads(source.split('byStop = ')[1].splitlines()[0])
    stops = geo.STRtree([geo.Point(np.array(x.split(','), dtype=float)/10) for x in names])
    aligned = defaultdict(list)
    for tile, index, path in ways():
        kind, _, bridge, points = path[:4]
        if kind != 'tram' or bridge or len(path) > 4:
            continue
        matchpoints = match(rails, geo.LineString(np.array(points).reshape(-1, 2)/10), stops)
        if matchpoints:
            aligned[tile].append([index, *points[:2], *points[-2:], matchpoints])
    edges = platforms(source)
    def encode(data):
        return json.dumps(data, separators=(',', ':'))
    packed = {key: base64.b64encode(zlib.compress(encode(rows).encode(), 9)).decode()
              for key, rows in aligned.items()}
    output = ('// Generated by scripts/lyon_tracks.py. Métropole de Lyon PCRS / OSM contributors.\n'
              'export const tracks = ' + encode(packed) + '\nexport const platforms = ' + encode(edges) + '\n')
    Path('src/map/track-survey.js').write_text(output, encoding='utf-8')
    print(sum(map(len, aligned.values())), 'tram ways,', len(edges), 'platform traces,', len(output), 'bytes')


if __name__ == '__main__':
    main()
