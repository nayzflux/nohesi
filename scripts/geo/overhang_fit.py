"""Verify physical eaves in the 2018 CityGML and 2023 surface model."""
import argparse
import json
import sys
from collections import Counter

from facade_common import ROOT, WORK
from overhang_sources import CACHE
from scipy.spatial import cKDTree
sys.path.insert(0,str(ROOT/'scripts'))
from roof_source import source, block, np, Patch, RAW, metres, LAMBERT
import rasterio


class Surface:
    def __init__(self):
        with rasterio.open(RAW.parent/'mns_1m.tif') as raster:
            if raster.crs.to_epsg()!=2154 or raster.res!=(1.,1.):
                raise ValueError('Expected Lambert-93 1 m MNS')
            self.origin = (raster.bounds.left,-raster.bounds.top)
            self.data = raster.read(1)

    def __call__(self,points):
        x,z = np.floor(metres(points,LAMBERT)-self.origin).astype(int).T
        out = np.zeros(len(x))
        inside = (x>=0)&(z>=0)&(x<self.data.shape[1])&(z<self.data.shape[0])
        out[inside] = self.data[z[inside],x[inside]]
        return out


def match(edges, ids, origin, axis, normal, width, top):
    p = edges[ids]
    limits = np.array([(p[:,i:i+2]-origin)@axis for i in [0,2]])
    a,b = np.maximum(0,limits.min(0)),np.minimum(width,limits.max(0))
    lateral = np.maximum(*[np.abs((p[:,i:i+2]-origin)@normal) for i in [0,2]])
    dy = np.max(np.abs(p[:,4:6]-top),axis=1)
    ok = (lateral<.115)&(dy<.14)&(p[:,6:8]@normal>.999)&(b-a>width*.74)&(b-a>2.65)
    if not ok.any():
        return
    j = np.argmax(np.where(ok,b-a-lateral-dy,-np.inf))
    return a[j],b[j],p[j,8],lateral[j],dy[j]


def samples(patch,image,mns,points,normal,top,slope):
    # Check the eave and both sides of the break, independently from the
    # facade returns used for its depth. Never count no-data as ground.
    depths = np.array([-.65,-.33,-.14,.42,.76])
    x,z = patch.pixel(points[:,None,:]+depths[None,:,None]*normal).T
    y = image[z,x]*.01
    error = np.abs(y[:3]-top+depths[:3,None]*slope)
    surface = (error[0]<.50)&(error[1]<.50)
    lip = error[2]<.55
    # The 25 cm grid excludes ground by class. Require an actual lower
    # return in the complete 1 m MNS and veto any conflicting fine returns.
    street = mns(points+normal*1.25)
    outside = (street>0)&(street<top-1.6)&(y[3:].max(0)<top-1.6)
    return surface, lip, outside


def validate(patch,image,mns,origin,axis,normal,a,b,top,slope):
    pts = np.linspace(a+.26,b-.26,round((b-a-.52)/.25)+1)
    surface,lip,outside = samples(patch,image,mns,origin+pts[:,None]*axis,normal,top,slope)
    test = np.arange(len(pts))%5==2
    fit = ~test
    good = surface & outside
    # The last 14 cm can mix ground and roof in a 25 cm grid. Require
    # majority support there and strong support farther into the roof.
    hits = np.flatnonzero(good[fit])
    if (good[fit].mean()<.78 or lip[fit].mean()<.55 or
        np.diff(np.r_[-1,hits,fit.sum()]).max()>4):
        return
    return dict(reserved=int(test.sum()),surface=int(surface[test].sum()),
                lip=int(lip[test].sum()),outside=int(outside[test].sum()),
                both=int(good[test].sum()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--published',action='store_true',
                        help='Recompute withheld checks on the final filtered table, without writing')
    args = parser.parse_args()
    published = None
    if args.published:
        published = {key:[row for row in rows if len(row)==10]
                     for key,rows in source('overhangs').items() if any(len(r)==10 for r in rows)}
    edges = np.load(CACHE/'eaves.npy')
    mids = (edges[:,:2]+edges[:,2:4])*.5
    tree = cKDTree(mids)
    stats = Counter()
    result = {}
    mns = Surface()
    data = source('recess')
    for key in sorted(data):
        if published is not None and key not in published:
            continue
        rows = [r for r in block(data,key) if r[0] < 1<<24]
        # Retain exactly the original patch extent even for a filtered
        # audit. Affine approximation of Lambert-93 varies slightly with
        # the chosen baseline and can change which 25 cm cell is sampled.
        if published is not None:
            slots = {(row[0],row[2]) for row in published[key]}
        stats['readings']+=len(rows)
        if not rows:
            continue
        tile = json.loads((WORK.parent/'municipal'/'frames'/f'{key}.json').read_bytes())
        models = {b['id']:b['walls'] for b in tile['models']}
        candidates = []
        for i,n,k,w,d,q,*tilt in rows:
            gradient = (tilt or [0])[0]
            depth = abs(d)*.01-abs(gradient)*.0001*w*.025
            if depth<.30 or q<181 or i not in models or len(models[i])!=n:
                continue
            dx,dz,p,l,r,base,y,s,area,street = models[i][k]
            if abs(r-l-.05*w)>.034 or y-max(base,street)<3.15 or area<(r-l)*(y-base)*.89:
                continue
            stats['walls']+=1
            axis = np.array([dx,dz])
            left = np.array([-dz,dx])
            start = axis*l+left*p
            normal = left*np.sign(d)
            ids = tree.query_ball_point(start+axis*(r-l)*.5,max(2.5,(r-l)*.4))
            found = match(edges,ids,start,axis,normal,r-l,y)
            if found:
                a,b,slope,offset,diff = found
                stats['matched']+=1
                candidates.append((start,axis,normal,a,b,y,slope,i,n,k,w,d,gradient))
        if not candidates:
            continue
        bounds = np.vstack([np.array([start+axis*a,start+axis*b])
                             for start,axis,normal,a,b,*rest in candidates])
        patch = Patch(bounds,.25,pad=2)
        image = patch.get(True)
        for start,axis,normal,a,b,y,slope,i,n,k,w,d,gradient in candidates:
            if published is not None and (i,k) not in slots:
                continue
            audit = validate(patch,image,mns,start,axis,normal,a,b,y,slope)
            if not audit:
                continue
            stats.update(audit)
            stats['rims']+=1
            stats['length_dm']+=round((b-a-.12)*10)
            result.setdefault(key,[]).append([i,n,k,w,round(y*10),d,gradient,
                round(a*100)+6,round(b*100)-6,round(slope*100)])
    stats['tiles']=len(result)
    print(stats)
    if published is not None:
        if published!=result:
            raise ValueError('Distributed eaves differ from the current surveys')
        return
    (CACHE/'rims.json').write_text(json.dumps(result,separators=(',',':')))
    (CACHE/'rims-audit.json').write_text(json.dumps(stats))


if __name__=='__main__':
    main()
