"""Vélo'v station survey. Run after inventory.py --footprints, from repo root.
python scripts/inventory-velov.py --fetch
node scripts/inventory-velov.mjs

Métropole de Lyon, Licence Ouverte 2.0
https://www.data.gouv.fr/datasets/stations-velov-de-la-metropole-de-lyon
https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-habillage-enveloppe
"""
import sys, gzip, json, math
from urllib.request import urlopen
from lyon_sources import root, inside, local, geo
from scipy.spatial import cKDTree

cache = root / 'inventory'
source = cache / 'velov.json'
if '--fetch' in sys.argv:
    url = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?SERVICE=WFS&VERSION=2.0.0'
           '&request=GetFeature&typename=metropole-de-lyon:pvo_patrimoine_voirie.pvostationvelov'
           '&outputFormat=application/json&SRSNAME=EPSG:4326')
    with urlopen(url, timeout=60) as response:
        page = json.load(response)
    if len(page['features']) != int(page['numberMatched']):
        raise RuntimeError('Incomplete station inventory')
    cache.mkdir(parents=True, exist_ok=True)
    source.write_text(json.dumps(page), encoding='utf8')

stations = []
for feature in json.loads(source.read_bytes())['features']:
    p = feature['properties']
    x,z = local(*feature['geometry']['coordinates'][:2])
    if inside(x,z) and p['ouverte'] and p['achevement']=='Monté' and p['nbbornettes']:
        stations.append(dict(x=x,z=z,id=p['idstation'],capacity=p['nbbornettes']))

# PCRS "habillage enveloppe", category 03, contains mixed road furniture
# with no type label. Retain the common 40 x 66 cm kiosk signature only
# next to a real station, and small footprints only when a regular line
# of docking posts can be fitted. Never create a station from PCRS alone.
index = cKDTree([(s['x'],s['z']) for s in stations])
posts = [[] for _ in stations]
with gzip.open(cache / 'footprints.json.gz') as f:
    for ring in json.load(f):
        if len(ring)<4:
            continue
        x,z=local(*ring[0][:2])
        if not inside(x,z):
            continue
        near=index.query_ball_point((x,z),12)
        if not near:
            continue
        shape=geo.Polygon([local(*p[:2]) for p in ring])
        rect=shape.minimum_rotated_rectangle
        if rect.geom_type!='Polygon':
            continue
        a,b,c=list(rect.exterior.coords)[:3]
        w,d=math.dist(a,b),math.dist(b,c)
        if w>d:
            w,d,c=d,w,a
        x,z=rect.centroid.coords[0]
        for i in near:
            s=stations[i]
            distance=math.hypot(s['x']-x,s['z']-z)
            if .38<w<.42 and .63<d<.69 and .84<shape.area/(w*d)<.93 and distance<3.2:
                s['terminal']=[x,z,math.atan2(c[0]-b[0],b[1]-c[1])]
            elif .09<w<.21 and .17<d<.29:
                posts[i].append((x,z))

for s,group in zip(stations,posts):
    best = []
    for a in group:
        for b in group:
            if not .67 < math.dist(a,b) < .92:
                continue
            yaw=math.atan2(b[0]-a[0],a[1]-b[1])
            c,sn=math.cos(yaw),math.sin(yaw)
            line=sorted(((x-a[0])*sn-(z-a[1])*c,x,z) for x,z in group
                        if abs((x-a[0])*c+(z-a[1])*sn)<.12)
            if len(line)<5 or len(line)<=len(best):
                continue
            gaps=[b[0]-a[0] for a,b in zip(line,line[1:])]
            if sum(.67<d<.92 for d in gaps)>=len(line)-3 and max(gaps)<2.6:
                best=line
    if best:
        a,b=best[0],best[-1]
        s['row']=[(a[1]+b[1])*.5,(a[2]+b[2])*.5,math.atan2(b[1]-a[1],a[2]-b[2])]

print('Stations',len(stations),'terminals',sum('terminal' in s for s in stations),
      'rows',sum('row' in s for s in stations))
(cache/'velov-input.json').write_text(json.dumps(stations),encoding='utf8')
