"""Build the drivable 3D road network from OSM ways and the LiDAR terrain.

OSM ways are stitched into long axes, their corners rounded, and a height
profile is solved for every 2 m station: ground stations follow the terrain
model, bridges and tunnels are splined between their anchors, and all axes
meeting at a junction share one altitude.

Outputs: public/lyon/roads.js (game data) and WORK/roads.pkl (later stages).
"""
import math
import pickle
import time
from collections import defaultdict

from common import ROOT, WORK, X0, X1, Z0, Z1, Raster, pack

import numpy as np
from scipy import sparse
from scipy.ndimage import median_filter
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from shapely.geometry import LineString, box

STEP = 2.0
CLASSES = {'motorway': 0, 'trunk': 1, 'primary': 2, 'secondary': 3, 'tertiary': 4, 'unclassified': 5,
           'residential': 5, 'living_street': 6}
LANE_WIDTH = [3.5, 3.5, 3.2, 3.2, 3.0, 3.0, 2.9]
ONEWAY_LANES = [2, 2, 2, 1, 1, 1, 1]
SPEED = [90, 70, 50, 50, 50, 30, 20]


def integer(text, default=None):
    try:
        return int(float(str(text).split(';')[0].replace(',', '.')))
    except (TypeError, ValueError):
        return default


