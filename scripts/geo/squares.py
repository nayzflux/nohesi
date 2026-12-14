"""Compile three surveyed Lyon monuments, the Terreaux water axis and café terraces.

Run from the repo root after the orthophoto cache is complete:
    python -B scripts/geo/squares.py [--check]

Uses LYON_CITYGML, the 10 cm 2023 overview from ortho.py and the optional
library path LYON_LANDMARK_LIB for fast-simplification 0.2.0. Other packages
are NumPy, Shapely 2.1, SciPy, OpenCV 4.12 and pyproj. No network access.

Métropole de Lyon, CityGML 2018 and orthophoto 2023 (Licence Ouverte 2.0).
The 15 flush fountains date from the 2019 redesign, absent in CityGML.
https://mairie1.lyon.fr/actualite/quartiers/place-des-terreaux-une-renovation-progressive
"""
import argparse
import base64
import json
import os
import re
import sys
import zlib

from facade_common import CITYGML, ROOT, WORK, local

sys.path.append(os.environ.get('LYON_LANDMARK_LIB', str(WORK.parent/'landmark/lib')))
sys.path.append(str(ROOT/'scripts'))
from roof_source import Patch, cv, np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import shapely as sh
import fast_simplification as fs


# The fourth field is the elevation of the continuous outer foot of each
# object in the survey. Some inner pieces extend down into the foundations.
MODELS = [
    ('bartholdi','LYON_1ER_2018/03_FONTAINE_BARTHOLDI.gml',9500,169.813),
    ('jacobins','LYON_2EME_2018/04_FONTAINE_JACOBINS.gml',10800,167.390),
    ('bellecour','LYON_2EME_2018/01_STATUE_LOUIS_XIV.gml',1904,167.500),
]
OUT = ROOT/'src/map/squares.js'


def load(path):
    rings = re.findall(rb'<gml:posList[^>]*>(.*?)</gml:posList>', path.read_bytes(), flags=re.S)
    triangles = []
    for ring in rings:
        v = np.fromstring(ring,sep=' ').reshape(-1,3)
        if len(v)<3:
            continue
        if not np.allclose(v[0],v[-1],rtol=0,atol=.001) or len(v)>5:
            raise ValueError(f'Unsupported polygon in {path.name}')
        for k in range(1,len(v)-2):
            triangles.extend([v[0],v[k],v[k+1]])
    raw = np.asarray(triangles)
    x,z = local(raw[:,0],raw[:,1])
    v,t = np.unique(np.round(np.column_stack([x,raw[:,2],z]),3),axis=0,return_inverse=True)
    return v,t.reshape(-1,3).astype('i')


def foundations(v,t,y):
    # Closed lower edges also define the footprint used in the contact test.
    # Do this before simplification, retaining the indented bronze side groups.
    edges = np.vstack([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]])
    low = np.all(abs(v[edges,1]-y)<.013,axis=1)
    lines = sh.union_all(sh.linestrings(v[edges[low]][:,:,[0,2]]))
    p = sh.union_all(sh.get_parts(sh.polygonize(sh.get_parts(lines))))
    if p.geom_type!='Polygon' or p.area<20:
        raise ValueError('Missing plinth')
    return np.array(p.simplify(.023).exterior.coords)[:-1]


def colours(model,v,t,foot):
    # Classify connected pieces before decimation. A bronze hoof and the
    # stone rim can be at exactly the same elevation.
    a,b = t[:,[0,1,2]].ravel(),t[:,[1,2,0]].ravel()
    graph = coo_matrix((np.ones(len(a)),(a,b)),shape=(len(v),len(v)))
    _,pieces = connected_components(graph,directed=False)
    base = pieces[np.argmin(abs(v[:,1]-foot))]
    x = v[t]
    m = x.mean(axis=1)
    y = m[:,1]
    normal = np.cross(x[:,1]-x[:,0],x[:,2]-x[:,0])
    area = np.linalg.norm(normal,axis=1)
    flat = abs(normal[:,1])>.965*area
    tag = pieces[t[:,0]]
    paint = np.where(flat,1,0)
    if model=='bellecour':
        paint[:] = np.where(flat,10,np.where(y>172.22,11,9))
        # The two river allegories sit either side of the marble pedestal.
        paint[tag!=base] = 3
    elif model=='bartholdi':
        paint[tag!=base] = 3
        paint[(tag==base)&flat&(y>170.62)] = 2
    else:
        paint[:] = np.where(flat,7,6)
        paint[(y<168.27)&~flat] = 8
        paint[(y>174)&~flat] = 2
    return paint


