"""Lyon, small archaeological and heritage sites. Run from repository root.

python -B scripts/geo/gardens.py [--check] [--fetch] [--refresh]
See gardens.md for the source register, dependencies and inference limits.
"""
import argparse
from pathlib import Path
import json
import os
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from lyon_sources import geo,osmium,xy
from lyon_survey import Transformer,laspy,np,raw,to_l93

CACHE = Path(os.environ.get('LYON_GARDENS','F:/lyon-work/squares'))
# Survey windows (x,z,half width,half depth). Local metric east/south axes.
SITES = dict(gaules=(-244,-1430,66,59),voraces=(79,-1574,30,30),
             rosa=(-123,-2526,38,38),souvenir=(1412,-2531,55,55),
             jean=(-456,-366,47,45))


class Atlas(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.lines = {k:[] for k in SITES}

    def way(self,w):
        if not w.tags or not w.nodes or not w.nodes[0].location.valid():
            return
        x,z = xy(w.nodes[0])
        for site,(a,b,dx,dz) in SITES.items():
            if abs(x-a)>2*dx or abs(z-b)>2*dz:
                continue
            line = [[round(n,2) for n in xy(pt)] for pt in w.nodes]
            if any(abs(u-a)<dx and abs(v-b)<dz for u,v in line):
                self.lines[site].append([w.id,dict(w.tags),line])


def atlas(refresh=False):
    p = CACHE/'sites.json'
    if refresh or not p.exists():
        osm = Atlas()
        osm.apply_file(str(ROOT/'.geo/lyon.osm.pbf'),locations=True)
        p.write_text(json.dumps(osm.lines),'utf8')
    return json.loads(p.read_text('utf8'))


def samples(site,refresh=False):
    path = CACHE/f'{site}.npy'
    if not refresh and path.exists():
        return np.load(path).T
    X,Z,dx,dz = SITES[site]
    reverse = Transformer.from_crs(2154,4326,always_xy=True)
    corners = [to_l93.transform(4.83365+x/77800,45.7578-z/111140)
               for x in [X-dx,X+dx] for z in [Z-dz,Z+dz]]
    east,north = zip(*corners)
    pts = []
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
                    pts.append(np.array([(lon-4.83365)*77800,(45.7578-lat)*111140,
                                         part.z,part.classification,part.intensity],'f').T)
    data = np.vstack(pts)
    np.save(path,data)
    return data.T


def memorial_leaves(fetch):
    """Use a separate, bounded cache for the small bronze and its base."""
    from mesh_tiles import MeshCity,Store
    city = MeshCity()
    target = Store(CACHE/'memorial',fetch,requests_limit=16)
    target.max_download = 12_000_000
    # Reuse the game's offline root indices. No change to its shared mesh cache.
    city.store = target
    leaves = sorted(set(city.candidates((1418,-2542),(1,0),12,168,181,reach=6)))
    for leaf in leaves:
        yield from city.parts(leaf)
    if fetch:
        print(len(leaves),'photomesh leaves,',target.downloaded,'new bytes')


class Survey:
    def __init__(self,name):
        from scipy.spatial import cKDTree
        x,z,self.h,self.k,self.intensity = samples(name)
        self.cloud = cKDTree(np.column_stack((x,z)))
        self.osm = {ref:(tags,line) for ref,tags,line in atlas()[name]}
        self.panels = []
        self.replaced = []
        self.aisles = []

    def clear(self,p,margin,centre=None):
        x,z = p
        for a,b,width in self.aisles:
            dx,dz = np.subtract(b,a)
            length = np.hypot(dx,dz)
            dx,dz = dx/length,dz/length
            u,v = x-a[0],z-a[1]
            along = u*dx+v*dz
            side = v*dx-u*dz
            if -.48<=along<=length+.6 and abs(side)<width+margin:
                # All rows of a fan must stay on the same side. Moving
                # individual vertices to their nearest bank can fold one
                # row over the stair opening at a sharp angle.
                sign = side if centre is None else (centre[1]-a[1])*dx-(centre[0]-a[0])*dz
                slide = (width+margin)*np.sign(sign)-side
                x,z = x-dz*slide,z+dx*slide
        return x,z

    def path(self,key):
        return self.osm[key][1]

    def heights(self,p,r=.4):
        return self.h[self.cloud.query_ball_point(p,r)]

    def masonry(self,line,width,base,limit=199):
        # Robust crown altitudes sampled along each wall. Reject tall
        # canopies, adjacent buildings and returns from the upper street.
        if isinstance(line,int):
            line = self.path(line)
            self.replaced.append(line)
        chain = geo.LineString(line).segmentize(1.7)
        points = []
        for p in chain.coords:
            p = self.clear(p,width/2)
            y = self.heights(p,min(.68,width*.45))
            y = y[(y<limit)&(y>base-2)]
            top = float(np.percentile(y,88)) if len(y)>2 else base
            points.append([*np.round(p,2),round(top,2)])
        self.panels.append([width,points])

    def stairs(self,key):
        tags,line = self.osm[key]
        return [line[0],line[-1],int(tags['step_count'])]


def gaules():
    s = Survey('gaules')
    # Keep both access flights and their lower approaches clear, even
    # when the generic treads are wider than the surveyed opening.
    for path,steps in [(1452995825,1452995827),(1452995829,1452995828)]:
        line = s.path(path)+s.path(steps)[1:]
        s.aisles.append((line[0],line[-1],1.38))
    # Only the surviving northern and western fans. Each section runs from
    # the arena towards the hill, with the real gate and stair gaps intact.
    fans = [
        [(-259.5,-1414.95,-267.4,-1414.35),(-260.5,-1419.2,-268.35,-1418.6),
         (-261,-1423.8,-268.7,-1424.6),(-260.94,-1427.8,-268.23,-1429.3),
         (-260.2,-1430.47,-267.2,-1433.05)],
        [(-260,-1431.3,-266.7,-1434.6),(-258.9,-1433.5,-264.25,-1437.8),
         (-257.72,-1435.5,-261.6,-1439.2)],
        [(-250.52,-1441.2,-255.6,-1451.15),(-247.5,-1441.85,-250.95,-1452.24),
         (-243.1,-1441.27,-244.65,-1452.3),(-239.9,-1440.5,-240.25,-1451.55),
         (-236.72,-1439.4,-237.7,-1450.85)],
        [(-234.62,-1438.53,-234.30,-1449.68),(-231.34,-1436.34,-230.3,-1448.2),
         (-227.17,-1432.66,-226.4,-1445.65),(-224.22,-1429.45,-222.35,-1440.36),
         (-222.31,-1427.3,-221.55,-1435.75)]]
    rows = []
    for fan in fans:
        centre = np.mean(np.asarray(fan).reshape(-1,2),axis=0)
        # Sample the washed stone benches in bands on the measured section.
        # These are eroded foundations, not rebuilt modern spectator seats.
        strips = []
        for t in np.linspace(0,1,7):
            line = []
            for a,b,c,d in fan:
                pt = np.array(s.clear((a+t*(c-a),b+t*(d-b)),.05,centre))
                h = s.heights(pt,.45)
                h = h[(h>190)&(h<198)]
                line.append([*pt.round(2),round(float(np.median(h)),2) if len(h) else None])
            strips.append(line)
        rows.append(strips)
    for way,width in [(1084482781,1.08),(1084482782,1.05),(1084482783,1.13),
                      (1084482787,.8),(1084482788,.89),(1084482789,.8),
                      (1084482790,.86),(1084482791,.84),(1084482794,.85),
                      (1084482795,.71),(1452995819,1.14),(1452995820,.82),
                      (1452995821,.81),(1452995822,.75),(1452995823,1.08),
                      (1452995824,.8)]:
        s.masonry(way,width,191)
    # The north-west vomitorium continues underneath the modern street.
    # Keep only the exposed stone, ending it before the pavement.
    for way,width in [(1084482784,1.46),(1084482786,1.72)]:
        line = s.path(way)
        visible = geo.LineString(line).intersection(geo.box(-280,-1456,-245,-1430))
        s.replaced.append(list(visible.coords))
        s.masonry(list(visible.coords),width,191)
    return dict(replace=s.replaced,stone=s.panels,fans=rows,
                walks=[s.path(ref) for ref in (1452995825,1452995829,1452995831)],
                arena=s.path(113289142),area=s.path(113289145))


def voraces():
    s = Survey('voraces')
    step = s.stairs(133953458)
    back = s.stairs(868352787)
    levels = []
    for p in step[:2]:
        alt = s.heights(p,.43)
        levels.append(round(float(np.median(alt)),2))
    if not 5.5<levels[0]-levels[1]<6.5:
        raise ValueError(f'Unexpected Voraces court levels {levels}')
    return dict(step=step,flight=back,levels=levels,court=s.path(197673569))


def rosa():
    s = Survey('rosa')
    # The longitudinal and transverse stone beams are legible in both
    # the flight and the orthophoto. Coordinates below are in the frame
    # of the garden boundary, in metres since its north-west corner.
    line = s.path(217776961)
    a,b = np.array(line[0]),np.array(line[-2])
    u = (b-a)/np.linalg.norm(b-a)
    v = np.array([-u[1],u[0]])
    axes = []
    for off in (.58,5.08,7.36,10.05):
        axis = []
        for pos in (.46,4.84,8.35,12.12,15.77):
            pt = a+pos*u+off*v
            high = s.heights(pt,.6)
            high = high[(high>246)&(high<249.8)]
            axis.append([*pt.round(2),round(float(np.percentile(high,73)),2) if len(high) else None])
        axes.append(axis)
    return dict(area=line,axes=axes)


def jean():
    s = Survey('jean')
    # Fit the surviving pointed arch from a vertical laser section.
    a = np.array([-467.25,-368.66])
    u = np.array([.923,.384])
    u /= np.linalg.norm(u)
    v = np.array([-u[1],u[0]])
    p = s.cloud.data-a
    l,r = p@u,p@v
    arch = []
    for t in np.linspace(.22,4.91,17):
        hit = s.h[(abs(l-t)<.15)&(abs(r)<.43)&(s.h>172.48)&(s.h<175.6)]
        if len(hit)<2:
            raise ValueError(f'No arch at {t}')
        arch.append([*np.round(a+u*t,2),round(float(np.percentile(hit,88)),2)])
    # Rib and apse wall axes digitised against the orthophoto and
    # filtered against the height sections, not the full church outlines.
    for width,line in [
        (1.03,[(-464.56,-382.74),(-441.28,-372.96)]),
        (1.31,[(-468.23,-374.59),(-467.06,-377.41),(-465.4,-376.9),(-464.45,-378.46),(-462.62,-377.85)]),
        (1.79,[(-461.27,-375.66),(-459.04,-374.86)]),
        (1.12,[(-470.06,-370.78),(-456.26,-365.2)]),
        (1.14,[(-464.49,-362.77),(-446.8,-357.05),(-445.16,-362.27)]),
        (1.16,[(-443.28,-363.75),(-441.85,-368.65)]),
        (.84,[(-457.3,-371.8),(-454.27,-370.74)]),
        (.89,[(-457.29,-363.65),(-456.24,-362.88)]),
        (.83,[(-474.32,-358.37),(-461.34,-353.13)]),
        (.95,[(-477.76,-345.65),(-467.52,-341.38),(-465.55,-346.93),
               (-462.29,-346.12),(-460.61,-351.09),(-463.06,-352.21)]),
        (.92,[(-474.5,-357.83),(-477.06,-350.32)])]:
        s.masonry(line,width,165,168)
    # Centre and radius of the apsidal depression by least squares on
    # points across the sharp height change around the curved portion.
    centre = np.array([-451.85,-367.15])
    points = []
    for t in np.linspace(-1.6,1.98,25):
        direct = np.array([np.cos(t),np.sin(t)])
        for k in np.arange(2.4,6,.1):
            pt = centre+direct*k
            h = s.heights(pt,.16)
            if len(h) and np.median(h)>165.65:
                points.append(pt)
                break
    if len(points)<20:
        raise ValueError('Missing apse')
    x,z = np.array(points).T
    X,Z,r2 = np.linalg.lstsq(np.column_stack((2*x,2*z,np.ones(len(x)))),x*x+z*z,rcond=None)[0]
    radius = np.sqrt(r2+X*X+Z*Z)
    if not 3.1<radius<5.4:
        raise ValueError(f'Apse radius {radius}')
    circle = [(X+(radius+.28)*np.cos(t),Z+(radius+.28)*np.sin(t))
              for t in np.linspace(-1.96,2.52,20)]
    s.masonry(circle,.83,165,168)
    return dict(arch=arch,stone=s.panels,apse=[round(X,2),round(Z,2),round(radius,2)],
                font=[-469.61,-351.28],area=s.path(88643315))


def souvenir(fetch):
    """Vertex-weld the 2023 sculpture, preserving the outer silhouette.

    The base itself will be fitted with circular steps. Remove the bare
    ground, keep a skirt underneath the figure and do not ship any photo.
    """
    import base64
    import zlib
    from scipy.spatial import cKDTree
    from squares import ambient,fs
    tris = []
    levels = []
    center = np.array([1423.98,168.12,-2542.08])
    for v,t,uv,image in memorial_leaves(fetch):
        q = v[t]-center
        x,y,z = q.mean(1).T
        radius = (x-z)**2/(2*5.7**2)+(x+z)**2/(2*4.5**2)
        keep = (y>.22)&(radius<1)
        if not keep.any():
            continue
        tris.extend(q[keep])
        h,w = image.shape[:2]
        # Sample between each corner and the centroid, not the bleed
        # colour around the outer edge of the source atlas.
        tex = uv[t[keep]]
        u,r = (.5*(tex+tex.mean(1,keepdims=True))).transpose(2,0,1)
        bgr = image[np.clip((r*h).astype(int),0,h-1),np.clip((u*w).astype(int),0,w-1)]
        levels.extend(np.median(bgr@[.114,.587,.299],axis=1))
    verts,tri = np.unique(np.rint(np.array(tris).reshape(-1,3)*100),axis=0,return_inverse=True)
    faces = tri.reshape(-1,3)
    faces = faces[(np.diff(np.sort(faces),axis=1)>0).all(1)]
    verts,faces = fs.simplify(verts/100,faces,target_count=3900,agg=4,preserve_border=True)
    # At the bottom only, pull the open scan boundary into the plinth.
    edges = np.sort(np.vstack([faces[:,[0,1]],faces[:,[0,2]],faces[:,[1,2]]]),axis=1)
    pairs,counts = np.unique(edges,axis=0,return_counts=True)
    seam = np.unique(pairs[counts==1])
    verts[seam[verts[seam,1]<.85],1] = -.12
    verts = np.rint(verts*100).astype('i')
    tri = verts[faces]
    faces = faces[np.any(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),1)]
    if not 3000<=len(faces)<=4400 or len(verts)>65535 or not 870<verts[:,1].max()<1020:
        raise ValueError('Incomplete Souvenir monument')
    # Subtract a neighbourhood median. Keep only the carving contrast,
    # suppressing most of the lighting direction of the aerial photograph.
    raw = cKDTree(np.asarray(tris).mean(1))
    _,near = raw.query(verts[faces].mean(1)/100,k=37)
    tones = np.asarray(levels)[near]
    detail = (tones[:,0]-np.median(tones,axis=1))*.045
    relief = ambient(verts[faces]/100)
    shade = np.clip(np.round(6+detail-relief),0,9).astype('B')
    packet = verts.astype('<i2').tobytes()+faces.astype('<u2').tobytes()+shade.astype('B').tobytes()
    print('Souvenir:',len(verts),'vertices,',len(faces),'triangles')
    s = Survey('souvenir')
    laser_top = np.percentile(s.heights(center[[0,2]],3.7),99)
    stairs = s.stairs(1282727499)
    rise = np.median(s.heights(stairs[0],.3))-np.median(s.heights(stairs[1],.3))
    if abs(laser_top-center[1]-verts[:,1].max()/100)>.35 or not 1.4<rise<2.1:
        raise ValueError(f'Souvenir height disagreement, laser top {laser_top}, stair rise {rise}')
    return dict(center=center.tolist(),v=len(verts),t=len(faces),stairs=stairs,
                data=base64.b64encode(zlib.compress(packet,9)).decode('ascii'))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--refresh',action='store_true',help='rebuild cropped OSM and LiDAR caches')
    parser.add_argument('--fetch',action='store_true',help='allow up to 12 MB for the Souvenir monument')
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True,parents=True)
    if args.refresh:
        atlas(refresh=True)
        for site in SITES:
            samples(site,refresh=True)
    result = dict(gaules=gaules(),voraces=voraces(),rosa=rosa(),jean=jean(),
                  souvenir=souvenir(args.fetch))
    text = ('// © OpenStreetMap contributors, Métropole de Lyon / CRAIG 2023.\n'
            '// Generated by scripts/geo/gardens.py.\nexport default '
            +json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')
    path = ROOT/'src/map/gardens.js'
    if args.check:
        if path.read_text('utf8')!=text:
            raise SystemExit('Stale gardens.js')
    else:
        path.write_text(text,'utf8')
    print(len(text),'characters')
