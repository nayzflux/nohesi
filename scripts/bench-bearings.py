"""Extract only explicit OSM bearings. Match the decimetre keys in pack-lyon.py."""
from lyon_sources import osmium, inside, xy, root, Path, json

compass = 'N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW'.split()

class Seats(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.bearings = {}

    def node(self, node):
        if node.tags.get('amenity') != 'bench':
            return
        x, z = xy(node)
        if not inside(x, z):
            return
        # The first bearing is the front on a double-sided seat.
        value = node.tags.get('direction', '').split(';')[0].strip().upper()
        try:
            angle = compass.index(value) * 22.5 if value in compass else float(value.rstrip('°'))
        except ValueError:
            return
        if 0 <= angle <= 360:
            self.bearings[f'{round(x*10)},{round(z*10)}'] = angle % 360

seats = Seats()
seats.apply_file(str(root / 'lyon.osm.pbf'))
print(len(seats.bearings), 'bench bearings')
Path('src/map/benches.js').write_text('export default ' + json.dumps(seats.bearings, separators=(',', ':')) + '\n')
