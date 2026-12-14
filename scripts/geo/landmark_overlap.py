"""Reconcile the ordinary city meshes and the dedicated landmark meshes.

Run after landmark_extra.py, also after replacing models.js or municipal.js.
Reads the bundled geometry and the two public CityGML files for structures
outside the building inventory. No network, orthophoto or LiDAR cache needed.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess

from facade_common import CITYGML, ROOT
from landmark_extra import mesh, nearby, spatial_index, tile
from landmark_scan import footprint, models
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import shapely as geo


MAP = ROOT / 'src/map'
OUTPUT = MAP / 'landmark-cuts.js'
# These keys identify source models only, never the ordinary city objects
# to delete. IDs of the three older dedicated bridge maquettes are distinct
# from building IDs. The Bartholdi fountain (3) owns no building geometry.
STRUCTURES = {-63: '63_TOUR_METALLIQUE', -9: '09_PASSERELLE_4_VENTS'}
BRIDGES = {-9, 60, 61, 68}


def sources():
    dedicated = models()
    names = json.loads(Path(__file__).with_name('landmark-names.json').read_text('utf8'))
    sites = {int(i) for i in names}
    if sites != dedicated.keys() - {3, 60, 61, 68}:
        raise ValueError('Update landmark-names.json and the structure inventory')
    del dedicated[3]
    for key, name in STRUCTURES.items():
        xyz, indices = mesh(CITYGML / 'LYON_5EME_2018' / (name+'.gml'))
        dedicated[key] = (np.asarray(xyz).reshape(-1, 3)*.1, np.asarray(indices).reshape(-1, 3))
    return dedicated


def components(vertices, faces):
    """Partition triangles without assuming the vertices are contiguous."""
    i, j = faces.ravel(), np.roll(faces, 1, axis=1).ravel()
    graph = coo_matrix((np.ones(len(i)), (i, j)), shape=(len(vertices),)*2)
    _, groups = connected_components(graph, directed=False)
    labels = groups[faces[:, 0]]
    for tag in np.unique(labels):
        yield np.flatnonzero(labels == tag)


def high_surfaces(source, indices):
    """Top of the dedicated model at X,Z, via barycentric interpolation."""
    origin, b, c = source[indices].transpose(1, 0, 2)
    u, v = b-origin, c-origin
    det = u[:, 0]*v[:, 2]-u[:, 2]*v[:, 0]
    valid = np.abs(det) > .0001
    origin, u, v, det = origin[valid], u[valid], v[valid], det[valid]

    def at(x, z):
        x, z = x-origin[:, 0], z-origin[:, 2]
        s = (x*v[:, 2]-z*v[:, 0])/det
        t = (z*u[:, 0]-x*u[:, 2])/det
        y = origin[:, 1]+s*u[:, 1]+t*v[:, 1]
        return y[(s >= 0) & (t >= 0) & (s+t <= 1)].max(initial=0)

    return at


def continue_wings(v, f, keep, replacement):
    # A gallery can sit above a lower terrace which belongs to the detailed
    # model. Complete its roof across the terrace, not merely up to the
    # terrace outline. Grow only along actual shared edges of the annex.
    height = high_surfaces(*replacement)
    triangles = v[f]
    y = triangles[:, :, 1]
    normal = np.cross(triangles[:, 1]-triangles[:, 0], triangles[:, 2]-triangles[:, 0])
    roofs = (np.abs(normal[:, 1]) > .7*np.hypot(normal[:, 0], normal[:, 2])) & (y.min(1) > y.min()+1)
    edges = defaultdict(list)
    for i, (a, b, c) in enumerate(f):
        for u, w in [(a, b), (b, c), (c, a)]:
            edges[min(u, w), max(u, w)].append(i)
    neighbours = defaultdict(set)
    for ids in edges.values():
        for i in ids:
            neighbours[i].update(ids)

    def exposed_roof(triangle):
        samples = triangle*.55+triangle.mean(0)*.45
        return sum(height(x, z) < h-2 for x, h, z in samples) >= 2

    def exposed_wall(triangle):
        x, _, z = triangle.mean(0)
        above = max(height(x+a, z+b) for a, b in ((.33, 0), (-.33, 0), (0, .33), (0, -.33)))
        return above < triangle[:, 1].max()-2

    for candidates, visible in [(roofs, exposed_roof), (~roofs & (y.max(1) > y.min()+2), exposed_wall)]:
        frontier = list(np.flatnonzero(keep & roofs))
        visited = set(frontier)
        while frontier:
            for j in neighbours[frontier.pop()]:
                if j not in visited and candidates[j]:
                    visited.add(j)
                    if visible(triangles[j]):
                        keep[j] = True
                        frontier.append(j)


def shared_shell(vertices, faces, area, reference, replacement):
    """Keep annexes sharing a wall, floor or podium with the owner.

    An outer wing must survive a 30 cm registration tolerance and have a
    substantial interior after erosion. This rejects the narrow halo of a
    coarser roof, even if its cumulative area spans hundreds of m².
    """
    wings = [part for part in geo.get_parts(area.difference(reference.buffer(.30)))
             if part.buffer(-.75).area > 10]
    if not wings:
        return np.ones(len(faces), dtype=bool)
    outside = geo.union_all(wings).buffer(.05)
    # A wall seen from above is a line, not a triangle of area zero. Use
    # the length of the projected line, keeping both halves of the panel.
    projected = geo.convex_hull(geo.polygons(vertices[faces][:, :, [0, 2]]))
    exposed = geo.intersection(projected, outside)
    sizes = geo.area(projected)
    keep = np.where(sizes > .015, geo.area(exposed) > .05*sizes,
                    geo.length(exposed) > .05*geo.length(projected))
    heights = vertices[faces, 1]
    if np.ptp(heights) > 75:
        # A tower and its shopping centre may share the same closed shell.
        # Infer the podium ceiling from actual horizontal faces well outside
        # the tower. Keep its continuous roof under the dedicated high-rise.
        witness = geo.area(geo.intersection(projected, outside.buffer(-1))) > .05
        if not witness.any():
            raise ValueError('Missing podium witness')
        peak = heights[witness].max()
        if heights.max()-peak < 35:
            raise ValueError('Ambiguous tower/podium boundary')
        keep = heights.max(axis=1) <= peak+.2
    else:
        continue_wings(vertices, faces, keep, replacement)
    # Never leave a hole in the middle of a wing. Verify the roof itself,
    # not a floor polygon at the base that might cover a missing roof.
    roof = footprint(vertices, faces[keep & (heights.max(axis=1) > heights.min()+.4)])
    loss = outside.buffer(-1).difference(roof).area
    if loss > 1:
        raise ValueError(f'Exposed annex lost {loss:.2f} m² of roof')
    return ~keep


def identity(xyz, indices):
    h = 2166136261
    for values in (xyz, indices):
        for value in values:
            h = ((h ^ (value & 0xffffffff))*16777619) & 0xffffffff
    return h


def pack(xyz, indices, cut):
    signature = identity(xyz, indices)
    if cut.all():
        return [signature]
    # Half-open runs of triangle indices, not vertex indices.
    runs = np.flatnonzero(np.diff(np.r_[False, cut, False]))
    return [signature, runs.tolist()]


def ordinary():
    city = spatial_index('models.js')
    extra = spatial_index('municipal.js')
    for key in sorted(map(int, city.keys() | extra.keys())):
        rows = tile(city, key)
        addition = tile(extra, key)
        if addition:
            version, original, _, more = addition
            if version != 1 or original != len(rows):
                raise ValueError(f'Stale municipal packet {key}')
            rows.extend(more)
        for model, (bridge, xyz, indices, *_) in enumerate(rows):
            if indices:
                yield key, model, bool(bridge), xyz, indices


def masks(dedicated):
    keys = sorted(dedicated)
    areas = [footprint(*dedicated[key]) for key in keys]
    tree = geo.STRtree(areas)
    # Additional landmarks can include a copy of the annex in their own
    # geometry. Verify those legacy associations rather than layering two
    # independent replacement rules on top of one another in the renderer.
    data = (MAP/'landmark-extra.js').read_text('utf8')
    replaced = json.loads(re.search(r'export const replacedCity=(.*)', data)[1])
    expected = {(int(k), i) for k, ids in replaced.items() for i in ids}
    cuts = defaultdict(dict)
    detached = {}
    seen = Counter()
    stats = Counter()
    for key, model, bridge, xyz, indices in ordinary():
        stats['scanned'] += 1
        v = np.asarray(xyz).reshape(-1, 3)*.1
        xz = v[:, [0, 2]]
        nearby_ids = tree.query(geo.box(*xz.min(0), *xz.max(0)))
        if not len(nearby_ids):
            continue
        f = np.asarray(indices).reshape(-1, 3)
        cut = np.zeros(len(f), dtype=bool)
        owners = set()
        groups = list(components(v, f))
        for idx in groups:
            faces = f[idx]
            alt = v[faces, 1]
            area = footprint(v, faces)
            if area.area < .05:
                continue
            for j in nearby_ids:
                site = keys[j]
                if bridge != (site in BRIDGES):
                    continue
                y = dedicated[site][0][:, 1]
                if alt.min() > y.max()+.2 or alt.max() < y.min()-.2:
                    continue
                reference = areas[j]
                common = area.intersection(reference).area
                # The smaller of the two projections must actually be
                # inside the other. A party wall or cornice is not enough.
                if common < .75*min(area.area, reference.area):
                    continue
                if bridge:
                    if common < .75*area.area:
                        raise ValueError(f'Partial bridge {key}/{model}')
                    cut[idx] = True
                else:
                    cut[idx] |= shared_shell(v, faces, area, reference, dedicated[site])
                owners.add(site)
        if not cut.any():
            continue
        if not bridge and not cut.all():
            # A few ordinary records bundle geographically unrelated
            # buildings. Once the main feature has been replaced, an annex
            # can still be hundreds of metres away from the original owner.
            # Mirror the placement.js 100 m search window for these solids.
            col = round(key/1000)
            row = key-1000*col
            reach = geo.box(col*240-100, row*240-100, col*240+340, row*240+340)
            for n, idx in enumerate(groups):
                if cut[idx].any():
                    continue
                faces = f[idx]
                if not reach.covers(footprint(v, faces)):
                    detached[(key, model, n)] = (v, faces)
        if (key, model) in expected and cut.all():
            expected.remove((key, model))
        cuts[key][model] = pack(xyz, indices, cut)
        stats['full' if cut.all() else 'partial'] += 1
        stats['removed'] += int(cut.sum())
        seen.update(owners)
        print(f'{key}/{model} {int(cut.sum())}/{len(cut)} triangles -> {sorted(owners)}')
    if expected:
        raise ValueError(f'Changed supplementary ownership {sorted(expected)}')
    print('No ordinary CityGML counterpart:', sorted(set(keys)-seen.keys()))
    print(dict(stats))
    print('Detached ordinary components:', sorted(detached))
    return cuts, detached


def streets(sites):
    """Query the final, regraded road sections, including tapers."""
    bounds = [[*v[:, [0, 2]].min(0), *v[:, [0, 2]].max(0)] for v, _ in sites.values()]
    script = """
