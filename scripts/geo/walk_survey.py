"""Reconcile mapped paving, barriers and PCRS edges with the existing walking paths.

Run from the root after pack-lyon.py. No layer in this file adds a routing edge.
Use --inspect TILE for a local read-only report (no output files).
"""
import argparse
import base64
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math
import sys
import zlib

from common import GEO, ROOT
sys.path.insert(0, str(ROOT / 'scripts'))
import numpy as np
import osmium as osm
import shapely as geo
from lyon_sources import xy, inside
from lyon_breaklines import local_coords, sample
from lyon_profiles import metric, normalized
from roof_source import source, block
from walk_survey_lidar import laser, stair_fit, stairs, profile, ortho_check

WALKS = ('pedestrian', 'footway', 'path')
SURFACES = {'unhewn_cobblestone': 'cobble', 'cobblestone': 'cobble',
            'sett': 'sett', 'paving_stones': 'pavers', 'asphalt': 'asphalt'}


def paving(tags):
    """Only explicit material evidence. Crossings belong to the carriageway."""
    if (tags.get('highway') not in WALKS or tags.get('area') == 'yes'
            or tags.get('footway') in ('crossing', 'traffic_island')
            or tags.get('location') == 'underground' or tags.get('covered') == 'yes'
            or tags.get('bridge', 'no') != 'no' or tags.get('tunnel', 'no') != 'no'
            or tags.get('indoor') == 'yes' or tags.get('layer', '0') != '0'):
        return
    material = SURFACES.get(tags.get('surface'))
    # Most asphalt sidewalks are already part of a road mesh.
    if material == 'asphalt' and tags.get('footway') == 'sidewalk' and not tags.get('name'):
        return
    return material


def handrail(tags):
    side = tags.get('handrail')
    left = side in ('left', 'both', 'yes') or tags.get('handrail:left') == 'yes'
    right = side in ('right', 'both', 'yes') or tags.get('handrail:right') == 'yes'
    return 2 if left and right else -1 if left else 1 if right else 0


