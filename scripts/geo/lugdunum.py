"""Survey the Lugdunum theatres from the shared 2023 orthophoto, LAS and OSM."""
import json
import argparse
import os
from pathlib import Path
import sys

sys.path[:0] = ['scripts', '.geo/lib']
from roof_source import RAW, LAMBERT, Patch, cv, metres, np

WORK = Path(os.environ.get("LYON_LUGDUNUM", "F:/lyon-work/lugdunum"))
BOUNDS = np.array([[-1240, -440], [-940, -25]])


def survey():
    from lyon_sources import xy, osmium
    class Site(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.rows = []

        def way(self, w):
            if not w.tags or not w.nodes or not w.nodes[0].location.valid():
                return
            x, z = xy(w.nodes[0])
            if not (-1320 < x < -860 and -530 < z < 40):
                return
            points = [[round(a, 2), round(b, 2)] for a, b in
                      (xy(n) for n in w.nodes if n.location.valid())]
            self.rows.append([w.id, dict(w.tags), points])

    WORK.mkdir(exist_ok=True, parents=True)
    if not (WORK / 'osm.json').exists():
        site = Site()
        site.apply_file('.geo/lyon.osm.pbf', locations=True)
        (WORK / 'osm.json').write_text(json.dumps(site.rows))
    patch = Patch(BOUNDS, .25, 0)
    image = patch.get()
    cv.imwrite(str(WORK / 'photo.jpg'), image)
    for x in range(-1240, -940, 20):
        for z in range(-440, -25, 20):
            col, row = patch.pixel([x,z])
            cv.circle(image,(col,row), 2,(0,100,255),-1)
            if z == -440:
                cv.putText(image, str(x), (col,18), 0,.4,(160,255,255))
            if x == -1240:
                cv.putText(image, str(z), (2,row), 0,.4,(160,255,255))
    cv.imwrite(str(WORK / 'grid.jpg'), image)
    print('Lambert survey bounds', metres(BOUNDS, LAMBERT))


def points():
    import laspy
    path = WORK/'cloud.npy'
    if path.exists():
        return np.load(path, mmap_mode='r')
    local = np.array([[-1220,-315],[-1220,-50],[-955,-315],[-955,-50]])
    grid = metres(local, LAMBERT)
    m,b = np.linalg.lstsq(grid-grid.mean(0),local-local.mean(0),rcond=None)[0], grid.min(0)
    c = local.mean(0)-grid.mean(0)@m
    assert np.abs(grid@m+c-local).max()<.01
    west,north = np.floor(b/500).astype(int)
    east,south = np.ceil(grid.max(0)/500).astype(int)
    arr=[]
    for row in range(north,south):
        for col in range(west,east):
            file=RAW / f'{col*5}-{-row*5}.laz'
            print(file,flush=True)
            with laspy.open(file,laz_backend=laspy.LazBackend.Lazrs) as cloud:
                for p in cloud.chunk_iterator(1_000_000):
                    area=(p.X>=b[0]*100)&(p.X<=grid[:,0].max()*100)&(p.Y<=-b[1]*100)&(p.Y>=-grid[:,1].max()*100)
                    if not area.any():continue
                    coords=np.c_[p.X[area]*.01,p.Y[area]*-.01]@m+c
                    arr.append(np.c_[coords,p.Z[area]*.01,np.asarray(p.classification)[area]].astype('f'))
    arr=np.concatenate(arr)
    np.save(path,arr)
    return arr


START=np.array([-1170,-315])
STOP=np.array([-959,-55])
SCALE=5


def grid():
    path=WORK/'surface.npy'
    if path.exists():
        return np.load(path)
    cloud=points()
    x,z,y,kind=cloud.T
    valid=(x>=START[0])&(z>=START[1])&(x<STOP[0])&(z<STOP[1])&np.isin(kind,[1,2,6,8])
    col,row=((cloud[valid,:2]-START)*SCALE).astype(int).T
    out=np.zeros((STOP-START)[::-1]*SCALE,dtype='f')
    np.maximum.at(out,(row,col),y[valid])
    interpolated=cv.inpaint(out,np.uint8(out==0),1.5,cv.INPAINT_NS)
    dem=cv.medianBlur(interpolated,3)
    dz,dx=np.gradient(dem)
    lin=np.clip((dem-242)*4,0,255).astype('uint8')
    view=cv.applyColorMap(lin,cv.COLORMAP_TURBO)
    light=np.clip(1+(dx+dz)*1.1,.25,1.3)
    cv.imwrite(str(WORK/'lidar.jpg'),np.uint8(np.clip(view*light[...,None],0,255)))
    np.save(path,dem)
    return dem


SITES = [
    ('theatre', -1072.6, -215.2, 16.5, 15, 32, 25),
    ('odeon', -1078.9, -97, 8, 11, 19, 16),
]


def bowl(dem, site):
    """Fit the centre and the radii, not the outlines of the temporary stage.

    Start inside OSM ways 88526502 and 88526506. Bearings follow the long
    axis of each permanent stage. Samples across a stone tread at constant
    radius have almost the same height, except where an aisle is cut.
    """
    from scipy.ndimage import map_coordinates
    from scipy.optimize import least_squares
    from scipy.signal import find_peaks
    name,x,z,yaw,rmin,rmax,count=site
    large=name=='theatre'

    def polar(x,z,angles,rad):
        a=np.radians(yaw+180-angles)[:,None]
        X,Z=x+np.cos(a)*rad,z+np.sin(a)*rad
        return map_coordinates(dem,[(Z-START[1])*SCALE-.5,(X-START[0])*SCALE-.5],order=1)

    arc=np.arange(-66,67,2.)
    def residual(q):
        y=polar(*q,arc,np.arange(rmin,rmax,.08))
        return (y-np.median(y,axis=0)).ravel()

    solution=least_squares(residual,[x,z],loss='soft_l1',f_scale=.1,diff_step=1e-5)
    X,Z=solution.x
    print(name,'centre',solution.x.round(3))
    radius=np.arange(0,35,.05)
    median=np.median(polar(X,Z,arc,radius),axis=0)
    steps=find_peaks(np.gradient(median),height=.018,distance=11)[0]
    seats=radius[steps]
    seats=seats[seats>rmin-.5][:count]
    assert len(seats)==count and (np.abs(np.diff(seats)-.75)<.14).all()
    angles=np.arange(-90,91,.5)
    tops=polar(X,Z,angles,seats+.42)
    base=polar(X,Z,angles,seats-.22)
    heights=np.median(tops,axis=0)
    rows=[]
    for r,y,q,b in zip(seats,heights,tops.T,base.T):
        # A long run of surviving treads. Bridge short gaps where a flight
        # of narrower steps cuts the seats. Do not join isolated rubble.
        valid=(abs(q-y)<.23)&(q-b>.14)
        runs=np.flatnonzero(np.diff(np.r_[False,valid,False])).reshape(-1,2)
        runs=[(a,b) for a,b in runs if b-a>4]
        a,b=max(runs,key=lambda t:t[1]-t[0])
        for l,h in reversed(runs):
            if a-10<h<a:a=l
        for l,h in runs:
            if b<l<b+10:b=h
        # A low step on either side of the central entrance survives even
        # where its middle is buried. Use both long runs if they bracket it.
        if a>179 or b<181:
            a,b=runs[0][0],runs[-1][1]
        start,end=[round(angles[k]/3)*3 for k in (a,b-1)]
        assert start<-35 and end>35
        rows.append([round(float(r),2),round(float(y),2),start,end])
    print(name,rows)
    plan=dict(x=round(float(X),3),z=round(float(Z),3),yaw=yaw,rows=rows)
    if not large:
        # Head of the Odeon's stone outer shell. Detect surviving wall
        # fragments only. Smoothing across a vomitorium would close it.
        angle=np.arange(-76,73)
        R=np.arange(31,37.6,.1)
        crown=polar(X,Z,angle,R)
        wall=crown[:,(R>=32.7)&(R<=35.9)]
        p=np.percentile(wall,85,axis=1)
        # Leaf returns on the eastern end are far above the surviving rim.
        ok=p<=np.percentile(p,75)+1.2
        p=np.interp(angle,angle[ok],p[ok])
        plan['wall']=[round(float(t),1) for t in p]
    return plan


def museum(dem):
    a,b=([-1082,-302],[-970,-240])
    window=Patch(np.array([a,b]),.1,0)
    photo=window.get()
    l,t=(a-START)*SCALE
    r,d=(b-START)*SCALE
    heights=dem[t:d,l:r]
    light=np.clip(138+np.gradient(heights,axis=0)*185,0,255)
    view=cv.resize(cv.cvtColor(light.astype('uint8'),cv.COLOR_GRAY2BGR),(window.w,window.h))
    for img,label in [(view,'relief'),(photo,'ortho')]:
        for x in range(-1080,-970,5):
            for z in range(-300,-240,5):
                p=window.pixel([x,z])
                cv.circle(img,p,1,(0,100,255),-1)
                if z==-300:cv.putText(img,str(x),p,0,.35,(0,255,255))
                if x==-1080:cv.putText(img,str(z),p,0,.35,(0,255,255))
        cv.imwrite(str(WORK/f'museum-{label}.jpg'),img)


def audit(dem, plan):
    """Resample the same survey off the fit rays. Include imperfect stone and rubble."""
    from scipy.ndimage import map_coordinates
    errors = []
    for r, y, start, end in plan['rows']:
        a = np.radians(180+plan['yaw']-np.arange(start+.75, end, 1.5))
        x, z = plan['x']+(r+.5)*np.cos(a), plan['z']+(r+.5)*np.sin(a)
        actual = map_coordinates(dem, [(z-START[1])*SCALE-.5, (x-START[0])*SCALE-.5], order=1)
        errors.extend(np.abs(actual-y))
    print(len(errors), 'tread samples, absolute error in cm at p50, p90, p99',
          (100*np.percentile(errors, [50, 90, 99])).round(1))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    output=parser.add_mutually_exclusive_group()
    output.add_argument('--write',action='store_true')
    output.add_argument('--check',action='store_true',help='Check the committed profiles against the local survey')
    parser.add_argument('--museum',action='store_true')
    args=parser.parse_args()
    if not (WORK/'grid.jpg').exists():
        survey()
    dem=grid()
    if args.museum:
        museum(dem)
        sys.exit()
    print('LiDAR heights',np.percentile(dem,[0,10,50,90,100]))
    data=[bowl(dem,site) for site in SITES]
    for plan in data:
        audit(dem, plan)
    target=Path('src/map/lugdunum.js')
    content=('// scripts/geo/lugdunum.py --write. Grand Lyon / CRAIG 2023 LiDAR.\n'
             'export default '+json.dumps(data,separators=(',',':'))+'\n')
    if args.check and content!=target.read_text(encoding='utf8'):
        raise SystemExit('Survey output differs from src/map/lugdunum.js')
    if args.write:
        target.write_text(content,encoding='utf8')
