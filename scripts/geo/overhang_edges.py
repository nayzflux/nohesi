"""Index measured 2018 eaves for comparisons to current wall planes."""
import json
import math
import pickle
from collections import Counter

from facade_common import local
from overhang_sources import SOLIDS, CACHE, fetch
import numpy as np
from scipy.spatial import cKDTree
import shapely as geo


def links(loop):
    a = loop[-1]
    for b in loop:
        yield a,b
        a = b


def eaves(vertices,faces):
    edges = set()
    for kind,rings in faces:
        if kind=='W':
            for ring in rings:
                for a,b in links(ring):
                    edges.add((min(a,b),max(a,b)))
    for kind,rings in faces:
        if kind!='R':
            continue
        ring = rings[0]
        # A roof panel edge shared with another panel is usually a hip,
        # a ridge or a valley, never evidence of a projecting eave.
        use = [(a,b) for a,b in links(ring) if (min(a,b),max(a,b)) in edges]
        if not use:
            continue
        p = vertices[list(ring)]
        x,y,z = (p-p.mean(0)).T
        area = x@np.roll(z,-1)-z@np.roll(x,-1)
        if abs(area)<1.:
            continue
        n = math.copysign(1,area)
        for a,b in use:
            ax,ay,az = vertices[a]
            bx,by,bz = vertices[b]
            width = math.hypot(bx-ax,bz-az)
            if width<2.6 or abs(ay-by)>min(.4,.04*width):
                continue
            u,v = (bx-ax)/width,(bz-az)/width
            # Normal points out of this roof polygon. Fit the roof plane
            # from vertices in the face, rather than the ridge elevation.
            dist = ((p[:,2]-az)*u-(p[:,0]-ax)*v)*n
            if dist.max()<.50:
                continue
            heights = p[:,1]-ay-((p[:,0]-ax)*u+(p[:,2]-az)*v)*(by-ay)/width
            slope = (dist@heights)/(dist@dist)
            if slope<-.055 or slope>1.10 or np.max(np.abs(heights-slope*dist))>.09:
                continue
            yield (ax,az,bx,bz,ay,by,n*v,-n*u,max(0,slope))


def transform(p):
    x,z = local(p[:,0],p[:,1])
    return np.column_stack([x,z,p[:,2]])


def secondary():
    rings = [s[0] for f in fetch('upper') for s in f['geometry']['coordinates']]
    parts = np.split(transform(np.vstack(rings)),np.cumsum(list(map(len,rings)))[:-1])
    return [p for p in parts if -5800<p[0,0]<7250 and -5800<p[0,1]<7700]


def cross_check(edges):
    # Most WFS polygons have zero Z on every exterior vertex, even though
    # their attributes describe an altitude range. Test XY and Z separately.
    rows = fetch('roof')
    rings = [r['geometry']['coordinates'][0] for r in rows]
    xy = transform(np.vstack(rings))
    count = np.asarray(list(map(len,rings)))
    keep = np.ones(len(xy),bool)
    keep[count.cumsum()-1] = False
    who = np.repeat(np.arange(len(rings)),count)[keep]
    a,b = xy[keep], np.roll(xy,-1,axis=0)[keep]
    width = np.linalg.norm(a[:,:2]-b[:,:2],axis=1)
    indices = np.flatnonzero(width>=2.6)
    tree = cKDTree((edges[:,:2]+edges[:,2:4])*.5)
    _,near = tree.query((a[indices,:2]+b[indices,:2])*.5)
    target = edges[near]
    def match(c,d):
        return np.maximum(np.linalg.norm(c-target[:,:2],axis=1),
                          np.linalg.norm(d-target[:,2:4],axis=1))
    p,q = a[indices,:2],b[indices,:2]
    error = np.minimum(match(p,q),match(q,p))
    ok = error<.15
    lo,hi = np.asarray([[f['properties']['zmini'],f['properties']['zmaxi']] for f in rows],float)[who[indices]].T
    altitude = (target[:,4:6].min(1)>=lo-.25)&(target[:,4:6].max(1)<=hi+.25)
    pcrs = fetch('pcrs')
    lines = [p for f in pcrs for p in (f['geometry']['coordinates']
             if f['geometry']['type']=='MultiLineString' else [f['geometry']['coordinates']])]
    raw = np.vstack(lines)
    return dict(volumes=len(rows),vertices=len(xy),zero_z=int((xy[:,2]==0).sum()),
                long_edges=len(indices),matched_edges=int(ok.sum()),within_range=int((ok&altitude).sum()),
                pcrs=len(pcrs),pcrs_vertices=len(raw),pcrs_zero_z=int((raw[:,2]==0).sum()))


def main():
    result = []
    stats = Counter()
    for path in sorted(SOLIDS.glob('*.pkl')):
        records = pickle.loads(path.read_bytes())
        stats['solids'] += len(records)
        for vertices,faces in records.values():
            result.extend(eaves(vertices,faces))
    edges = np.asarray(result,'d')
    stats['edges'] = len(edges)
    # The 2015 layer is used only as a conservative veto: a rooftop plant
    # room perimeter must never become a lower balcony or street projection.
    rings = secondary()
    bounds = [geo.Polygon(p[:,:2]).boundary for p in rings]
    tree = geo.STRtree(bounds)
    y = np.array([np.median(p[:,2]) for p in rings])
    j,i = tree.query(geo.points((edges[:,:2]+edges[:,2:4])*.5),predicate='dwithin',distance=.50)
    excluded = np.unique(j[np.abs(edges[j,4:6].mean(1)-y[i])<.90])
    stats.update(upper=len(rings),secondary_edges=len(excluded))
    stats.update(cross_check(edges))
    print(stats)
    np.save(CACHE/'eaves.npy',np.delete(edges,excluded,axis=0))
    (CACHE/'sources.json').write_text(json.dumps(stats))


if __name__=='__main__':
    main()