def mapped():
    """Repeat the packing split, then require an exact match to the shipped points."""
    file = str(GEO/'lyon.osm.pbf')
    barriers = {}
    for node in osm.FileProcessor(file, osm.osm.NODE).with_filter(osm.filter.KeyFilter('barrier')):
        kind = node.tags['barrier']
        if (kind in ('cycle_barrier', 'bollard', 'gate') and inside(*xy(node))
                and node.tags.get('bollard') != 'removable' and node.tags.get('access') != 'private'):
            barriers[node.id] = (kind, xy(node))
    data = osm.FileProcessor(file, osm.osm.NODE | osm.osm.WAY).with_locations()
    data = data.with_filter(osm.filter.EntityFilter(osm.osm.WAY))
    kinds = (*WALKS, 'living_street', 'residential', 'service', 'unclassified', 'tertiary')
    data = data.with_filter(osm.filter.TagFilter(*(('highway', k) for k in kinds)))
    index = {}
    rough = defaultdict(list)
    for way in data:
        if (len(way.nodes) < 2 or not way.nodes[0].location.valid()
                or not inside(*xy(way.nodes[0]))):
            continue
        if (way.tags.get('name') and SURFACES.get(way.tags.get('surface')) == 'cobble'
                and way.tags.get('highway') not in ('path', 'footway') and way.tags.get('area') != 'yes'):
            rough[normalized(way.tags['name'])].append(geo.LineString([xy(n) for n in way.nodes]))
        if not paving(way.tags):
            continue
        path = geo.LineString([xy(n) for n in way.nodes if n.location.valid()]).simplify(.55)
        if not path.is_simple or path.is_ring or path.length < .7:
            continue
        points = list(path.segmentize(24).coords)
        obstacles = [(n.ref, *barriers[n.ref]) for n in way.nodes if n.ref in barriers]
        tags = dict(way.tags)
        for i in range(0, len(points)-1, 12):
            part = points[i:i+13]
            x, z = part[len(part)//2]
            key = (math.floor(x/240)*1000+math.floor(z/240), tags['highway'],
                   tuple(round(v*10) for pt in part for v in pt))
            index[key] = (way.id, tags, obstacles) if key not in index else None
    return index, rough


def road_materials(rough):
    """Refine the material already matched by lyon_profiles.widths on IGN ways.

    Only current stone sections may be refined. Do not copy paving to an
    asphalt continuation, including where both stretches have the same name.
    """
    slabs = defaultdict(list)
    for row in json.loads((GEO/'chaussee.json').read_bytes())['features']:
        p = row['properties']
        if (p['revetementchaussee'] or '').startswith('Dall'):
            slabs[normalized(p['nomvoie1'])].append(geo.geometry.shape(row['geometry']))
    text = (ROOT/'src/map/streets.js').read_text('utf8')
    data = json.loads(text.split('export default ')[1].strip().rstrip(';'))
    ways, _ = json.loads(zlib.decompress(base64.b64decode(data)))
    out = defaultdict(list)
    for name, _, flags, _, xyz, *extra in ways:
        if flags & 12 or not extra or not extra[0] or extra[0][3] != 1:
            continue
        line = geo.LineString(np.array(xyz).reshape(-1, 3)[:, :2]/10)
        p = geo.line_interpolate_point(line, [.2, .5, .8], normalized=True)
        lambert = geo.points(*metric(geo.get_x(p), geo.get_y(p)))
        key = normalized(name)
        if any(np.sum(geo.distance(p, r) < 4) >= 2 for r in rough[key]):
            material = 'cobble'
        elif any(np.sum(geo.distance(lambert, r) < 4) >= 2 for r in slabs[key]):
            material = 'pavers'
        else:
            continue
        out[name].append([*np.rint(np.array(line.bounds)*10).astype(int).tolist(), material])
    return out


@dataclass
class Walk:
    tile: int
    index: int
    way: int
    source: list
    tags: dict
    obstacles: list
    axis: geo.LineString
    points: np.ndarray
    distance: np.ndarray
    width: float
    widths: np.ndarray
    steep: bool
    measured: int = 0
    levels: np.ndarray | None = None
    edges: np.ndarray | None = None


def candidates(osm_paths, grid, only=None):
    tiles = source('tiles')
    steps = source('step-survey')
    decks = source('path-decks')
    bollards = set()
    paths = []
    for key in sorted(tiles) if only is None else [only]:
        surveyed = {row[0] for row in block(steps, key)}
        elevated = {tuple(row[:4]) for row in decks.get(key, [])}
        data = block(tiles, key)
        bollards.update((v[1], v[2]) for v in data[5] if v[0] == 'bollard')
        for index, path in enumerate(data[4]):
            k, w, bridge, p = path[:4]
            if (k not in WALKS or bridge or len(path) > 4 or index in surveyed
                    or (index, k, *p[:2]) in elevated):
                continue
            match = osm_paths.get((key, k, tuple(p)))
            if not match:
                continue
            way, tags, obstacles = match
            axis = geo.LineString(np.array(p).reshape(-1, 2)/10)
            if axis.length < .7 or not axis.is_simple:
                continue
            width = w/10 or (4 if k == 'pedestrian' else 1.75)
            test = np.array(axis.segmentize(4).coords)
            y = sample(grid, *test.T)
            steep = (axis.length >= 5 and tags.get('footway') != 'sidewalk'
                     and np.ptp(y) > max(.75, .075*axis.length))
            points = np.array(axis.segmentize(2 if steep else 4).coords)
            points = points[np.r_[True, np.linalg.norm(np.diff(points, axis=0), axis=1) > .05]]
            length = np.linalg.norm(np.diff(points, axis=0), axis=1)
            paths.append(Walk(key, index, way, path, tags, obstacles, axis, points,
                              np.r_[0, length.cumsum()], width, np.full(len(points), width, float), steep))
    # A gate belongs to the path, but almost all bollards have already
    # been exported as individual props, sometimes in the adjacent tile.
    for walk in paths:
        walk.obstacles = [(ref, kind, pt) for ref, kind, pt in walk.obstacles
                          if kind != 'bollard' or tuple(round(v*10) for v in pt) not in bollards]
        yield walk


class Boundaries:
    """Only intersect a path's own neighbourhood. Keep elevations when known."""

    def __init__(self):
        self.layers = []
        for name in ('pcrs', 'pcrs-walls', 'pcrs-facades'):
            with np.load(GEO / (name+'.npz')) as file:
                points, offsets = local_coords(file['coords']), file['offsets']
            lines = geo.linestrings(points[:, :2], indices=np.repeat(
                np.arange(len(offsets)-1), np.diff(offsets)))
            self.layers.append((geo.STRtree(lines), points, offsets))

    def nearby(self, path):
        parts = []
        for tree, points, offsets in self.layers:
            for i in tree.query(path, predicate='dwithin', distance=5):
                p = points[offsets[i]:offsets[i+1]]
                parts.append(np.stack([p[:-1], p[1:]], axis=1))
        return np.concatenate(parts) if parts else None


def sections(points, distance, edges):
    """Intersect the signed local normals with roughly parallel survey edges."""
    tangent = np.gradient(points, distance, axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), .001)
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    cuts = [[] for _ in points]
    if edges is None:
        return normal, cuts
    delta = edges[:, 1, :2]-edges[:, 0, :2]
    along = tangent @ delta.T
    offset = np.sum(points*tangent, axis=1)[:, None] - tangent @ edges[:, 0, :2].T
    row, col = np.where((offset*(offset-along) <= 0) &
                        (np.abs(along) > .82*np.linalg.norm(delta, axis=1)) &
                        (np.abs(along) > .08))
    fraction = offset[row, col]/along[row, col]
    hit = edges[col, 0, :2]+fraction[:, None]*delta[col]
    across = ((hit-points[row])*normal[row]).sum(axis=1)
    for i, j, t, d in zip(row, col, fraction, across):
        if abs(d) > 5:
            continue
        a, b = edges[j, :, 2]
        y = a+t*(b-a) if 140 < min(a, b) and max(a, b) < 550 else np.nan
        cuts[i].append((d, y))
    return normal, cuts