import {readFileSync} from 'node:fs'
import {nearbySegments} from './src/road.js'
const rows=JSON.parse(readFileSync(0,'utf8')).map(([x,z,X,Z])=>
  nearbySegments((x+X)/2,(z+Z)/2,Math.hypot(X-x,Z-z)/2+16).map(q=>
    [q.a.x,q.a.z,q.a.y,q.dx,q.dz,q.grade,q.len,q.a.half??q.width,q.b.half??q.width,
      q.tunnel?6.05:4.15]))
process.stdout.write(JSON.stringify(rows))
"""
    data = subprocess.run(['node', '--input-type=module', '-e', script], cwd=ROOT, check=True,
                          input=json.dumps(bounds).encode(), stdout=subprocess.PIPE)
    return dict(zip(sites, json.loads(data.stdout), strict=True))


def clearance(rows, base, top):
    """Footprint of the portion of the road prism crossing this height band.

    The bridge several metres above a wall and the tunnel below a gallery
    do not punch a hole through it. Keep the 28 cm in-game road margin.
    """
    polygons = []
    for x, z, y, dx, dz, grade, length, wa, wb, headroom in rows:
        start, end = -.28, length+.28
        if abs(grade) > 1e-8:
            t, u = sorted(((base-headroom-y)/grade, (top+.38-y)/grade))
            start, end = max(t, start), min(u, end)
        elif y+headroom < base or y-.38 > top:
            continue
        if end <= start or length <= 0:
            continue
        def corner(t, side):
            w = side*(wa+(wb-wa)*t/length+.28)
            return x+dx*t-dz*w, z+dz*t+dx*w
        polygons.append(geo.Polygon([corner(start, 1), corner(end, 1),
                                     corner(end, -1), corner(start, -1)]))
    return geo.union_all(polygons)


def blocks(dedicated, detached):
    """Physical footprints for the first 32 sites, before landmark-extra.

    Use lower faces first. The roof of a portico must not obstruct the
    passage under it. Ascending bands retain the raised volumes on piers.
    """
    result = defaultdict(list)
    sites = {k: model for k, model in sorted(dedicated.items()) if 0 < k < 1000 and k not in BRIDGES}
    sites.update(detached)
    roads = streets(sites)
    for site, (v, f) in sites.items():
        y = v[f, 1]
        low, top = float(y.min()), float(y.max())
        occupied = geo.Polygon()
        for level in range(5):
            selected = (y.max(axis=1) < low+4*(level+1)) & (y.max(axis=1) >= low+4*level)
            if not selected.any():
                continue
            area = footprint(v, f[selected])
            band = area.difference(occupied)
            occupied = geo.union_all([occupied, area], grid_size=.05)
            base = round(low+4*level-.45, 2)
            if band.area > 1:
                band = band.difference(clearance(roads[site], base, top))
            for part in geo.get_parts(band):
                if part.area < 1:
                    continue
                shape = geo.set_precision(part.simplify(.075), .1)
                for piece in geo.get_parts(shape):
                    if piece.area < 1:
                        continue
                    rings = [np.rint(np.asarray(r.coords)[:-1]*10).astype(int).ravel().tolist()
                             for r in [piece.exterior, *piece.interiors]]
                    for key in nearby(piece, 0):
                        result[key].append([rings, base, round(top, 1)])
        if occupied.area < .5*footprint(v, f).area:
            raise ValueError(f'Insufficient lower geometry at {site}')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Publish the table instead of checking it')
    args = parser.parse_args()
    inventory = sources()
    pairs, outliers = masks(inventory)
    solids = blocks(inventory, outliers)
    content = ('// scripts/geo/landmark_overlap.py --write. Métropole de Lyon, CityGML 2018.\n'
               'export default '+json.dumps(pairs, separators=(',', ':'))+'\n'
               'export const originalBlocks='+json.dumps(solids, separators=(',', ':'))+'\n')
    if args.write:
        OUTPUT.write_text(content, encoding='utf8', newline='\n')
    elif content != OUTPUT.read_text('utf8'):
        raise SystemExit('Stale src/map/landmark-cuts.js')
