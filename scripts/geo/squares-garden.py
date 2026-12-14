"""Jardin des Curiosités, Place de l'Abbé-Larue.

Run from repository root with the usual offline .geo/lyon.osm.pbf and
LYON_LIDAR/global_2023. Uses pyosmium, laspy[lazrs], pyproj, NumPy and SciPy.
    python -B scripts/geo/squares-garden.py [--check]

OpenStreetMap contributors (ODbL): park, gate, viewpoints and alleys.
Métropole de Lyon / CRAIG, classified LiDAR and orthophoto 2023 (LO 2.0):
https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon
https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon
Design references, no third-party textures or inscriptions copied:
https://www.lyon.fr/lieu/jardins/jardin-de-proximite-montreal
https://www.lyon.fr/actions-et-projets/les-projets-urbains/le-parc-des-balmes
https://www.visiterlyon.com/sortir/parcs-jardins-et-lieux-de-balade/le-jardin-des-curiosites-lyon-vu-d-en-haut
https://www.ruesdelyon.net/jardin/jardin-des-curiosites-de-montreal-ou-de-l-abbe-larue/
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from lyon_sources import geo,osmium,xy
from lyon_survey import Transformer,laspy,np,raw,to_l93
from scipy.spatial import cKDTree


class Park(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.lines = {}

    def way(self,w):
        if w.id==365798243:
            self.lines['walk'] = [[round(x,2) for x in xy(n)] for n in w.nodes]
            self.gate = next(i for i,n in enumerate(w.nodes) if n.ref==3698095595)
        if w.id==40551161:
            self.parcel = geo.Polygon([xy(n) for n in w.nodes])


def samples():
    reverse = Transformer.from_crs(2154,4326,always_xy=True)
    corners = [to_l93.transform(4.83365+x/77800,45.7578-z/111140)
               for x in [-1018,-876] for z in [260,334]]
    east,north = zip(*corners)
    for i in range(int(min(east)//500),int(max(east)//500)+1):
        for j in range(int(min(north)//500),int(max(north)//500)+1):
            name = raw / f'{i*5}-{j*5+5}.laz'
            with laspy.open(name,laz_backend=laspy.LazBackend.Lazrs) as cloud:
                for p in cloud.chunk_iterator(1000000):
                    keep = ((p.x>min(east))&(p.x<max(east))&
                            (p.y>min(north))&(p.y<max(north)))
                    if not keep.any():
                        continue
                    part = p[keep]
                    lon,lat = reverse.transform(np.asarray(part.x),np.asarray(part.y))
                    yield np.array([(lon-4.83365)*77800,(45.7578-lat)*111140,
                                    part.z,part.classification,part.intensity]).T


def survey():
    park = Park()
    park.apply_file(str(ROOT/'.geo/lyon.osm.pbf'),locations=True)
    x,z,y,kind,intensity = np.vstack(list(samples())).T
    # Candidate tree centres from the aerial crowns, additional to the
    # city inventory. Confirm canopy returns and measure height locally.
    trees = {}
    for X,Z in [(-972.5,317.9),(-973.5,324.5),(-946.3,322.2),(-927.2,318.7),(-885,265),
                (-982,327.5),(-997,329),(-1002.5,327)]:
        region = (x-X)**2+(z-Z)**2<1.6**2
        ground = np.median(y[region&(kind==2)])
        crown = y[region&((kind==4)|(kind==5))]-ground
        if not np.isfinite(ground) or (crown>3.5).sum()<300:
            raise ValueError(f'No measured crown at {X} {Z}')
        height = round(float(np.quantile(crown,.94)),1)
        # A dense vertical cluster below the canopy localises an off-centre
        # stem better than the crown peak. Reject broad or sparse returns.
        stem = region & (abs(y-ground-2)<.55)
        if stem.sum()>=20 and np.hypot(x[stem].std(),z[stem].std())<.75:
            X,Z = (float(np.median(c[stem])) for c in (x,z))
        tile = int(X//240)*1000+int(Z//240)
        trees.setdefault(tile,[]).append(['tree',round(X*10),round(Z*10),height,
                                          round(min(6,height*.65),1)])
    # The reflective metal seat, OSM 3698095600, is quite distinct in
    # the laser. The wood benches nearby are long and have dull returns.
    spot = (x+912.29)**2+(z-310.71)**2<.75**2
    floor = np.median(y[spot&(kind==2)])
    seat = spot&(y>floor+.18)&(y<floor+.65)&(intensity>17)
    if seat.sum()<4:
        raise ValueError('No metal seat in the classified cloud')
    chair = [round(float(np.mean(a[seat])),2) for a in (x,z)]
    # The inventory supplies the long axis of the two benches facing the
    # river, but not the side with the backrest. Compare upper vs lower
    # returns relative to the local ground plane, keeping their OSM IDs.
    bearings = {}
    for key,X,Z in [('-9051,3128',-905.81,313.49),('-9052,3032',-905.60,303.43)]:
        around = (abs(x-X)<1.9)&(abs(z-Z)<2)&(kind==2)
        region = (abs(x-X)<.6)&(abs(z-Z)<1)
        ground = cKDTree(np.column_stack([x[around],z[around]]))
        idx = ground.query(np.column_stack([x[region],z[region]]))[1]
        h = y[region]-y[around][idx]
        seat_x = x[region][(h>.3)&(h<.54)]
        back_x = x[region][(h>.64)&(h<.98)]
        if len(seat_x)>=4 and len(back_x)>=3:
            dx = seat_x.mean()-back_x.mean()
            if abs(dx)>.07:
                bearings[key] = 90 if dx>0 else 270
    print('Inferred bench azimuths',bearings)
    # The other five are interpretations using short raised clusters and
    # open ground by the paths. Unlike the centre seat they are not uniquely
    # identifiable from the point cloud. Angles are artistic throughout.
    chairs = [[*chair,-.32],[-970.7,319.05,2.88],[-929.71,316.58,.22],
              [-916.13,308.93,-.7],[-915.78,318.98,1.03],[-898.13,292.41,-.49]]
    # Digitised corners on the low-return gravel terrace, gate apron and
    # south viewing platform. Rings will be draped on the game's own TIN.
    gravel = [[-915.4,301.4],[-910,295.6],[-902.4,295.7],[-902.89,318.25],
              [-913.75,317.67],[-926.93,313.65]]
    apron = [[-994.9,312.05],[-977.1,317.08],[-977.75,322.43],
             [-986.8,325.55],[-993.8,323.84]]
    platform = [[-926.69,319.88],[-917.4,320.45],[-916.08,325.63],
                [-923.48,326.36],[-927.25,324.72]]
    # Lower shrubs beside the original OSM concrete approach. Distinguish
    # foliage from buildings and the geometry of the boundary fence.
    walk = np.array(park.lines['walk'])
    # Leave space for the full width of the coping on each boundary.
    planting = park.parcel.buffer(-1.32)
    beds = []
    probes = []
    for X in np.arange(walk[park.gate,0]+2,walk[-3,0],.85):
        centre = np.interp(X,walk[:,0],walk[:,1])
        for side in (-1,1):
            Z = centre+side*2.15
            if geo.contains_xy(planting,X,Z):
                probes.append((X,Z))
    # Two strips of vegetation on the south side of Place Abbé-Larue.
    # The laser predates Parc des Balmes. Do not restore the former parking
    # bays or infer a new road layout from the 2023 intensity image.
    for a,b in [((-1014,320),(-996,330)),((-984,328),(-981,327.25))]:
        probes.extend(np.linspace(a,b,round(np.linalg.norm(np.subtract(b,a))/.85)))
    for X,Z in probes:
        near = (x-X)**2+(z-Z)**2<.85**2
        heights = y[near&(kind==2)]
        if not len(heights):
            continue
        h = y[near&((kind==3)|(kind==4))]-np.median(heights)
        low = h[(h>.28)&(h<1.45)]
        if len(low)<3:
            continue
        beds.append([round(X,2),round(Z,2),round(float(np.quantile(low,.80)),2)])
    print(len(x),'returns,',sum(map(len,trees.values())),'trees,',len(beds),'shrubs,',
          int(seat.sum()),'chair returns at',chair)
    return dict(trees=trees,bearings=bearings,chairs=chairs,gravel=gravel,apron=apron,platform=platform,
                walk=park.lines['walk'],gate=park.gate,beds=beds)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    data = survey()
    path = ROOT/'src/map/squares-garden.js'
    text = ('// © OpenStreetMap contributors, Métropole de Lyon / CRAIG 2023.\n'
            '// Generated by scripts/geo/squares-garden.py.\nexport default '
            +json.dumps(data,separators=(',',':'))+'\n')
    if args.check:
        if path.read_text('utf8')!=text:
            raise SystemExit('Stale squares-garden.js')
    else:
        path.write_text(text,'utf8')
