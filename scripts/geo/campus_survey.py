"""Offline inspection of the La Doua buildings in game coordinates.

Run from repository root with the usual orthophoto and roof survey dependencies.
Only measured numbers and procedural geometry are shipped. This writes local
diagnostic plates for cross-checking the silhouettes, bays and floor heights.

Sources: OpenStreetMap building outlines, Grand Lyon CityGML 2018, CRAIG/Grand
Lyon 2023 LiDAR (25 cm grids), orthophoto and photomesh under Licence Ouverte.

The 2018 survey predates the new INL laboratory, and the 2023 crane
over the I-Factory construction site must not drive the roof elevation.
Architectural references for these sites:
https://inl.cnrs.fr/nouveau-batiment-inl-sur-le-campus-de-la-doua/
https://www.z-architecture.fr/projets/i-factory-fabrique-de-l-innovation-z-architecture-campus-lyontech-villeurbanne/
https://www.solutions-vicat.fr/realisation/I-Factory

To compare the rendered roof surfaces against the same LiDAR sample:
python scripts/geo/doua_survey.py --tag campus-detail --update
python scripts/geo/campus_survey.py --compare campus-detail
"""
from pathlib import Path
import argparse
import os
import sys
import pickle
from collections import Counter

sys.path.append(str(Path(__file__).resolve().parents[1]))
from roof_source import Patch, block, footprint_key, source, cv, np
from facade_common import WORK
from mesh_tiles import MeshCity
from mesh_rectify import fragments

CACHE = Path(os.environ.get('LYON_CAMPUS', 'F:/lyon-work/campus'))
# (Control origin in game metres, stable footprint keys).
SITES = {
    'bu': ((2842.7, -2707.9), [9233999, 11680678]),
    'cpe': ((2689.5, -2915.9), [5328431, 5868269, 10464066, 804112, 13747119, 12289624]),
    'inl': ((2669.3, -2838.4), [3959164, 4288098]),
    'factory': ((3141.7, -2627.1), [2657036]),
    'insa': ((3314.5, -2768.3), [15466073]),
    'rot': ((3145.3, -2894.35), [13237720, 7784243, 13131042]),
    'gaston': ((2988.3, -2742.5), [10085938]),
    'bassi': ((3128.8, -2737.7), [4314397]),
    'seguin': ((3272.1, -2731.5), [8014884]),
    'capelle': ((3677.9, -2855.5), [12798875]),
    'pagode': ((2661.7, -2943.6), [14041079]),
    'dome': ((2512.6, -2811.8), [10474620]),
    'haefely': ((2508.8, -2924.5), [8477581,8511841,15347525,16726751]),
    'graaff': ((2562.7, -2810.9), [12345011]),
    'atrium': ((2473, -2411.5), [9312102]),
    'condorcet': ((2608.4, -2388.5), [4900012]),
    'mendel': ((2821.2, -2580.9), [15063356,16105428,5593732,2139651]),
    'quai': ((2924.9, -2557.3), [7041534]),
    'double': ((2976.8, -2570.3), [6738982]),
    'galilee': ((3059.8, -2594.9), [13062305,305473,11715859]),
    'mde': ((3164.2, -2932.4), [4146518,7582190]),
    'chaufferie': ((3244.8, -2675.8), [13711444]),
    'halle': ((2991., -2636.), [170046466]),
}
M = np.array([[1., -.319], [.319, 1.]]) / np.hypot(1., .319)


def outline(src):
    result = {}
    for key in (c*1000+r for c in range(8,18) for r in range(-15,-9)):
        if key not in src:
            continue
        for height, _, _, rings, *_ in block(src, key)[3]:
            result[footprint_key(rings)] = np.array(rings[0]).reshape(-1, 2) / 10
    return result


def site_data(name, rings):
    start, keys = SITES[name]
    origin = np.array(start)
    if name == 'halle':
        # A canopy tagged building=roof is absent in the game's original
        # closed-building layer. The campus survey retains its OSM polygon.
        _, buildings = pickle.loads((CACHE/'survey/inventory.pkl').read_bytes())
        geom = next(p for p, osm_id, *_ in buildings if osm_id == keys[0])
        rings[keys[0]] = np.asarray(geom.geoms[0].exterior.coords[:-1])
    footprint = {k: (rings[k] - origin) @ M.T for k in keys}
    coords = np.concatenate(list(footprint.values()))
    limits = np.array([np.floor(coords.min(0) - 5), np.ceil(coords.max(0) + 5)])
    return origin, limits, footprint