def ambient(x):
    # Bake soft contact tones from the surrounding relief, independent of
    # the sun. Sample from above at eight azimuths in a 7 cm depth atlas.
    m = x.mean(1)
    origin = m.mean(0)
    points = np.vstack([m,x.reshape(-1,3)])-origin
    weights = np.zeros(len(m))
    for angle in np.arange(8)*np.pi/4:
        c,s = np.cos(angle),np.sin(angle)
        depth = points @ np.array([.8*c,.6,.8*s])
        uv = points @ np.array([[-s,-.6*c],[0,.8],[c,-.6*s]])
        u,v = np.rint((uv-uv.min(0))/.07).astype(int).T
        grid = np.full((v.max()+1,u.max()+1),-100,'f')
        np.maximum.at(grid,(v,u),depth)
        visible = cv.dilate(grid,np.ones((3,3),'B'))[v,u][:len(m)]
        weights += np.clip((visible-depth[:len(m)]-.18)/.5,0,1)
    return np.clip(np.round(weights/2.5),0,3).astype('i')


def packet(model,path,count,foot):
    v,t = load(CITYGML/path)
    base = foundations(v,t,foot)
    center = (v.max(0)+v.min(0))/2
    center[1] = foot
    center = np.round(center,2)
    paint = colours(model,v,t,foot)
    if len(t)>count:
        # Keep the seam of each piece. Otherwise the slender horse legs
        # tend to open up and the outside edge of the basins can fold.
        prev = v[t].mean(axis=1)
        v,t = fs.simplify(v,t,target_count=count,agg=5,preserve_border=True)
        paint = paint[cKDTree(prev).query(v[t].mean(axis=1))[1]]
    v = np.rint((v-center)*200).astype('i')
    xyz = v[t]
    normal = np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    keep = (normal!=0).any(1)
    t = t[keep]
    paint = paint[keep]
    # Test the simplified triangles, not their source neighbours. A near
    # match beside the rim must never turn a vertical side into water.
    planes = {'jacobins':[167.602,168.31], 'bartholdi':[170.089,171.486]}
    for level in planes.get(model,[]):
        y = v[t,1]/200 + center[1]
        paint[np.max(abs(y-level),axis=1)<.018] = 12
    shade = ambient(v[t]/200)
    color = paint*4+shade
    if model!='bellecour':
        water_area = abs(normal[keep][paint==12,1]).sum()/80000
        if water_area<175:
            raise ValueError(f'{model}: only {water_area} m² of water')
    if len(v)>65535 or abs(v).max()>32767:
        raise ValueError('Overflow')
    body = v.astype('<i2').tobytes()+t.astype('<u2').tobytes()+color.astype('B').tobytes()
    data = base64.b64encode(zlib.compress(body,9)).decode('ascii')
    print(model,len(v),'vertices',len(t),'faces',len(data),'bytes')
    def coords(ring):
        return np.rint((ring-center[[0,2]])*100).astype(int).tolist()
    hull = np.asarray(sh.MultiPoint(base).convex_hull.simplify(.10).exterior.coords)[:-1]
    return dict(center=center.tolist(),foot=coords(base),hull=coords(hull),
                vertices=len(v),faces=len(t),data=data)


