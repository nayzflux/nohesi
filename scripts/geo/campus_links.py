"""Rebuild small annexes, canopies and overhead links on LyonTech La Doua.

The source is the campus inventory in game metres. The dedicated buildings
and their collisions stay untouched. Run --plates for an offline comparison
of each OSM outline with the 2023 orthophoto, LiDAR and rendered skyline.
"""
import argparse
import csv
import json
from pathlib import Path

from doua_survey import OUT, study, measures, sample, Patch, np, cv, geo
from campus_survey import M, MeshCity, plans, mesh2023

DEST = Path(__file__).resolve().parents[2] / 'src/map/campus-links.js'
CACHE = OUT.parent / 'links'

# Object IDs are osmium area IDs, not row numbers from a changing report.
# The classification is manual. Roof heights, orientations and outlines
# come from the independent datasets in the same game projection.
TYPES = {
    'grignard': [170046126],
    'marquee': [2268997768],
    'jacquard': [16075235],
    'sapinEast': [170000940],
    'sapinWest': [170000266],
    'direction': [170080390],
    'ramp': [170045736],
    'deck': [170046962],
    'astree': [170045398],
    'rotunda': [170046698],
    'iut': [170135918],
    'glass': [170136022, 170135264, 815876678, 170136160, 170135524, 499344394],
    'cycles': [39777607, 170135084, 170045778],
    'bridge': [170079362, 170079882],
    'themis': [170046044, 170045592, 170046720, 170047050, 170045844, 170045716],
    'awning': [892447592, 170000034, 170001004, 815876692, 170046216, 170135266,
               170045614, 170000722, 170046024, 170000750, 170046702, 170000356,
               892447584, 932950456, 170046966, 170045456, 170047006, 170079742,
               892447590, 2710679912, 932950470, 170136416, 170080426, 892447602,
               170000792, 170135826, 170136054, 170081194, 170079140, 170136488,
               932950446, 170135458, 170135322, 1643342148, 170000840],
    'stair': [170081510, 170046934, 170046170, 170046210, 170046138, 170046706,
              170045600, 170045380, 170046164, 170046360, 170045928, 170046610],
    'tower': [170079132, 170000784, 170081720, 170000794],
    'service': [2113681142, 2699879674],
    'steps': [170081438],
    'landing': [170080964],
    'shelter': [170080352],
    'cabinet': [170045728],
    'upper': [170080702, 170080578, 170135560, 170081240, 170080926, 170079434,
              170081340, 170080722, 170079684, 170045624, 170080554, 170000790,
              170135572, 170135734, 170000494, 170001078, 170000092, 170000838,
              170080522],
    'fold': [170045714, 170046820, 170045578, 170046434, 170046994, 170046146, 170046948],
    'porch': [170080714, 170079342, 170081030, 170081612, 170081032],
    'kiosk': [170046734],
    'spiral': [170000690],
}

# Centre of the 2018 contour and of the 2023 survey coincide on the centre
# line of a driveable street. Use the adjacent verge on the east instead.
EAST_SHIFT = {170045778: 3.42}

# Rectified orthophoto and laser profiles at Ostermeyer show a short
# shelter between the two longer ones in each row. OSM only tags the
# outside pair and the west row is shifted about two metres. Negative
# numbers are local keys for the two missing middle units.
DUGOUTS = {
    170079890: (.95, 2.19, [(170079890, -2.04, 4.93),
                          (-170079890, 6.03, 2.93), (170080372, 12.06, 4.78)]),
    170080564: (-2.03, 1.76, [(170080564, -3.27, 4.23),
                             (-170080564, 4.42, 2.58), (170079284, 10.36, 4.23)]),
}


def sources():
    _, objects, frame = study()
    return {i: p for p, i, *_ in objects}, frame


def candidates(rows):
    with (OUT / 'roof-level.csv').open(encoding='utf-8-sig') as file:
        missing = [int(r['id']) for r in csv.DictReader(file)
                   if float(r['missing']) > .15 or r['present'] == '0']
    return sorted(missing, key=lambda i: (-rows[i].area, i))


def plan(p):
    rings = [(np.asarray(r.coords)[:-1] @ M.T) for poly in geo.get_parts(p)
             for r in [poly.exterior, *poly.interiors]]
    xy = np.vstack(rings)
    start = xy.min(0)
    return start @ M, [r-start for r in rings], xy.max(0)-start


def cm(v):
    return int(round(v*100))