def fit(walk, edges):
    """Estimate a corridor from adjacent cuts. Never span an intervening kerb."""
    p, s = walk.points, walk.distance
    normal, cuts = sections(p, s, edges)
    shift = np.full(len(p), np.nan)
    width = np.full(len(p), np.nan)
    heights = np.full((len(p), 2), np.nan)
    for i, values in enumerate(cuts):
        values.sort()
        best = math.inf
        for (a, y), (b, h) in zip(values, values[1:]):
            w, d = b-a, (a+b)/2
            if (not .82 < w <= min(8, max(4.5, 1.8*walk.width)) or
                    abs(d) > min(1.25, .48*w) or (walk.source[1] and abs(w-walk.width) > .45*walk.width)):
                continue
            cost = abs(d)/w+.17*abs(math.log(w/walk.width))
            if cost < best:
                best = cost
                shift[i], width[i], heights[i] = d, w, (y, h)
    good = np.isfinite(width)
    # A single cross-section can be the mouth of a driveway. Require
    # sustained support before departing from an OSM centreline or width.
    if good.sum() < max(3, .32*len(p)):
        return
    ok = np.flatnonzero(good)
    consistent = np.zeros(len(s), bool)
    for a, b in zip(ok, ok[1:]):
        if s[b]-s[a] <= 6.1 and abs(shift[b]-shift[a]) < .85 and abs(width[b]-width[a]) < 1:
            consistent[[a, b]] = True
    if consistent.sum() < max(3, .29*len(p)):
        return
    ok = np.flatnonzero(consistent)
    # Gradually return to the original axis at a junction or where evidence
    # goes missing. The terminal points MUST coincide across tile boundaries.
    reach = np.minimum.reduce([s/3, (s[-1]-s)/3, np.ones_like(s)])
    nearest = np.abs(s[:, None]-s[ok]).min(axis=1)
    confidence = np.clip((10-nearest)/6, 0, 1)
    segments = np.diff(p, axis=0)/np.diff(s)[:, None]
    bend = np.r_[False, (segments[1:]*segments[:-1]).sum(axis=1) < .75, False]
    if bend.any():
        # A dead end turning into a parallel sidewalk is not an extension
        # of the preceding full-width pavement through a retaining wall.
        around = np.abs(s[:, None]-s[bend]).min(axis=1)
        confidence *= np.clip(around/3, 0, 1)
    move = np.interp(s, s[ok], shift[ok])*confidence*reach
    widths = np.interp(s, s[ok], width[ok])
    widths = walk.width+(widths-walk.width)*confidence
    # Ease transitions instead of following survey noise or a sudden recess.
    for order in (range(1, len(p)), range(len(p)-2, -1, -1)):
        for i in order:
            j = i-order.step
            step = abs(s[i]-s[j])
            widths[i] = min(widths[i], widths[j]+.40*step)
            if i not in (0, len(p)-1):
                move[i] = np.clip(move[i], move[j]-.25*step, move[j]+.25*step)
    points = p+normal*move[:, None]
    if not geo.LineString(points).is_simple:
        return
    walk.measured = len(ok)
    walk.points, walk.widths = points, widths
    heights[~consistent] = np.nan
    return heights