def microjets(center):
    # Fit the 15 surveyed roundels to a single regular row. A few dark
    # openings are partly obscured by spray and a shadow at the east end.
    x,_,z = center
    patch = Patch(np.array([[x-64,z+5],[x+65,z+35]]),.1,pad=0)
    gray = cv.cvtColor(patch.get(),cv.COLOR_BGR2GRAY)
    circles = cv.HoughCircles(cv.GaussianBlur(gray,(5,5),0),cv.HOUGH_GRADIENT,
        1,44,param1=55,param2=14,minRadius=15,maxRadius=23)
    if circles is None:
        raise ValueError('Missing Terreaux row')
    candidates = circles[0,:,:2]*.1 + patch.start
    best = None
    for a in candidates:
        for b in candidates:
            if b[0]-a[0]<50:
                continue
            n = round(np.linalg.norm(b-a)/5.94)
            pitch = (b-a)/n
            slots = np.arange(15)
            target = a+slots[:,None]*pitch
            d,k = cKDTree(candidates).query(target)
            use = d<.96
            if use.sum()<10:
                continue
            score = (int(use.sum()),-float(d[use].sum()),-float(a[0]))
            if best is None or score>best[0]:
                best = (score,slots[use],candidates[k[use]])
    if best is None:
        raise ValueError('Terreaux survey mismatch')
    _,i,points = best
    pitch,start = np.polyfit(i,points,1)
    if not (5.7<np.linalg.norm(pitch)<6.2):
        raise ValueError('Unexpected Terreaux spacing')
    print(len(i),'observed centres; fitted line',start,pitch)
    return [*np.round(start,2).tolist(),*np.round(pitch,3).tolist()]


def terraces(axis):
    """Measure rows of market umbrellas between the Terreaux jets and the cafés.

    The pale canvas forms bright rectangles in the orthophoto. Fit a grid
    of 5–6 m square shades within each rectangle, joining the singletons
    when the passage between rows shows up as a hairline of dark paving.
    """
    x,z,dx,dz = axis
    patch = Patch(np.array([[x-25,z-45],[x+110,z+26]]),.10,pad=0)
    orient = np.array([[dx,-dz],[dz,dx]])/np.hypot(dx,dz)
    pixel = np.array([[0,0],[1,0],[0,1]])
    offset = np.array([120,360])
    world = (pixel-offset)*.1@orient.T + [x,z]
    transform = cv.getAffineTransform(pixel.astype('f'),((world-patch.start)/.1).astype('f'))
    image = cv.warpAffine(patch.get(),transform,(1100,430),flags=cv.WARP_INVERSE_MAP|cv.INTER_LINEAR)
    gray = cv.cvtColor(image,cv.COLOR_BGR2GRAY)
    mask = cv.morphologyEx(cv.inRange(gray,202,255),cv.MORPH_OPEN,np.ones((4,4),'B'))
    _,_,stats,_ = cv.connectedComponentsWithStats(mask)
    groups = []
    for l,t,w,h,area in sorted(stats[1:].tolist(),key=lambda s:s[1]):
        cols,rows = round(w/54),round(h/54)
        if not (1<=cols<=3 and 1<=rows<=2 and area>.80*w*h and
                45<=w/cols<=60 and 45<=h/rows<=60):
            continue
        upper = next((g for g in groups if g[4]==cols and g[5]==1 and
                     abs(g[0]-l)<5 and 0<=t-g[1]-g[3]<12),None)
        if upper is None:
            groups.append([l,t,w,h,cols,rows])
        else:
            upper[3] = t+h-upper[1]
            upper[5] += rows
    if not groups or any(g[5]!=2 for g in groups):
        raise ValueError('Unexpected Terreaux terrace layout')
    print(len(groups),'terraces;',sum(g[4]*g[5] for g in groups),'parasols')
    return [[int(l-offset[0]),int(t-offset[1]),w,h,cols,rows]
            for l,t,w,h,cols,rows in sorted(groups)]


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    data = {model:packet(model,*params) for model,*params in MODELS}
    data['axis'] = microjets(data['bartholdi']['center'])
    data['terraces'] = terraces(data['axis'])
    text = ('// Métropole de Lyon, CityGML 2018 / orthophoto 2023. Generated by scripts/geo/squares.py.\n'
            'export default '+json.dumps(data,separators=(',',':'))+'\n')
    if args.check:
        if OUT.read_text('utf8')!=text:
            raise SystemExit('Stale squares.js')
    else:
        OUT.write_text(text,'utf8')