def grid(view, limits, scale, rings):
    def px(x, z):
        return tuple(np.rint((np.array([x, z]) - limits[0]) * scale).astype(int))
    (l, t), (r, b) = limits.astype(int)
    for x in range(l, r):
        for z in range(t, b):
            if x % 10 == 0 and z % 10 == 0:
                cv.circle(view, px(x, z), 1, (20, 50, 255), -1)
        if x % 10 == 0:
            cv.putText(view, str(x), px(x, t+2), cv.FONT_HERSHEY_SIMPLEX, .34, (233, 255, 255))
    for z in range(t, b):
        if z % 10 == 0:
            cv.putText(view, str(z), px(l+1, z), cv.FONT_HERSHEY_SIMPLEX, .34, (233, 255, 255))
    for ring in rings.values():
        xy = np.array([px(*p) for p in ring], 'i')
        cv.polylines(view, [xy], True, (75, 235, 250), 1)
    return view


def plans(name, data, scale=10):
    origin, limits, rings = data
    (l, t), (r, b) = limits
    bounds = np.array([[l, t], [l, b], [r, b], [r, t]]) @ M + origin
    patch = Patch(bounds, .1, 1)
    dims = tuple(np.rint((limits[1] - limits[0]) * scale).astype(int))
    a = np.column_stack([M.T / (scale * patch.step), (bounds[0] - patch.start) / patch.step])
    def rotate(img):
        return cv.warpAffine(img, a, dims, flags=cv.WARP_INVERSE_MAP | cv.INTER_NEAREST)
    photo = rotate(patch.get())
    z = rotate(patch.get(lidar=True)).astype('f') * .01
    print(name, 'origin', origin.tolist(), 'grid', limits.tolist())
    for k, ring in rings.items():
        mask = np.zeros(z.shape, np.uint8)
        cv.fillPoly(mask, [np.rint((ring-limits[0]) * scale).astype('i')], 1)
        hits = np.round(z[(mask > 0) & (z > 169)] * 2) / 2
        print(k, ring.round(2).tolist(), 'roof', Counter(hits.tolist()).most_common(7))
    topo = cv.applyColorMap(np.clip((z-165)*7, 0, 255).astype('uint8'), cv.COLORMAP_TURBO)
    topo[z < 140] = 32
    atlas = np.hstack([grid(im, limits, scale, rings) for im in [photo, topo]])
    cv.imwrite(str(CACHE / (name + '-plan.png')), atlas)
    np.save(CACHE / (name + '-lidar.npy'), z)


def city2018(data, city):
    origin, limits, rings = data
    owner = city['owner']
    sites = {}
    local = (city['anchors'] - origin) @ M.T
    for i in np.flatnonzero(((local>=limits[0]) & (local<=limits[1])).all(axis=1)):
        sites.setdefault(owner[i], []).append(i)
    for id, indices in sites.items():
        poly = np.concatenate([city['rings'][i] for i in indices])
        floor = poly[:, 1]
        mark = (poly[:, [0, 2]] - origin) @ M.T
        print('2018', id, city['buildings'][id][0], 'rings', len(indices),
              'u,v', mark.min(0).round(2), mark.max(0).round(2), 'y', floor.min(), floor.max())


