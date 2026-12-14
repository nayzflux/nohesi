"""La Doua outdoor sport survey in game metres. Run from repository root.

OpenStreetMap contributors, local .geo/lyon.osm.pbf. Offline orthophoto and
LiDAR by Métropole de Lyon / CRAIG 2023 (Licence Ouverte). Diagnostic imagery
and raw returns never ship with the game.

Run from the repo root. --plans writes the rectified metre grids used to
trace the authored courts. --art and --returns localise the OSM artworks.
After a terrain, placement or sports layout change, --heights regenerates
the compact collision intervals from the actual game terrain. Check with
node test/campus-grounds.test.js.

Dimensions and appearance cross-checks:
https://siuaps.univ-lyon1.fr/?page_id=660
https://siuaps.univ-lyon1.fr/?page_id=603
https://www.rejoindreinsalyon.com/decouvrir/quiz-insa/
https://www.leprogres.fr/rhone/2011/04/11/un-cone-de-chantier-geant-devant-la-bibliotheque-de-l-insa
https://math.univ-lyon1.fr/~alachal/diaporamas/cours_PC/chap2022_01bis_Fonctions_usuelles_POLY.pdf
"""
import argparse
import pickle
from pathlib import Path
from doua_survey import inventory, osmium, geo, xy, cv, Patch, np, OUT, root

CACHE = OUT.parent / 'grounds'