def compile_objects(rows, frame, check=False):
    lidar = frame.get(True)*.01
    data = {}
    seen = set()
    for kind, keys in TYPES.items():
        for key in keys:
            p = rows[key]
            row, col = sample(frame, p, .8)
            if len(row) < 12:
                row, col = sample(frame, p, .18)
            z = lidar[row, col]
            valid = z[z > 0]
            if not len(valid) or key in seen:
                raise ValueError(f'No laser data or duplicate for {key}')
            seen.add(key)
            start, rings, size = plan(p)
            start += M[0] * EAST_SHIFT.get(key, 0)
            w, d = size
            if key == 170047006:
                # Shorten the free end of the Pasteur entrance canopy at
                # the kerb, keeping the attachment to the facade fixed.
                start += M[0] * .46
                w -= .46
            x, y = start
            sector = int(p.centroid.x//240*1000 + p.centroid.y//240)
            item = [key, kind, cm(x), cm(y), cm(w), cm(d), cm(np.median(valid))]
            if kind in ('awning', 'stair', 'tower', 'service', 'upper', 'fold', 'porch', 'spiral', 'shelter'):
                ring = geo.Polygon(rings[0]).simplify(.05)
                if ring.area < w*d*.943 or kind in ('tower', 'fold', 'spiral'):
                    # Preserve the measured shape of angled and curved bays.
                    coords = geo.get_coordinates(geo.orient_polygons(ring, exterior_cw=True))[:-1]
                    item.append([cm(a) for a in coords.ravel()])
            data.setdefault(sector, []).append(item)
    for anchor, (x, w, group) in DUGOUTS.items():
        origin = plan(rows[anchor])[0]
        for key, z, d in group:
            point = origin + [x, z] @ M
            p = geo.Polygon(point + np.array([[0, 0], [w, 0], [w, d], [0, d]]) @ M)
            row, col = sample(frame, p, .23)
            a = lidar[row, col]
            roof = np.median(a[(a > 170) & (a < 172)])
            sector = int(p.centroid.x//240*1000 + p.centroid.y//240)
            data.setdefault(sector, []).append(
                [key, 'bench', *map(cm, point), cm(w), cm(d), cm(roof)])
            seen.add(key)
    lines = ['// Generated from surveyed La Doua roofs by scripts/geo/campus_links.py',
             '// Area ID, family, origin XZ, local width and depth, IGN69 roof, optional outline in cm.',
             'export default {']
    for key in sorted(data):
        lines.append(f'  {key}: [')
        lines.extend('    ' + json.dumps(item, separators=(',', ':')) + ',' for item in data[key])
        lines.append('  ],')
    lines.append('}')
    expected = '\n'.join(lines)+'\n'
    if check:
        if DEST.read_text(encoding='utf8') != expected:
            raise SystemExit('Generated links differ from src/map/campus-links.js')
    else:
        DEST.write_text(expected, encoding='utf8')
    print(len(seen), 'survey objects in',len(data),'tiles')


def audit(tag):
    def report(name):
        with (OUT / f'{name}.csv').open(encoding='utf-8-sig') as file:
            return {int(r['id']): r for r in csv.DictReader(file)}
    before, after = report('roof-level'), report(tag)
    objects = set(sum(TYPES.values(), []))
    for _, _, group in DUGOUTS.values():
        objects.update(key for key, *_ in group if key > 0)
    for title, selected in [('all', objects), ('building=roof', [k for k in objects if before[k]['kind']=='roof'])]:
        print(title, len(selected))
        for label, rows in [('before', before), ('after', after)]:
            count, found, high, low = [sum(int(rows[k][col]) for k in selected)
                                      for col in ('measured','present','high','low')]
            print(f'{label}: {found}/{count} measured LiDAR points covered, {high + low} off by >2.5m')
    for key in sorted(objects):
        if float(after[key]['missing']) > .15:
            print('remaining OSM gap', key, after[key]['missing'])


def elevations(rows, indices):
    CACHE.mkdir(exist_ok=True, parents=True)
    mesh = MeshCity(fetch=False)
    keys = candidates(rows)
    for i in indices:
        key = keys[i]
        start, rings, size = plan(rows[key])
        bounds = np.array([[-4,-4], np.ceil(size+4)])
        data = (start, bounds, dict(enumerate(rings)))
        plans('links/'+str(i), data, 10)
        mesh2023('links/'+str(i), data, mesh, 10)


def plates(rows, frame):
    CACHE.mkdir(exist_ok=True, parents=True)
    _, drawn = measures('roof-level', frame, False)
    w, h = 162, 162
    names = candidates(rows)
    for i, key in enumerate(names):
        if i % 12 == 0:
            page = np.zeros((6*(h+20), 2*(3*w+5), 3), 'uint8')
        p = rows[key]
        x, z = np.asarray(p.bounds).reshape(2, 2).mean(0)
        side = max(11, 6 + np.ptp(np.asarray(p.bounds).reshape(2, 2), 0).max())
        tile = Patch(np.array([[x-side/2,z-side/2],[x+side/2,z+side/2]]), side / w, 0)
        xy = tile.start + np.indices((h,w))[::-1].transpose(1,2,0) * tile.step
        col, row = np.moveaxis(frame.pixel(xy), 2, 0)
        def colour(elevation):
            image = cv.applyColorMap(np.clip((elevation-168)*8.3, 0, 255).astype('uint8'), cv.COLORMAP_TURBO)
            image[elevation < 141] = 38
            return image
        images = [tile.get()[:h,:w], colour(tile.get(True)[:h,:w]*.01), colour(drawn[row,col])]
        for a in images:
            for poly in geo.get_parts(p):
                cv.polylines(a, [tile.pixel(np.asarray(poly.exterior.coords))], True, (28,238,245), 1)
        u, v = i % 2 * (3*w+5), (i%12)//2*(h+20)
        page[v:v+h,u:u+3*w] = np.hstack(images)
        cv.putText(page, f'{i}    {key}    {p.area:.1f} m2    {x:.1f}, {z:.1f}', (u,v+h+14),
                   cv.FONT_HERSHEY_SIMPLEX, .43, (240,240,240), 1, cv.LINE_AA)
        if (i+1) % 12 == 0 or i+1 == len(names):
            cv.imwrite(str(CACHE/f'page-{i//12}.png'), page)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--plates', action='store_true')
    mode.add_argument('--mesh', nargs='+', type=int, help='indices displayed by --plates')
    mode.add_argument('--check', action='store_true', help='verify the generated inventory')
    mode.add_argument('--audit', metavar='TAG', help='compare a survey CSV to the roof-level baseline')
    args = parser.parse_args()
    rows, frame = sources()
    if args.plates:
        plates(rows, frame)
    elif args.mesh:
        elevations(rows, args.mesh)
    elif args.audit:
        audit(args.audit)
    else:
        compile_objects(rows, frame, args.check)