def measure(walks, flights, ground):
    slopes = [w for w in walks if w.steep]
    items = [*slopes, *flights]
    if not items:
        return
    readings = laser(np.concatenate([w.points for w in items]))
    start = 0
    for item in items:
        values = readings[start:start+len(item.points)]
        start += len(item.points)
        if isinstance(item, Walk):
            floor = sample(ground, *item.points.T)
            item.levels = profile(item.points, floor, values, item.edges)
            if item.measured and item.widths.max() > item.width*1.25:
                ortho_check(item)
        else:
            item.levels = stair_fit(item, values)


def stitch(walks):
    """Unify consecutive packed parts of one way, never unrelated crossings."""
    joints = defaultdict(list)
    for w in walks:
        for i in [0, -1]:
            xy = tuple(np.rint(w.points[i]*10).astype(int))
            joints[w.way, xy].append((w, i))
    for members in joints.values():
        if len(members) != 2:
            continue
        # Where the other part uses the unadjusted OSM width, join it
        # exactly so the transition does not appear as a tile-wide notch.
        original = [w.width for w, i in members if not w.measured]
        width = original[0] if original else min(w.widths[i] for w, i in members)
        for w, i in members:
            if w.measured:
                w.widths[i] = width
                ds = np.abs(w.distance-w.distance[i])
                affected = (ds > 0) & (ds < 4)
                w.widths[affected] += (width-w.widths[affected])*(1-ds[affected]/4)
        if all(w.levels is not None for w, i in members):
            heights = [w.levels[i] for w, i in members]
            if abs(heights[0]-heights[1]) < .16:
                for w, i in members:
                    w.levels[i] = sum(heights)*.5


def safe_widths(points, widths):
    """Prevent the inside cheek from going backwards on a short elbow.

    Check the same miter as paths.controls, after centimetre quantization.
    End caps have zero longitudinal projection, so shared widths stay put.
    """
    p = np.rint(points*100)/100
    result = np.rint(widths*100)/100
    delta = np.diff(p, axis=0)
    length = np.linalg.norm(delta, axis=1)
    tangent = delta/length[:, None]
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    a = np.vstack((normal[0], normal))
    b = np.vstack((normal, normal[-1]))
    offset = .5*(a+b)/np.maximum(1.04, 1+(a*b).sum(axis=1))[:, None]
    for _ in range(4):
        run = np.diff(result[:, None]*offset, axis=0)
        swing = abs((run*tangent).sum(axis=1))
        turns = np.flatnonzero(swing > .96*length)
        if not len(turns):
            return result
        for i in turns:
            ids = slice(max(1, i), min(len(p)-1, i+2))
            result[ids] = np.floor(result[ids]*90*length[i]/swing[i])/100
    return result


