"""Cross-sections of Fourvière tower and Quatre-Vents. No point cloud at runtime.

The 2018 CityGML is authoritative for the axes, deck plan and lookout.
Use the much denser 2023 survey to measure the ironwork and walking surface.
"""
import argparse
import json
from pathlib import Path
import re
import sys
from facade_common import CITYGML, ROOT, local
sys.path.insert(0, str(ROOT/'scripts'))
from lyon_survey import Transformer, laspy, np, raw, to_l93
from shapely import LineString, Polygon, union_all


def gml(site):
    source = (CITYGML/'LYON_5EME_2018'/(site+'.gml')).read_bytes()
    chunks = re.findall(rb'<gml:posList[^>]*>(.*?)</gml:posList>',source,re.S)
    rings = np.array([np.fromstring(v,sep=' ').reshape(-1,3)[:-1] for v in chunks])
    assert rings.shape[1:] == (3,3)
    x,z = local(rings[:,:,0].ravel(),rings[:,:,1].ravel())
    return np.stack((x,z,rings[:,:,2].ravel()),axis=1).reshape(-1,3,3)


def scan(site,x,z,dx,dz):
    path = ROOT/'.geo'/(site+'.npy')
    if not path.exists():
        corners = [to_l93.transform(4.83365+a/77800,45.7578-b/111140)
                   for a in (x-dx,x+dx) for b in (z-dz,z+dz)]
        east,north = zip(*corners)
        points = []
        tr = Transformer.from_crs(2154,4326,always_xy=True)
        for i in range(int(min(east)//500), int(max(east)//500)+1):
            for j in range(int(min(north)//500), int(max(north)//500)+1):
                name = raw/f'{i*5}-{j*5+5}.laz'
                with laspy.open(name,laz_backend=laspy.LazBackend.Lazrs) as cloud:
                    for part in cloud.chunk_iterator(1000000):
                        keep = ((part.x>min(east))&(part.x<max(east))&
                                (part.y>min(north))&(part.y<max(north)))
                        if not keep.any():
                            continue
                        p = part[keep]
                        lon,lat = tr.transform(np.asarray(p.x),np.asarray(p.y))
                        points.append(np.array([(lon-4.83365)*77800,(45.7578-lat)*111140,
                                                p.z,p.classification,p.intensity],'f').T)
        np.save(path,np.vstack(points))
    return np.load(path)[:,:3].T.astype('d')


def peak(x,step=.05):
    hist,bins = np.histogram(x,np.arange(np.min(x)-step*2,np.max(x)+step*3,step))
    return bins[np.argmax(np.convolve(hist,[1,2,3,2,1],'same'))]+step*.5


def profile():
    t = gml('63_TOUR_METALLIQUE').reshape(-1,3)
    terrace = np.unique(t[abs(t[:,2]-304.29)<.08,:2],axis=0)
    # Fourth-order direction statistic of the corners of a square.
    m = terrace-terrace.mean(0)
    yaw = np.angle(-np.mean((m[:,0]+1j*m[:,1])**4))*.25
    c,s = np.cos(yaw),np.sin(yaw)
    axis = np.array([[c,-s],[s,c]])
    assert -.19 < yaw < -.15
    x,z,y = scan('fourtower',-878,-680,17,17)
    m = (y>312)&(y<347)
    u,v = (np.stack((x,z),axis=-1)@axis).T
    # The median is biased by asymmetrical dishes. Estimate the centre from
    # corresponding 2–98% edges on both sides of several clean sections.
    def centre(a):
        return np.median([np.percentile(a[m & (abs(y-h)<.52)],[2,98]).mean()
                          for h in (318,328.5,333.6,338.7,343.75)])
    X,Z = centre(u),centre(v)
    u,v = u-X,v-Z
    x0,z0 = np.array([X,Z])@axis.T
    r = np.maximum(abs(u),abs(v))
    # Search for repeated horizontal decks within their measured storey.
    sections = []
    for h in (301.5,305,312,318,323.5,328.5,333.5,338.5,343.5,352.8,358,360,361,367):
        sel = (abs(y-h)<(.53 if h>=358 else .95))&(r<11)
        level = peak(y[sel],.08)
        w = r[(abs(y-level)<.28)&(r<10.5)]
        if h<302 or h>350:
            width = np.percentile(w,96)
        else:
            width = peak(w[(w>1.8)&(w<6)])
        sections.append([round(float(level),2),round(float(width),2)])
    assert all(1.6<r<6 for h,r in sections[1:9])
    assert np.all(np.diff(np.array(sections)[1:9,1])<.04)
    return dict(origin=[round(float(i),3) for i in (x0,z0)],angle=round(float(yaw),6),
                stages=sections,apex=round(float(y[r<2].max()),2))

def bridge():
    way = gml('09_PASSERELLE_4_VENTS')
    assert len(way)==1125, 'Check CityGML component order for this release'
    steel = way[115:746,:,:2].reshape(-1,2)
    origin = steel.mean(0)
    _,_,vectors = np.linalg.svd(steel-origin,full_matrices=False)
    along = vectors[0]*np.sign(vectors[0,0])
    basis = np.array([along,[-along[1],along[0]]])
    deck = (way[:115,:,:2]-origin)@basis.T
    outline = union_all([Polygon(t).buffer(0) for t in deck]).buffer(.015).buffer(-.015)
    pier = (way[746:758,:,:2]-origin)@basis.T
    x,z,y = scan('fourvent',-1115,-594,89,40)
    u,v = ((np.stack([x,z],axis=1)-origin)@basis.T).T
    # Match the rail tops, ignoring sparse tree returns, to centre the plan.
    keep = (abs(u)<33)&(abs(u)>7)&(abs(v)<2.5)&(abs(y-280.74-u*.006)<.14)
    ctr = .5*(peak(v[keep&(v<0)])+peak(v[keep&(v>0)]))
    def section(t):
        a,b,c,d = outline.intersection(LineString([(t,-20),(t,16)])).bounds
        return b,d
    off = np.mean([np.mean(section(t)) for t in [-24,-8,14,30]])-ctr
    # Recover ramp levels even where the high canopy is the dominant return.
    # Predict with NGF range of the original model and clip on a narrow band
    # around the dominant horizontal surface.
    samples = []
    steps = [-48,-44,-40,-37,-34.42,-27,-20,-12,-6,-2]
    steps += np.arange(-1.75,6.01,.25).tolist()
    steps += [10,16,24,31,37.62,40,43,46,49,52,55,58,61,64,67,70]
    for t in steps:
        a,b = section(t)
        mid = .5*(a+b)-off if abs(t)>38 else 0
        pred = 279.7+.0069*t+max(0,t-39)*.033
        h = y[(abs(u-t)<1.4)&(abs(v-mid)<1.35)&(abs(y-pred)<.56)]
        assert len(h)>40,(t,len(h))
        mode = peak(h)
        level = np.median(h[abs(h-mode)<.102])
        samples.append([t,a-off,b-off,level])
    samples = np.array(samples)
    # The upper sheet is perforated where the railing shares the lookout's
    # edge. Fit its circular segment to the exterior, rejecting those notches.
    arc = (samples[:,0]>-2)&(samples[:,0]<6)
    u0,v0 = samples[arc,:2].T
    fit = np.ones(len(u0),bool)
    for _ in range(3):
        M = np.column_stack((2*u0,2*v0,np.ones(len(u0))))
        a,b,d = np.linalg.lstsq(M[fit],(u0*u0+v0*v0)[fit],rcond=None)[0]
        radius = np.sqrt(d+a*a+b*b)
        fit = abs(np.hypot(u0-a,v0-b)-radius)<.10
    assert 3.75<radius<5
    samples[arc,1] = b-np.sqrt(radius**2-(u0-a)**2)
    # A robust quadratic through the middle height samples removes 1–2 cm
    # of laser quantisation noise, retaining the subtle arch over the pier.
    keep = (samples[:,0]>=-34.42)&(samples[:,0]<=37.62)
    poly = np.polyfit(samples[keep,0],samples[keep,3],2)
    samples[keep,3] = np.polyval(poly,samples[keep,0])
    check = (abs(v)<1.3)&(abs(u)<33)&(abs(y-279.71-u*.007)<.18)
    error = abs(np.polyval(poly,u[check])-y[check])
    print('Deck laser inliers',len(error),'median/p95 cm',
          (np.percentile(error,[50,95])*100).round(2).tolist())
    assert np.percentile(error,95)<.075
    pier = pier.reshape(-1,2)
    pier[:,1] -= off
    block = [*pier.min(0),*pier.max(0),way[746:758,:,2].min(),way[746:758,:,2].max()]
    return dict(origin=origin.round(3).tolist(),axis=along.round(7).tolist(),
                deck=samples.round(3).tolist(),pier=np.round(block,3).tolist())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    tower,walk = profile(),bridge()
    print(tower)
    print('Abutments',walk['deck'][:5],walk['deck'][-10:])
    path = ROOT/'src/map/fourviere.js'
    data = '// Fitted in scripts/geo/fourviere.py. CC46 / Lambert-93 to local metres.\n'
    for name,obj in [('tower',tower),('walk',walk)]:
        data += 'export const '+name+'='+json.dumps(obj,separators=(',',':'))+'\n'
    if args.check:
        assert data==path.read_text('utf8')
    else:
        path.write_text(data,'utf8')
