"""Street-facing details for the existing OSM shop nodes. Run from repo root."""
from lyon_sources import osmium, inside, xy, root, Path, json, Counter
import base64
import re
import zlib

# Only storefront labels and public street numbers, no phone or web details.
names = {
    'french': 'Cuisine française', 'regional': 'Cuisine régionale', 'lyonnaise': 'Cuisine lyonnaise',
    'pizza': 'Pizzeria', 'italian': 'Cuisine italienne', 'burger': 'Burgers',
    'kebab': 'Kebab', 'japanese': 'Cuisine japonaise', 'sushi': 'Sushi',
    'indian': 'Cuisine indienne', 'asian': 'Cuisine asiatique', 'chinese': 'Cuisine chinoise',
    'sandwich': 'Sandwicherie', 'coffee_shop': 'Café', 'thai': 'Cuisine thaïe',
    'lebanese': 'Cuisine libanaise', 'vietnamese': 'Cuisine vietnamienne',
    'mexican': 'Cuisine mexicaine', 'french_tacos': 'Tacos', 'crepe': 'Crêperie',
    'turkish': 'Cuisine turque', 'korean': 'Cuisine coréenne', 'african': 'Cuisine africaine',
    'bubble_tea': 'Bubble tea', 'greek': 'Cuisine grecque', 'brasserie': 'Brasserie',
    'tapas': 'Tapas', 'ramen': 'Ramen', 'mediterranean': 'Cuisine méditerranéenne',
    'brunch': 'Brunch', 'seafood': 'Fruits de mer'
}

class Shops(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.records = {}
        self.counts = Counter()

    def node(self, n):
        t = n.tags
        if not t or not inside(*xy(n)):
            return
        kind = t.get('shop') or t.get('amenity')
        if not t.get('shop') and kind not in ('restaurant','cafe','bar','pharmacy','bank','fast_food'):
            return
        street = t.get('addr:street') or t.get('contact:street') or ''
        number = t.get('addr:housenumber') or t.get('contact:housenumber') or ''
        if not street or not re.fullmatch(r'\d{1,4}(?: ?(?:bis|ter|[a-z]))?', number, re.I):
            number = ''
        levels = t.get('level','').split(';')
        above = all(re.fullmatch(r'-?\d+', s) and int(s) != 0 for s in levels)
        hidden = above or t.get('location')=='underground' or t.get('indoor') in ('room','yes')
        cuisine = next((names[v] for v in t.get('cuisine','').split(';') if v in names), '')
        terrace = t.get('outdoor_seating') == 'yes'
        no_atm = t.get('atm') == 'no'
        flags = int(hidden) + 2 * terrace + 4 * no_atm
        name = t.get('name') or ''
        full = name if len(name)>30 else ''
        if not any((street, cuisine, flags, full)):
            return
        x, z = xy(n)
        key = f'{round(x*10)},{round(z*10)},{kind}'
        self.records[key] = [street, number, cuisine, flags] + ([full] if full else [])
        for field, value in zip(['street','number','cuisine','interior','terrace','no ATM'],
                                [street,number,cuisine,hidden,terrace,no_atm]):
            self.counts[field] += bool(value)

shops = Shops()
shops.apply_file(str(root / 'lyon.osm.pbf'))
data = json.dumps(shops.records, ensure_ascii=False, separators=(',',':')).encode()
encoded = base64.b64encode(zlib.compress(data, 9)).decode()
Path('src/map/shop-details.js').write_text(
    "// OpenStreetMap · scripts/shop-details.py\nexport default '" + encoded + "'\n", encoding='utf8')
print(len(shops.records), shops.counts, len(encoded))
