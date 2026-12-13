"""Cache only the source features within the Lyon game extent. Run from repo root."""
import sys, json, pickle
from pathlib import Path
sys.path.insert(0, '.geo/lib')
import osmium
import shapefile
import shapely as geo
from pyproj import Transformer
from collections import Counter

root = Path('.geo')
bounds = (-5760, -5760, 7200, 7680)
extent = geo.box(*bounds)
# Local east and south axes in metres, origin at Bellecour.
def local(lon, lat):
    return (lon - 4.83365) * 77800, (45.7578 - lat) * 111140

def inside(x,z):
    return bounds[0] <= x < bounds[2] and bounds[1] <= z < bounds[3]

def xy(node):
    return local(node.lon, node.lat)

def number(s, default=0):
    try:
        return float(str(s).split(';')[0].strip(' m').replace(',','.'))
    except ValueError:
        return default

class City(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.points, self.paths, self.areas, self.buildings = [], [], [], []
        self.factory = osmium.geom.WKBFactory()

    def node(self, n):
        if not n.tags or not inside(*xy(n)): return
        t = n.tags
        kind = t.get('highway') or t.get('amenity') or t.get('railway') or t.get('natural') or t.get('barrier')
        if kind in ('traffic_signals','crossing','street_lamp','bench','waste_basket','bus_stop','tram_stop',
                    'subway_entrance','tree','bollard','stop','give_way','drinking_water','bicycle_parking'):
            self.points.append((kind, *xy(n), t.get('name','')))
        elif t.get('shop') or kind in ('restaurant','cafe','bar','pharmacy','bank','fast_food'):
            self.points.append(('shop',*xy(n),t.get('name','')[:30],t.get('shop') or kind))
        elif t.get('traffic_sign'):
            self.points.append(('sign',*xy(n),t['traffic_sign']))

    def way(self,w):
        t=w.tags
        kind=t.get('highway') or t.get('railway') or t.get('barrier')
        if kind not in ('path','footway','pedestrian','steps','cycleway','tram','rail','retaining_wall','quay'): return
        if t.get('area')=='yes' or t.get('tunnel','no')!='no' or t.get('location')=='underground': return
        if len(w.nodes)<2 or not w.nodes[0].location.valid() or not inside(*xy(w.nodes[0])): return
        path=geo.LineString([xy(n) for n in w.nodes if n.location.valid()]).simplify(.55)
        self.paths.append((kind,path,number(t.get('width')),t.get('bridge','no')!='no', t.get('name','')))

    def area(self,a):
        t=a.tags
        if t.get('building','no')!='no':
            # A station concourse or underground garage can be wider than the
            # entire intersection above it (notably Saxe-Gambetta).
            if (t.get('location')=='underground' or t.get('parking')=='underground'
                or number(t.get('layer')) < 0 or number(t.get('max_level')) < 0):
                return
            typ='building'
        elif t.get('natural')=='water' or t.get('waterway')=='riverbank': typ='water'
        elif t.get('natural') in ('wood','grassland','scrub') or t.get('landuse') in ('grass','forest','meadow','village_green') or t.get('leisure') in ('park','garden','pitch'): typ='green'
        elif t.get('highway') in ('pedestrian','footway') or t.get('place')=='square': typ='plaza'
        else: return
        n=next(iter(a.outer_rings()))[0]
        if typ=='building' and not inside(*xy(n)): return
        shape=geo.from_wkb(self.factory.create_multipolygon(a))
        shape=geo.affinity.affine_transform(shape,[77800,0,0,-111140,-4.83365*77800,45.7578*111140])
        if not shape.intersects(extent): return
        if not shape.is_valid: shape=shape.buffer(0)
        name=t.get('name','')
        for p in geo.get_parts(shape):
            if p.area<6: continue
            if typ=='building':
                clearance=max(number(t.get('min_height')),number(t.get('building:min_level'))*3)
                if number(t.get('layer'))>0 and t['building']=='transportation':
                    clearance=max(5.2,clearance)
                self.buildings.append((p,number(t.get('height')),number(t.get('building:levels')),t['building'],t.get('roof:shape',''),name,clearance))
            else: self.areas.append((typ,p,name))

def cache(name,data):
    print(name,len(data),flush=True)
    (root/(name+'.pkl')).write_bytes(pickle.dumps(data,protocol=5))

def extract():
    c=City()
    c.apply_file(str(root/'lyon.osm.pbf'),locations=True)
    for k in ('points','paths','buildings','areas'):
        cache(k,getattr(c,k))
    print(Counter(r[0] for r in c.points))
    trees=[]
    for f in json.loads((root/'trees.json').read_bytes())['features']:
        pt=local(*f['geometry']['coordinates'])
        t=f['properties']
        if inside(*pt) and t['genre'] and t['hauteurtotale_m']:
            trees.append((*pt,t['hauteurtotale_m'],t['diametrecouronne_m'] or 4))
    cache('trees',trees)

def ign():
    trans=Transformer.from_crs(2154,4326,always_xy=True)
    for layer,fields in [('TRONCON_DE_ROUTE','NATURE POS_SOL ETAT SENS IMPORTANCE NB_VOIES LARGEUR NOM_BAN_G NOM_BAN_D TOPONYME NOM_COLL_G NUMERO ACCES_VL PRIVE'),('BATIMENT','HAUTEUR Z_MIN_SOL Z_MAX_TOIT')]:
        data=[]
        reader=shapefile.Reader(str(root/layer))
        for r in reader.iterShapeRecords(fields=fields.split(),bbox=(836000,6511000,850500,6525500)):
            pts=[local(*p) for p in zip(*trans.transform(*zip(*r.shape.points)))]
            if not any(inside(*p) for p in pts): continue
            if layer=='BATIMENT':
                p=geo.Polygon(pts[:r.shape.parts[1] if len(r.shape.parts)>1 else None])
                if p.area>5 and r.record.HAUTEUR: data.append((p,r.record.HAUTEUR,r.record.Z_MAX_TOIT))
            else:
                data.append((pts,list(r.shape.z),r.record.as_dict()))
        cache(layer,data)
        if layer!='BATIMENT': print(Counter(r[2]['NATURE'] for r in data))
if __name__=='__main__':
    import shapely.affinity
    if 'ign' in sys.argv: ign()
    else: extract()
