"""List the campus architecture by name and game footprint.

The LyonTech administrative ring alone leaves out several detached sites.
Show all outlines in its envelope. Preserve each municipal id and the OSM
footprints it owns to avoid replacing only part of a single CityGML mesh.
"""
import csv
import pickle
from pathlib import Path
import shapely as geo
from shapely import Polygon
from campus_survey import CACHE, M, Patch, source, block, footprint_key, np, cv

WORK = Path('F:/lyon-work')


def names():
    regions, buildings = pickle.loads((CACHE/'survey/inventory.pkl').read_bytes())
    campus = next(p for p, osm_id, *_ in regions if osm_id == 788869454)
    return campus, [(p, name) for p, _, name, *_ in buildings if p.is_valid]


def entries():
    campus, refs = names()
    print('Lyon-Tech', campus.bounds)
    tree = geo.STRtree([p for p, _ in refs])
    js = source('tiles')
    metadata = pickle.loads((WORK/'municipal/metadata.pkl').read_bytes())
    for col in range(7, 18):
        for row in range(-16, -9):
            tile = 1000*col+row
            if tile not in js:
                continue
            start, groups = metadata.get(tile, (0, []))
            models = {owner: (start+i, name, len(owners)) for i, (_, name, owners) in enumerate(groups)
                      for owner in owners}
            for h, _, _, rings, *_ in block(js, tile)[3]:
                key = footprint_key(rings)
                shape, *holes = [np.array(r).reshape((-1, 2))*.1 for r in rings]
                p = Polygon(shape, holes)
                if not p.is_valid or p.area < 15:
                    continue
                x, z = p.centroid.coords[0]
                if not (2000 < x < 4140 and -3440 < z < -2250):
                    continue
                near = campus.intersects(p)
                best, name = 0, ''
                for i in tree.query(p):
                    q, label = refs[i]
                    if not label:
                        continue
                    score = p.intersection(q).area / max(q.area, p.area)
                    if score > best and score > .11:
                        best, name = score, label
                if not (near or name):
                    continue
                uv = (shape-[x, z]) @ M.T
                origin = [x, z] + uv.min(0) @ M
                w, d = np.ptp(uv, 0)
                model, gml, count = models.get(key, ('', '', 0))
                yield dict(x=round(x, 1), z=round(z, 1), ox=round(origin[0], 1),
                           oz=round(origin[1], 1), width=round(w, 1), depth=round(d, 1), height=h/10,
                           area=round(p.area), fill=round(p.area/(d*w), 2), corners=len(shape),
                           tile=tile, key=key, model=model, gml=gml, count=count,
                           campus=int(near), name=name), shape


def catalogue():
    CACHE.mkdir(parents=True, exist_ok=True)
    pairs = sorted(entries(), key=lambda r:(r[0]['x'], r[0]['z']))
    rows = [dict(id=i, **r) for i, (r, _) in enumerate(pairs)]
    with (CACHE/'catalogue.csv').open('w', encoding='utf8', newline='') as f:
        out = csv.DictWriter(f, fieldnames=rows[0].keys())
        out.writeheader()
        out.writerows(rows)
    print(len(rows), 'footprints,', sum(r['campus'] for r in rows), 'in campus ring')
    scale = 1.5
    for half, left in enumerate([2000, 3070]):
        base = np.array([left, -3440])
        extent = np.array([1070, 1190])
        tile = Patch(np.array([base, base+extent]), 1/scale)
        heights = tile.get(lidar=True)*.01
        view = cv.applyColorMap(np.clip((heights-167)*7, 0, 255).astype('uint8'), cv.COLORMAP_TURBO)
        view[heights < 168] = 24
        for row, (_, shape) in zip(rows, pairs):
            uv = np.rint((shape-tile.start)*scale).astype('i')
            ink = (145, 145, 145) if row['model'] == '' else (159, 180, 218)
            cv.polylines(view, [uv], True, ink, 1)
            if row['area'] < 180:
                continue
            centre = np.rint(([row['x'], row['z']]-tile.start)*scale).astype('i')
            for color, stroke in [((0, 0, 0), 3), ((255, 255, 255), 1)]:
                cv.putText(view, str(row['id']), tuple(centre+[-8,4]),
                           cv.FONT_HERSHEY_SIMPLEX, .37, color, stroke, cv.LINE_AA)
        cv.imwrite(str(CACHE/f'catalogue-{half}.png'), view)


if __name__ == '__main__':
    catalogue()
