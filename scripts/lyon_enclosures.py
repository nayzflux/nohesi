"""Build low walls, masonry, railings and hedges from the local Lyon OSM extract.

Run after lyon_sources.py. Keep the two-dimensional paths and openings here.
The game fits height to the actual mesh and clips against the current decks.
"""
import base64
import math
import pickle
import zlib
from collections import defaultdict
from lyon_sources import osmium, geo, inside, xy, root, extent, Path, Counter, number, json

styles = ['wall', 'stone', 'brick', 'fort', 'fence', 'iron', 'wood', 'hedge']
default_height = [1.65, 1.65, 1.55, 3.2, 1.62, 1.92, 1.55, 1.46]
gates = {'gate', 'lift_gate', 'swing_gate', 'wicket_gate', 'entrance', 'kissing_gate',
         'turnstile', 'sliding_gate', 'door', 'hampshire_gate', 'cycle_barrier', 'sally_port'}


def radius(tags):
    # A marked pedestrian entrance is narrower than a driveway.
    narrow = tags.get('barrier') in ('wicket_gate', 'door', 'turnstile', 'kissing_gate')
    wide = tags.get('entrance') == 'garage'
    width = number(tags.get('width')) or (4 if wide else 1.55 if narrow or tags.get('entrance') else 3.4)
    return min(6, max(.82, width / 2)) + .23


def style(kind, tags):
    material = (tags.get('material', '') + ' ' + tags.get('fence_type', '') + ' ' + tags.get('wall', '')).lower()
    if kind == 'hedge':
        return 'hedge'
    if kind == 'city_wall' or 'castle' in material:
        return 'fort'
    if 'brick' in material:
        return 'brick'
    if 'wood' in material:
        return 'wood'
    if any(v in material for v in ('metal', 'steel', 'bars', 'railing')):
        return 'iron'
    if 'stone' in material or 'masonry' in material or 'gabion' in material:
        return 'stone'
    return 'fence' if kind == 'fence' else 'wall'


class Survey(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.lines = []
        self.doors = []

    def node(self, node):
        if not node.tags:
            return
        tags = node.tags
        if tags.get('barrier') in gates or tags.get('entrance', 'no') != 'no':
            if inside(*xy(node)):
                self.doors.append(geo.Point(xy(node)).buffer(radius(tags), quad_segs=5))

    def way(self, way):
        tags = way.tags
        kind = tags.get('barrier')
        if kind not in gates and kind not in ('wall', 'city_wall', 'stone_wall', 'fence', 'hedge'):
            return
        if (tags.get('building') or tags.get('area') == 'yes' or tags.get('location') in ('indoor', 'underground')
                or tags.get('indoor') == 'yes' or number(tags.get('layer')) != 0
                or tags.get('bridge', 'no') != 'no' or tags.get('tunnel', 'no') != 'no'
                or tags.get('wall') == 'retaining_wall' or number(tags.get('min_height')) > .3):
            return
        pts = [xy(n) for n in way.nodes if n.location.valid()]
        if len(pts) < 2:
            return
        path = geo.LineString(pts)
        if path.length < .4 or not path.intersects(extent):
            return
        if kind in gates:
            self.doors.append(path.buffer(.32, quad_segs=4))
            return
        code = styles.index(style(kind, tags))
        h = number(tags.get('height')) or default_height[code]
        if not math.isfinite(h) or h < .32:
            return
        self.lines.append((path.simplify(.12), code, round(10 * min(h, 6 if code == 3 else 3.8))))


def exclusions(doors, *, retainers=True):
    cuts = list(doors)
    for k, path, width, bridge, _ in pickle.loads((root / 'paths.pkl').read_bytes()):
        if bridge or (not retainers and k == 'retaining_wall'):
            continue
        if k in ('quay', 'retaining_wall'):
            half = .46
        elif k in ('rail', 'tram'):
            half = 1.64
        else:
            default = {'cycleway': 2.7, 'steps': 2.45, 'pedestrian': 4}.get(k, 1.75)
            half = max(.7, min(5, (width or default) / 2))
        cuts.append(path.buffer(half + .32, quad_segs=3))
    for p, h, levels, kind, roof, name, clearance in pickle.loads((root / 'buildings.pkl').read_bytes()):
        if clearance < 2 and kind not in ('roof', 'carport'):
            cuts.append(p.buffer(.12, quad_segs=2))
    return geo.STRtree(cuts)


def encode(data):
    raw = json.dumps(data, separators=(',', ':')).encode()
    return base64.b64encode(zlib.compress(raw, 9)).decode()


def generate():
    data = Survey()
    data.apply_file(str(root / 'lyon.osm.pbf'), locations=True)
    print('Survey', len(data.lines), 'boundaries', len(data.doors), 'openings', flush=True)
    cuts = exclusions(data.doors)
    tiles = defaultdict(list)
    metres = Counter()
    seen = set()
    for path, code, height in data.lines:
        path = path.intersection(extent)
        ids = cuts.query(path, predicate='intersects')
        if len(ids):
            path = path.difference(geo.union_all(cuts.geometries[ids]))
        # Quantize only once after cutting. Assign a short segment to the tile
        # of its midpoint and join consecutive segments on the same tile.
        for span in geo.get_parts(path):
            if span.geom_type != 'LineString' or span.length < .65:
                continue
            points = [(round(x * 10), round(z * 10)) for x, z in span.segmentize(24).coords]
            previous = None
            for a, b in zip(points, points[1:]):
                pair = (min(a, b), max(a, b))
                if pair in seen or math.dist(a, b) < 2:
                    continue
                seen.add(pair)
                i = (a[0] + b[0]) // 4800
                j = (a[1] + b[1]) // 4800
                key = 1000 * i + j
                if previous != (key, a):
                    record = [code, height, a[0] - i * 2400, a[1] - j * 2400]
                    tiles[key].append(record)
                record.extend((b[0] - a[0], b[1] - a[1]))
                previous = (key, b)
                metres[styles[code]] += math.dist(a, b) / 10

    out = {k: encode(v) for k, v in sorted(tiles.items())}
    dst = Path('src/map/enclosures.js')
    dst.write_text('// © OpenStreetMap contributors · scripts/lyon_enclosures.py\nexport default '
                   + json.dumps(out, separators=(',\n', ':')) + '\n', encoding='utf8')
    print({k: round(v) for k, v in metres.items()})
    print('Tiles', len(out), 'pieces', len(seen), 'metres', round(sum(metres.values())), 'bytes', dst.stat().st_size)


if __name__ == '__main__':
    generate()