def describe(tags):
    """Driving attributes of one OSM way, relative to its own direction."""
    hw = tags['highway']
    link = hw.endswith('_link')
    cls = CLASSES[hw[:-5] if link else hw]
    roundabout = tags.get('junction') in ('roundabout', 'circular')
    one = tags.get('oneway')
    oneway = 1 if one in ('yes', '1', 'true') else -1 if one in ('-1', 'reverse') else 0
    if one is None and (hw in ('motorway', 'motorway_link') or roundabout):
        oneway = 1
    lanes = integer(tags.get('lanes'))
    if lanes is not None and lanes < 1:
        lanes = None
    if oneway:
        forward = min(5, lanes or (1 if link or roundabout else ONEWAY_LANES[cls]))
        backward = 0
    else:
        total = min(6, max(2, lanes or 2))
        forward = integer(tags.get('lanes:forward'), (total + 1) // 2)
        forward = max(1, min(total - 1, forward))
        backward = total - forward
    lane = LANE_WIDTH[cls]
    half = (forward + backward) * lane / 2 + (0.6 if cls < 2 else 0.25)
    width = integer(tags.get('width'))
    if width and 4 <= width <= 30 and abs(width / 2 - half) < 3:
        half = width / 2
    half = max(half, 2.7 if oneway else 3.1)
    bridge = tags.get('bridge') not in (None, 'no')
    tunnel = tags.get('tunnel') in ('yes', 'culvert', 'avalanche_protector') or tags.get('covered') == 'yes'
    passage = tags.get('tunnel') == 'building_passage'
    structure = 1 if bridge else 2 if tunnel else 0
    speed = integer(tags.get('maxspeed'), SPEED[cls])
    name = tags.get('name') or tags.get('ref') or ''
    if tags.get('ref') and cls < 2 and tags.get('name'):
        name = tags['ref'].split(';')[0] + ' · ' + tags['name']
    # Named structures make better street plates than a motorway reference.
    special = tags.get('tunnel:name') or tags.get('bridge:name')
    if special and (cls < 3 or not tags.get('name')):
        name = special
    return dict(cls=cls, link=link, roundabout=roundabout, oneway=oneway, forward=forward, backward=backward,
                half=round(half, 1), structure=structure, passage=passage, speed=max(10, min(130, speed)),
                name=name, lit=tags.get('lit') in ('yes', '24/7'), layer=integer(tags.get('layer'), 0))


def load_ways():
    data = pickle.load(open(WORK / 'osm.pkl', 'rb'))
    area = box(X0 + 6, Z0 + 6, X1 - 6, Z1 - 6)
    ways = []
    fresh = -1
    for line in data['lines']:
        if line['layer'] != 'road':
            continue
        tags = line['tags']
        if tags.get('access') == 'private' or tags.get('motor_vehicle') == 'private' or tags.get('area') == 'yes':
            continue
        xz = line['xz']
        nodes = line['nodes']
        keep = np.ones(len(xz), bool)
        keep[1:] = np.hypot(*(xz[1:] - xz[:-1]).T) > 0.05
        xz, nodes = xz[keep], [n for n, k in zip(nodes, keep) if k]
        if len(xz) < 2:
            continue
        inside = (xz[:, 0] > X0 + 6) & (xz[:, 0] < X1 - 6) & (xz[:, 1] > Z0 + 6) & (xz[:, 1] < Z1 - 6)
        if not inside.any():
            continue
        info = describe(tags)
        if info['oneway'] < 0:
            xz, nodes, info['oneway'] = xz[::-1], nodes[::-1], 1
        if inside.all():
            pieces = [(xz, nodes)]
        else:
            # Cut at the border of the playable area; cut ends get private node ids.
            pieces = []
            run = []
            for i in range(len(xz)):
                if inside[i]:
                    if not run and i > 0:
                        cut = LineString([xz[i - 1], xz[i]]).intersection(area.exterior)
                        if not cut.is_empty:
                            p = cut.geoms[0] if hasattr(cut, 'geoms') else cut
                            run.append((np.array([p.x, p.y]), fresh))
                            fresh -= 1
                    run.append((xz[i], nodes[i]))
                elif run:
                    cut = LineString([xz[i - 1], xz[i]]).intersection(area.exterior)
                    if not cut.is_empty:
                        p = cut.geoms[0] if hasattr(cut, 'geoms') else cut
                        run.append((np.array([p.x, p.y]), fresh))
                        fresh -= 1
                    pieces.append(run)
                    run = []
            if run:
                pieces.append(run)
            pieces = [(np.array([p for p, _ in run]), [n for _, n in run]) for run in pieces if len(run) > 1]
        for pxz, pnodes in pieces:
            length = float(np.hypot(*np.diff(pxz, axis=0).T).sum())
            if length < 1:
                continue
            ways.append(dict(id=line['id'], xz=np.asarray(pxz, float), nodes=list(pnodes), length=length, **info))
    return ways, data


def heading(xz, end):
    """Unit vector leaving the given end of the way, measured a few metres in."""
    pts = xz if end == 0 else xz[::-1]
    travelled = 0
    for i in range(1, len(pts)):
        travelled += math.hypot(*(pts[i] - pts[i - 1]))
        if travelled > 6:
            break
    d = pts[i] - pts[0]
    return d / (np.hypot(*d) or 1)


def stitch(ways):
    ends = defaultdict(list)
    for index, way in enumerate(ways):
        ends[way['nodes'][0]].append((index, 0))
        ends[way['nodes'][-1]].append((index, 1))
    candidates = []
    for node, items in ends.items():
        if len(items) < 2:
            continue
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (a, ea), (b, eb) = items[i], items[j]
                wa, wb = ways[a], ways[b]
                if a == b and not wa['roundabout'] and wa['length'] < 60:
                    continue
                cos = float(np.dot(heading(wa['xz'], ea), heading(wb['xz'], eb)))
                deflection = math.degrees(math.acos(max(-1, min(1, -cos))))
                ring = wa['roundabout'] and wb['roundabout']
                if deflection > (80 if ring else 46):
                    continue
                if wa['oneway'] and wb['oneway'] and ea == eb:
                    continue
                score = deflection
                if ring:
                    score -= 60
                else:
                    if wa['roundabout'] != wb['roundabout']:
                        continue
                    if wa['name'] != wb['name']:
                        score += 26 if wa['name'] and wb['name'] else 16
                    score += 9 * abs(wa['cls'] - wb['cls']) + (18 if wa['link'] != wb['link'] else 0)
                    score += 10 if bool(wa['oneway']) != bool(wb['oneway']) else 0
                    if score > 58:
                        continue
                candidates.append((score, a, ea, b, eb))
    candidates.sort()
    partner = {}
    for _, a, ea, b, eb in candidates:
        if (a, ea) in partner or (b, eb) in partner:
            continue
        partner[(a, ea)] = (b, eb)
        partner[(b, eb)] = (a, ea)
    used = set()
    chains = []

    def walk(start, end):
        """Follow partners from the given end; returns [(way, reversed)] and loop flag."""
        chain = []
        way, exit_end = start, end
        while True:
            used.add(way)
            chain.append((way, exit_end == 0))
            nxt = partner.get((way, exit_end))
            if nxt is None:
                return chain, False
            way, entry = nxt
            if way == start:
                return chain, True
            if way in used:
                return chain, False
            exit_end = 1 - entry
    for index in range(len(ways)):
        if index in used:
            continue
        if (index, 0) in partner and (index, 1) in partner:
            continue
        if (index, 0) in partner:
            # Free end is 1: begin there and travel towards end 0.
            chain, _ = walk(index, 0)
        else:
            chain, _ = walk(index, 1)
        chains.append((chain, False))
    for index in range(len(ways)):
        if index not in used:
            chain, loop = walk(index, 1)
            chains.append((chain, loop))
    return chains


def rounded(xz, radius, loop):
    """Round every corner with a quadratic curve, then sample every STEP metres."""
    n = len(xz)
    pts = []
    if loop:
        xz = xz[:-1] if np.allclose(xz[0], xz[-1]) else xz
        n = len(xz)
    for i in range(n):
        p = xz[i]
        if not loop and (i == 0 or i == n - 1):
            pts.append(p)
            continue
        prev, nxt = xz[(i - 1) % n], xz[(i + 1) % n]
        da, db = np.hypot(*(p - prev)), np.hypot(*(nxt - p))
        va, vb = (p - prev) / da, (nxt - p) / db
        turn = abs(math.atan2(va[0] * vb[1] - va[1] * vb[0], float(np.dot(va, vb))))
        if turn < 0.02:
            pts.append(p)
            continue
        r = min(radius, da * 0.46, db * 0.46)
        a = p - va * r
        b = p + vb * r
        steps = max(2, int(math.ceil(turn / 0.12)))
        for j in range(steps + 1):
            t = j / steps
            pts.append((1 - t) ** 2 * a + 2 * (1 - t) * t * p + t * t * b)
    pts = np.array(pts)
    if loop:
        pts = np.vstack([pts, pts[:1]])
    seg = np.hypot(*np.diff(pts, axis=0).T)
    keep = np.r_[True, seg > 1e-6]
    pts = pts[keep]
    cum = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    total = cum[-1]
    count = max(2, int(round(total / STEP)) + 1)
    s = np.linspace(0, total, count)
    return np.stack([np.interp(s, cum, pts[:, 0]), np.interp(s, cum, pts[:, 1])], axis=1), s, pts, cum


def build_axes(ways, chains):
    axes = []
    for chain, loop in chains:
        forward = sum(ways[w]['length'] * (-1 if rev else 1) for w, rev in chain if ways[w]['oneway'])
        if forward < 0:
            chain = [(w, not rev) for w, rev in reversed(chain)]
        xz, nodes, owner = [], [], []
        sections = []
        for way_index, rev in chain:
            way = ways[way_index]
            wxz = way['xz'][::-1] if rev else way['xz']
            wnodes = way['nodes'][::-1] if rev else way['nodes']
            direction = 0 if not way['oneway'] else (2 if rev else 1)
            lf, lb = (way['backward'], way['forward']) if rev else (way['forward'], way['backward'])
            section = dict(name=way['name'], cls=way['cls'], link=way['link'], roundabout=way['roundabout'],
                           direction=direction, lf=lf, lb=lb, half=way['half'], structure=way['structure'],
                           passage=way['passage'], speed=way['speed'], lit=way['lit'], layer=way['layer'])
            start = 1 if xz else 0
            if sections and all(sections[-1][k] == section[k] for k in section):
                index = len(sections) - 1
            else:
                sections.append(section)
                index = len(sections) - 1
            for k in range(start, len(wxz)):
                xz.append(wxz[k])
                nodes.append(wnodes[k])
                owner.append(index)
        xz = np.array(xz)
        length = float(np.hypot(*np.diff(xz, axis=0).T).sum())
        if length < 4:
            continue
        cls = min(s['cls'] for s in sections)
        radius = 45 if cls < 2 else 14 if cls < 5 else 9
        stations, s, dense, cum = rounded(xz, radius, loop)
        # Station of every OSM node and section of every station.
        tree = cKDTree(stations)
        _, node_station = tree.query(xz)
        node_station = np.asarray(node_station)
        if not loop:
            node_station[0], node_station[-1] = 0, len(stations) - 1
            node_station = np.maximum.accumulate(node_station)
        owner = np.array(owner)
        station_section = np.zeros(len(stations), np.int32)
        if len(sections) > 1:
            change = np.nonzero(np.diff(owner))[0]          # last vertex of each section
            bounds = [0] + [int(node_station[i]) for i in change] + [len(stations)]
            for k in range(len(sections)):
                station_section[bounds[k]:max(bounds[k] + 1, bounds[k + 1])] = k
            station_section = np.maximum.accumulate(station_section)
        axes.append(dict(xz=stations, s=s, loop=loop, sections=sections, station_section=station_section,
                         nodes=nodes, node_station=node_station, length=float(s[-1])))
    return axes


def solve_heights(axes, mnt):
    """One sparse least-squares problem over every station of the network."""
    offsets = np.cumsum([0] + [len(a['xz']) for a in axes])
    total = offsets[-1]
    xz = np.vstack([a['xz'] for a in axes])
    half = np.concatenate([np.array([s['half'] for s in a['sections']])[a['station_section']] for a in axes])
    structure = np.concatenate([np.array([s['structure'] for s in a['sections']])[a['station_section']] for a in axes])
    # Across-road median removes kerbs, medians and parked noise in the model.
    samples = []
    for a in axes:
        p = a['xz']
        d = np.gradient(p, axis=0)
        d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
        normal = np.stack([-d[:, 1], d[:, 0]], axis=1)
        h = np.array([s['half'] for s in a['sections']])[a['station_section']] * 0.45
        rows = [mnt.sample(p[:, 0] + normal[:, 0] * h * k, p[:, 1] + normal[:, 1] * h * k) for k in (-1, 0, 1)]
        raw = np.nanmedian(np.array(rows), axis=0)
        if np.isnan(raw).any():
            good = ~np.isnan(raw)
            raw = np.interp(np.arange(len(raw)), np.nonzero(good)[0], raw[good]) if good.any() else np.full(len(raw), 170.0)
        samples.append(median_filter(raw, size=7, mode='nearest'))
    raw = np.concatenate(samples)

    # Ground stations below a bridge of another axis read the deck fill: drop them.
    weight = np.where(structure == 0, 1.0, 1e-7)
    bridge = np.nonzero(structure == 1)[0]
    if len(bridge):
        tree = cKDTree(xz[bridge])
        ground = np.nonzero(structure == 0)[0]
        dist, _ = tree.query(xz[ground], distance_upper_bound=16)
        near = ground[dist < 9]
        weight[near] = 1e-7

    # Merge the stations that sit on the same OSM node.
    parent = np.arange(total)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    at_node = defaultdict(list)
    for index, a in enumerate(axes):
        for node, station in zip(a['nodes'], a['node_station']):
            at_node[node].append(offsets[index] + int(station))
    junctions = 0
    for node, items in at_node.items():
        if len(items) > 1:
            junctions += 1
            root = find(items[0])
            for other in items[1:]:
                parent[find(other)] = root
    for index, a in enumerate(axes):
        if a['loop']:
            parent[find(offsets[index + 1] - 1)] = find(offsets[index])
    roots = np.array([find(i) for i in range(total)])
    unique, variable = np.unique(roots, return_inverse=True)
    n = len(unique)

    rows, cols, vals = [], [], []
    rhs = np.zeros(n)

    def add_terms(indices, coefficients, w):
        """Add w * (sum c_k z_k)^2 to the normal equations."""
        k = indices.shape[1]
        for i in range(k):
            for j in range(k):
                rows.append(indices[:, i])
                cols.append(indices[:, j])
                vals.append(w * coefficients[i] * coefficients[j])
    beta = 40.0
    pair_list, limit_list = [], []
    for index, a in enumerate(axes):
        ids = variable[offsets[index]:offsets[index + 1]]
        m = len(ids)
        cls = np.array([s['cls'] for s in a['sections']])[a['station_section']]
        if m >= 2:
            pair_list.append(np.stack([ids[:-1], ids[1:]], axis=1))
            limit_list.append(np.where(cls[1:] < 2, 0.10, np.where(cls[1:] < 4, 0.16, 0.27)))
        if m >= 3:
            triples = np.stack([ids[:-2], ids[1:-1], ids[2:]], axis=1)
            add_terms(triples, (1.0, -2.0, 1.0), np.full(m - 2, beta))
        if a['loop'] and m >= 4:
            wrap = np.array([[ids[-2], ids[0], ids[1]]])
            add_terms(wrap, (1.0, -2.0, 1.0), np.full(1, beta))
    pairs = np.concatenate(pair_list)
    limits = np.concatenate(limit_list)
    link_first = np.concatenate([np.arange(offsets[i], offsets[i + 1] - 1) for i in range(len(axes))])
    alpha = np.full(len(pairs), 1.5)
    base = (np.concatenate(vals), np.concatenate(rows), np.concatenate(cols))
    diagonal = np.arange(n)
    # Where the profile exceeds a plausible road grade (cliffs, retaining walls,
    # model artefacts, misplaced ways) the terrain samples are released over a
    # widening span so the spline turns the step into a ramp.
    for iteration in range(10):
        v = np.concatenate([base[0], np.bincount(variable, weights=weight, minlength=n), alpha, -alpha, -alpha, alpha])
        r = np.concatenate([base[1], diagonal, pairs[:, 0], pairs[:, 0], pairs[:, 1], pairs[:, 1]])
        c = np.concatenate([base[2], diagonal, pairs[:, 0], pairs[:, 1], pairs[:, 0], pairs[:, 1]])
        matrix = sparse.coo_matrix((v, (r, c)), shape=(n, n)).tocsc()
        solution = spsolve(matrix, np.bincount(variable, weights=weight * raw, minlength=n))
        grade = np.abs(solution[pairs[:, 0]] - solution[pairs[:, 1]]) / STEP
        steep = grade > limits
        print(f'  pass {iteration}: {int(steep.sum())} links over the grade limit, worst {grade.max():.2f}', flush=True)
        if steep.sum() < 25:
            break
        radius = 3 + iteration
        first = link_first[steep]
        zone = np.zeros(total, bool)
        for shift in range(-radius, radius + 2):
            zone[np.clip(first + shift, 0, total - 1)] = True
        weight[zone] = np.maximum(weight[zone] * 0.15, 1e-4)
    z = solution[variable]
    print(f'heights: {total} stations, {n} unknowns, {junctions} junction nodes')
    for index, a in enumerate(axes):
        a['y'] = z[offsets[index]:offsets[index + 1]]
        a['raw'] = raw[offsets[index]:offsets[index + 1]]
    return at_node, offsets


def simplify(points, forced, tolerance_xy=0.12, tolerance_y=0.07):
    """Douglas-Peucker on (x, z, y) with separate horizontal and vertical tolerances."""
    scale = np.array([1 / tolerance_xy, 1 / tolerance_xy, 1 / tolerance_y])
    p = points * scale
    keep = np.zeros(len(p), bool)
    keep[0] = keep[-1] = True
    keep[forced] = True
    stack = []
    anchors = np.nonzero(keep)[0]
    for a, b in zip(anchors[:-1], anchors[1:]):
        stack.append((a, b))
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        seg = p[b] - p[a]
        length = float(np.dot(seg, seg))
        rel = p[a + 1:b] - p[a]
        if length < 1e-12:
            dist = np.einsum('ij,ij->i', rel, rel)
        else:
            t = np.clip(rel @ seg / length, 0, 1)
            diff = rel - t[:, None] * seg
            dist = np.einsum('ij,ij->i', diff, diff)
        i = int(np.argmax(dist))
        if dist[i] > 1:
            mid = a + 1 + i
            keep[mid] = True
            stack.append((a, mid))
            stack.append((mid, b))
    return np.nonzero(keep)[0]


def main():
    started = time.time()
    ways, data = load_ways()
    print(len(ways), 'ways', round(sum(w['length'] for w in ways) / 1000), 'km')
    chains = stitch(ways)
    axes = build_axes(ways, chains)
    axes.sort(key=lambda a: (min(s['cls'] for s in a['sections']), -a['length']))
    print(len(axes), 'axes', sum(a['loop'] for a in axes), 'loops', f'{time.time() - started:.0f} s')
    mnt = Raster('mnt_1m.tif')
    at_node, offsets = solve_heights(axes, mnt)
    print(f'solved in {time.time() - started:.0f} s')

    names = ['']
    name_index = {'': 0}
    out = defaultdict(list)
    point_total = 0
    for a in axes:
        sec = a['station_section']
        forced = np.nonzero(np.diff(sec))[0] + 1
        pts = np.column_stack([a['xz'], a['y']])
        keep = simplify(pts, forced)
        a['keep'] = keep
        out['axis_points'].append(len(keep))
        out['axis_sections'].append(len(a['sections']))
        out['axis_loop'].append(1 if a['loop'] else 0)
        cm = np.round(pts[keep] * 100).astype(np.int64)
        delta = np.diff(cm, axis=0, prepend=np.zeros((1, 3), np.int64))
        out['px'].append(delta[:, 0])
        out['pz'].append(delta[:, 1])
        out['py'].append(delta[:, 2])
        starts = np.r_[0, forced]
        for k, section in enumerate(a['sections']):
            first = int(np.searchsorted(keep, starts[k] if k < len(starts) else len(sec) - 1))
            if section['name'] not in name_index:
                name_index[section['name']] = len(names)
                names.append(section['name'])
            out['sec_point'].append(first)
            out['sec_name'].append(name_index[section['name']])
            out['sec_class'].append(section['cls'])
            out['sec_lf'].append(section['lf'] if section['direction'] != 2 else 0)
            out['sec_lb'].append(section['lb'] if section['direction'] != 1 else 0)
            out['sec_half'].append(int(round(section['half'] * 10)))
            flags = section['structure'] | (4 if section['roundabout'] else 0) | (8 if section['link'] else 0) \
                | (16 if section['lit'] else 0) | (32 if section['passage'] else 0)
            out['sec_flags'].append(flags)
            out['sec_speed'].append(section['speed'])
        point_total += len(keep)
    arrays = {
        'axis_points': np.array(out['axis_points'], np.uint32),
        'axis_sections': np.array(out['axis_sections'], np.uint16),
        'axis_loop': np.array(out['axis_loop'], np.uint8),
        'px': np.concatenate(out['px']).astype(np.int32),
        'pz': np.concatenate(out['pz']).astype(np.int32),
        'py': np.concatenate(out['py']).astype(np.int32),
        'sec_point': np.array(out['sec_point'], np.uint32),
        'sec_name': np.array(out['sec_name'], np.uint16),
        'sec_class': np.array(out['sec_class'], np.uint8),
        'sec_lf': np.array(out['sec_lf'], np.uint8),
        'sec_lb': np.array(out['sec_lb'], np.uint8),
        'sec_half': np.array(out['sec_half'], np.uint8),
        'sec_flags': np.array(out['sec_flags'], np.uint8),
        'sec_speed': np.array(out['sec_speed'], np.uint8),
        'names': '\n'.join(names)
    }
    # The network is needed synchronously by the simulation and its tests: ship it as a module.
    import base64
    text = 'export default "' + base64.b64encode(pack(arrays)).decode('ascii') + '"\n'
    (ROOT / 'src' / 'map').mkdir(exist_ok=True)
    (ROOT / 'src' / 'map' / 'roads.js').write_text(text, encoding='ascii')
    size = len(text)
    stations = sum(len(a['xz']) for a in axes)
    print(f'{point_total} control points for {stations} stations, {len(names)} names, src/map/roads.js {size >> 10} KB')

    # Node -> (axis, station) lookup lets the furniture stage place signals and crossings.
    node_at = {}
    for index, a in enumerate(axes):
        for node, station in zip(a['nodes'], a['node_station']):
            node_at.setdefault(node, []).append((index, int(station)))
    slim = [dict(xz=a['xz'], y=a['y'], raw=a['raw'], loop=a['loop'], sections=a['sections'],
                 station_section=a['station_section']) for a in axes]
    pickle.dump(dict(axes=slim, node_at=node_at), open(WORK / 'roads.pkl', 'wb'), protocol=pickle.HIGHEST_PROTOCOL)

    # Report: steepest spots and largest departures from the terrain on open ground.
    worst = []
    for index, a in enumerate(axes):
        grade = np.abs(np.diff(a['y'])) / STEP
        structure = np.array([s['structure'] for s in a['sections']])[a['station_section']]
        gap = np.where(structure == 0, np.abs(a['y'] - a['raw']), 0)
        worst.append((float(grade.max()), float(gap.max()), index))
    for label, key in (('grade', 0), ('gap', 1)):
        top = sorted(worst, key=lambda w: -w[key])[:6]
        print(label, [(round(w[key], 2), axes[w[2]]['sections'][0]['name'], tuple(np.round(axes[w[2]]['xz'][0]).astype(int))) for w in top])
    grades = np.concatenate([np.abs(np.diff(a['y'])) / STEP for a in axes])
    print('grade percentiles 50/90/99/99.9:', np.round(np.percentile(grades, [50, 90, 99, 99.9]), 3))
    print(f'done in {time.time() - started:.0f} s')


if __name__ == '__main__':
    main()