class Amenities(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.items = []
        self.contour = next(p for p, k, *_ in inventory()[0] if k == 788869454)
        geo.prepare(self.contour)

    def keep(self, x, z):
        return 2107 < x < 4028 and -3285 < z < -2357 and geo.contains_xy(self.contour, x, z)

    def node(self, n):
        if not n.tags or not self.keep(*xy(n)):
            return
        if any(k in n.tags for k in ('sport', 'leisure', 'barrier', 'artwork_type', 'man_made')):
            self.items.append((n.id, geo.Point(xy(n)), dict(n.tags)))

    def way(self, w):
        if len(w.nodes) < 2 or not w.nodes[0].location.valid():
            return
        if not self.keep(*xy(w.nodes[0])):
            return
        tags = dict(w.tags)
        if not any(k in tags for k in ('sport', 'leisure', 'barrier', 'landuse', 'amenity', 'surface',
                                         'highway', 'area:highway', 'man_made', 'place')):
            return
        points = [xy(n) for n in w.nodes if n.location.valid()]
        if len(points) > 3 and points[0] == points[-1] and 'barrier' not in tags:
            p = geo.Polygon(points)
        else:
            p = geo.LineString(points)
        self.items.append((w.id, p, tags))


def data():
    path = CACHE / 'amenities.pkl'
    if not path.exists():
        target = Amenities()
        target.apply_file(str(root / 'lyon.osm.pbf'), locations=True)
        path.write_bytes(pickle.dumps(target.items, protocol=5))
    return pickle.loads(path.read_bytes())


SITES = {
    'sapin': (2300, -2790, 320, 320, -17.8),
    'coubertin': (2160, -2640, 135, 80, -17.8),
    'guillermet': (2194, -2821, 140, 210, 34.49),
    'ostermeyer': (3429, -3071, 320, 310, -17.8),
    'vanel': (3485, -2963, 110, 110, -17.8),
    'insa': (3815, -3060, 320, 152, -17.8),
    'garden': (3048, -2945, 245, 128, -17.8),
    'south': (2820, -2429, 60, 75, -17.8),
    'humanites': (3155, -2815, 540, 130, -17.8),
    'galois': (2770, -2710, 195, 190, -17.8),
}


def plan(name):
    x, z, width, length, angle = SITES[name]
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    axes = np.array([[c, s], [-s, c]])
    center = np.array([x, z])
    start = center - np.array([width, length]) @ axes * .5
    bounds = start + np.array([[0, 0], [width, 0], [width, length], [0, length]]) @ axes
    patch = Patch(bounds, .2, 1)
    step = .2
    a = np.column_stack([axes.T * (step / patch.step), (start - patch.start) / patch.step])
    dims = (round(width / step), round(length / step))
    for kind in ('photo', 'lidar'):
        view = cv.warpAffine(patch.get(lidar=kind == 'lidar'), a, dims, flags=cv.WARP_INVERSE_MAP | cv.INTER_NEAREST)
        if kind == 'lidar':
            np.save(CACHE / (name + '.npy'), view)
            print(name, np.percentile(view[view > 15800], [1, 25, 50, 95, 99]))
            view = cv.applyColorMap(np.clip((view * .01 - 165) * 14, 0, 255).astype('uint8'), cv.COLORMAP_TURBO)
        for u in range(0, width, 10):
            for v in range(0, length, 10):
                cv.circle(view, (u*5, v*5), 1, (0, 0, 255), -1)
            cv.putText(view, str(u), (u*5, 11), cv.FONT_HERSHEY_SIMPLEX, .38, (70, 255, 255))
        for v in range(0, length, 10):
            cv.putText(view, str(v), (1, v*5), cv.FONT_HERSHEY_SIMPLEX, .38, (70, 255, 255))
        cv.imwrite(str(CACHE / (name + '-' + kind + '.jpg')), view)


def art():
    cards = []
    for k, p, tags in data():
        if tags.get('artwork_type') not in ('installation', 'sculpture', 'architecture'):
            continue
        x, z = np.array(p.coords)[0]
        patch = Patch(np.array([[x-12, z-12], [x+12, z+12]]), .1, 0)
        photo = patch.get()
        y = patch.get(lidar=True) * .01
        topo = cv.applyColorMap(np.clip((y-169)*27, 0, 255).astype('uint8'), cv.COLORMAP_TURBO)
        topo[y<160] = 15
        for img in (photo, topo):
            for u in range(0, 240, 20):
                for v in range(0, 240, 20):
                    cv.circle(img, (u, v), 1, (0, 0, 255), -1)
            cv.putText(img, str(k), (3, 16), cv.FONT_HERSHEY_SIMPLEX, .5, (70, 255, 255))
        cards.append(np.hstack([photo[:240,:240], topo[:240,:240]]))
        np.save(CACHE / (str(k)+'.npy'), y)
    if len(cards)%2:
        cards.append(np.zeros_like(cards[0]))
    cv.imwrite(str(CACHE/'art.jpg'), np.vstack([np.hstack(cards[i:i+2]) for i in range(0, len(cards), 2)]))


def returns():
    # The roof survey cache filters out low returns. Go back to the full
    # cloud to resolve small objects, recording only local control patches.
    from lyon_survey import laspy, raw, to_l93, Transformer
    from collections import defaultdict
    reverse = Transformer.from_crs(2154, 4326, always_xy=True)
    queries, samples = defaultdict(list), defaultdict(list)
    for k, p, tags in data():
        if tags.get('artwork_type') not in ('installation', 'sculpture', 'architecture'):
            continue
        x, z = np.array(p.coords)[0]
        e, n = to_l93.transform(4.83365+x/77800, 45.7578-z/111140)
        for i in {int((e+delta)//500) for delta in (-11, 11)}:
            for j in {int((n+delta)//500) for delta in (-11, 11)}:
                queries[raw/f'{i*5}-{j*5+5}.laz'].append((k, x, z, e, n))
    for path, rows in queries.items():
        with laspy.open(path, laz_backend=laspy.LazBackend.Lazrs) as cloud:
            for p in cloud.chunk_iterator(1_000_000):
                east, north, alt = np.asarray(p.x), np.asarray(p.y), np.asarray(p.z)
                for k, x, z, e, n in rows:
                    sel = (abs(east-e) < 11) & (abs(north-n) < 11)
                    if not sel.any():
                        continue
                    lon, lat = reverse.transform(east[sel], north[sel])
                    samples[k].append(np.column_stack(((lon-4.83365)*77800-x, (45.7578-lat)*111140-z, alt[sel])))
    for k, rows in samples.items():
        points = np.concatenate(rows)
        high = points[np.max(np.abs(points[:, :2]), axis=1) < 2, 2]
        if len(high):
            print(k, len(points), np.percentile(high, [1, 50, 95, 99.9]).round(2))
        np.save(CACHE / (str(k)+'-pts.npy'), points.astype('f'))


def heights():
    # Query the real game after fitting the terrain to the pavements, exactly
    # as during a full tile load. Keep the final vertical intervals only.
    import subprocess
    source = """
import { terrain, streetBorders } from './src/terrain.js'
import { addCampusGroundSolids } from './src/campus-grounds.js'
import { size } from './src/lyon.js'
const tiles=[]
for(let i=8;i<=16;i++)for(let j=-14;j<=-10;j++) {
  const tile=terrain(i*size,j*size)
  if(tile) {
    streetBorders(tile)
    tiles.push(tile)
  }
}
const result={}
for(const tile of tiles) {
  const row=[]
  addCampusGroundSolids(tile,(_,low,high)=>{
    row.push(Math.round((low-160)*10),Math.round((high-160)*10))
  },true)
  if(row.length)result[tile.key]=row
}
console.log(JSON.stringify(result))
"""
    encoded = subprocess.check_output(['node', '--input-type=module', '-e', source], text=True)
    import json
    values = json.loads(encoded)
    if not values:
        raise ValueError('No campus geometry')
    header = ('// Generated by scripts/geo/campus_grounds.py --heights.\n'
              '// Collision intervals in decimetres above 160 m NGF, by tile.\n')
    content = json.dumps(values, separators=(',', ':')).replace('],"', '],\n"')
    Path('src/map/campus-grounds-heights.js').write_text(header+'export default '+content+'\n', 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--plans', nargs='*')
    parser.add_argument('--art', action='store_true')
    parser.add_argument('--returns', action='store_true')
    parser.add_argument('--heights', action='store_true')
    args = parser.parse_args()
    if args.heights:
        heights()
        exit()
    CACHE.mkdir(exist_ok=True, parents=True)
    if args.returns:
        returns()
        exit()
    if args.art:
        art()
        exit()
    if args.plans is not None:
        for name in args.plans or SITES:
            plan(name)
        exit()
    for k, p, tags in data():
        if (tags.get('sport') or tags.get('leisure') or tags.get('place') or
                tags.get('highway') == 'pedestrian' and p.area > 250):
            print(k, round(p.area), np.round(p.bounds, 1), tags)