def mesh2023(name, data, city, scale=10):
    origin, limits, rings = data
    left, top = limits[0]
    width, length = limits[1] - limits[0]
    holes = []
    keys = list(city.candidates(origin + [left, top+length/2] @ M, M[0], width, 155, 218,
                                reach=length/2, holes=holes))
    print(name, len(keys), 'leaves, missing', len(holes), flush=True)
    if not keys:
        return
    # Four orthographic views. Project the closest visible survey triangles
    # onto a common, metric façade grid without flattening recesses or holes.
    for view, (axis, sign) in enumerate([(0, 1), (1, -1), (0, -1), (1, 1)]):
        size = width if axis == 0 else length
        start = limits[0 if sign > 0 else 1, axis]
        side = sign if axis == 0 else -sign
        w, h = round(size*scale), 34*scale
        pixels = np.zeros((w*h, 3), 'uint8')
        depth = np.full(w*h, -np.inf)
        for key in keys:
            for points, indices, uv, img in city.parts(key):
                pos = (points[:, [0, 2]] - origin) @ M.T
                proj = np.column_stack([(pos[:, axis]-start) * sign * scale,
                                        (198-points[:, 1])*scale, pos[:, 1-axis]*side])
                faces = proj[indices]
                lo, hi = faces.min(axis=1), faces.max(axis=1)
                visible = (lo[:, 0]<w)&(lo[:, 1]<h)&(hi[:, 0]>0)&(hi[:, 1]>0)
                visible &= lo[:, 2] < limits[1 if side > 0 else 0, 1-axis]*side
                visible &= hi[:, 2] > limits[0 if side > 0 else 1, 1-axis]*side
                if not visible.any():
                    continue
                tex = uv[indices[visible]] * img.shape[1::-1]
                for tri, px, d, u, v in fragments(faces[visible], w, h):
                    np.maximum.at(depth, px, d)
                    ok = depth[px] == d
                    a, b, c = tex[tri[ok]].transpose(1, 0, 2)
                    xy = a + (b-a)*u[ok, None] + (c-a)*v[ok, None]
                    x, y = np.clip(xy, 0, np.array(img.shape[1::-1])-1).astype(int).T
                    pixels[px[ok]] = img[y, x]
        view_id = name + '-' + 'SENW'[view]
        np.save(CACHE / (view_id + '-depth.npy'), (depth.reshape(h, w)*side).astype('f4'))
        cv.imwrite(str(CACHE / (view_id + '.png')), pixels.reshape(h, w, 3))


def compare(tag, names, buildings):
    """Pool the measured height residuals, keeping the 2023 work site separate."""
    import shapely as geo
    from doua_survey import study, sample, measures
    _, _, frame = study()
    laser, tops = measures(tag, frame, False)
    pooled, missing = [], 0

    def report(name, delta, absent):
        if not len(delta):
            print(name, 'no common sample')
            return
        p50, p90, p95 = np.percentile(delta, [50, 90, 95])
        print(f'{name:17s} shared={len(delta):6d} missing={absent:4d} '
              f'p50={p50:.3f} p90={p90:.3f} p95={p95:.3f} '
              f'within 2.5m={np.mean(delta <= 2.5):.2%}')

    for name in names:
        origin, _, rings = site_data(name, buildings)
        p = geo.union_all([geo.Polygon(points @ M + origin) for points in rings.values()])
        row, col = sample(frame, p, .8)
        a, b = laser[row, col], tops[row, col]
        delta = np.abs(a-b)[(a > 0) & (b > 0)]
        absent = int(((a > 0) & (b == 0)).sum())
        report(name, delta, absent)
        if name != 'factory':
            pooled.append(delta)
            missing += absent
    if pooled:
        report('excl. I-Factory', np.concatenate(pooled), missing)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mesh', action='store_true')
    parser.add_argument('--city', action='store_true')
    parser.add_argument('--compare', metavar='TAG', help='name of the rendered doua_survey section')
    parser.add_argument('--scale', type=int, default=10)
    parser.add_argument('sites', nargs='*')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    buildings = outline(source('tiles'))
    if args.compare:
        compare(args.compare, args.sites or SITES, buildings)
        sys.exit(0)
    old = pickle.loads((WORK / 'index' / 'VILLEURBANNE.pkl').read_bytes()) if args.city else None
    if old is not None:
        old['anchors'] = np.array([ring[0, [0, 2]] for ring in old['rings']])
    mesh = MeshCity(fetch=False) if args.mesh else None
    for name in args.sites or SITES:
        info = site_data(name, buildings)
        if old is not None:
            city2018(info, old)
        if mesh:
            mesh2023(name, info, mesh, scale=args.scale)
        else:
            plans(name, info, scale=args.scale)