def fingerprint(points):
    value = 2166136261
    for v in points:
        value = ((value ^ v)*16777619) & 0xffffffff
    return value


def gates(walk, seen):
    result = []
    for ref, kind, xy0 in walk.obstacles:
        if ref in seen:
            continue
        pt = geo.Point(xy0)
        if walk.axis.distance(pt) > .66:
            continue
        d = walk.axis.project(pt)
        a = walk.axis.interpolate(max(0, d-.85))
        b = walk.axis.interpolate(d+.85)
        angle = math.atan2(b.x-a.x, a.y-b.y)
        seen.add(ref)
        result.append([round(xy0[0]*100), round(xy0[1]*100), round(angle*1000), kind])
    return result


def pack(walks, flights):
    grouped = defaultdict(list)
    seen = set()
    for w in walks:
        kind, _, _, points = w.source
        width = safe_widths(w.points, w.widths)
        variable = bool(w.measured) or np.ptp(width) > .001
        adjusted = variable or w.levels is not None
        cm = np.rint(w.points.ravel()*100).astype(int).tolist() if adjusted else None
        widths = np.rint(width*100).astype(int).tolist() if variable else None
        levels = None if w.levels is None else np.rint(w.levels*100).astype(int).tolist()
        grouped[w.tile].append([w.index, kind, fingerprint(points), paving(w.tags),
                                round(np.median(width)*100), cm, widths, levels,
                                handrail(w.tags), gates(w, seen)])
    for stair in flights:
        if stair.levels:
            index, kind, x, z, u, v = stair.data[:6]
            grouped[stair.key].append([index, kind, x, z, u, v, stair.levels])
    print('barriers', len(seen), flush=True)
    return {k: base64.b64encode(zlib.compress(encode(rows).encode(), 9)).decode()
            for k, rows in sorted(grouped.items())}


def encode(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def write(tiles, roads):
    text = ('// Generated by scripts/geo/walk_survey.py. Métropole de Lyon / CRAIG, OSM contributors.\n'
            'export const roads = '+encode(roads)+'\n'
            'export default '+json.dumps(tiles, separators=(',\n', ':'))+'\n')
    (ROOT/'src/map/walk-survey.js').write_text(text, encoding='utf8')
    print('road refinements', sum(map(len, roads.values())), 'bytes', len(text.encode()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspect', type=int)
    args = parser.parse_args()
    ground = np.load(GEO/'ground-2m.npy', mmap_mode='r')
    paths, rough = mapped()
    walks = list(candidates(paths, ground, args.inspect))
    print('surface', Counter(paving(w.tags) for w in walks), 'steep',
          Counter(paving(w.tags) for w in walks if w.steep), flush=True)
    edges = Boundaries()
    for walk in walks:
        if walk.axis.length < 6:
            continue
        walk.edges = fit(walk, edges.nearby(walk.axis))
    del edges
    flights = list(stairs(ground, args.inspect))
    print('fit', sum(w.measured > 0 for w in walks), 'stairs', len(flights), flush=True)
    measure(walks, flights, ground)
    stitch(walks)
    print('profiles', sum(w.levels is not None for w in walks),
          'stairs', sum(w.levels is not None for w in flights))
    if args.inspect is not None:
        for w in walks:
            print(w.index, w.tags.get('name'), w.measured,
                  np.round(np.column_stack((w.points, w.widths)), 2).tolist(),
                  None if w.levels is None else w.levels.round(2).tolist())
        for stair in flights:
            print(stair.key, stair.data[0], stair.levels)
    else:
        write(pack(walks, flights), road_materials(rough))


if __name__ == '__main__':
    main()
