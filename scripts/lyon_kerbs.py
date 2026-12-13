"""Fit street cross sections to Lyon PCRS lines. Run from the project root."""
import base64
import json
from pathlib import Path
import sys
import zlib

sys.path.insert(0, '.geo/lib')
import numpy as np
from pyproj import Transformer
import shapely as geo

cache = Path('.geo')
stations = (.18, .5, .82)


def edges(file):
    """Independent Lambert-93 LineStrings. Never bridge the space between features."""
    with np.load(file) as data:
        xyz, offsets = data['coords'], data['offsets']
    lon, lat = Transformer.from_crs(2154, 4326, always_xy=True).transform(*xyz[:, :2].T)
    xyz[:, 0] = (lon - 4.83365) * 77800
    xyz[:, 1] = (45.7578 - lat) * 111140
    length = np.hypot(*np.diff(xyz[:, :2], axis=0).T)
    length[offsets[1:-1] - 1] = 0
    return xyz, np.flatnonzero(length > .025)


def envelopes(roads, extra):
    x, z, _, X, Z = roads[:, :5].T
    w = roads[:, 6:8].max(axis=1) + extra
    return geo.box(np.minimum(x,X)-w, np.minimum(z,Z)-w, np.maximum(x,X)+w, np.maximum(z,Z)+w)


def stacked(roads, rows):
    """Keep ambiguous 2D observations away from neighbouring levels."""
    boxes = envelopes(roads, .5)
    tree = geo.STRtree(boxes)
    result = np.zeros(len(rows), bool)
    for k in range(0, len(rows), 16000):
        i, j = tree.query(envelopes(roads[rows[k:k+16000]], 3))
        i += k
        r = rows[i]
        # Include the extremes on a slope, even for two arms of a hairpin.
        high = np.maximum(roads[j,2], roads[j,5])
        low = np.minimum(roads[j,2], roads[j,5])
        separate = (low > np.maximum(roads[r,2], roads[r,5])+1.25) | (
            high < np.minimum(roads[r,2], roads[r,5])-1.25) | (roads[j,24] != 0)
        result[i[separate]] = True
    return result


def measure(r, mixed, sources):
    """Intersect the actual survey edges with normal rays, in either digitization direction."""
    tree = geo.STRtree(envelopes(r, r[:,18:22].max(axis=1)+1.2))
    shape = (len(r), 2, 2, len(stations))  # side, gutter/outer, station
    cost = np.full(np.prod(shape), np.inf)
    distance = np.full(len(cost), np.nan)
    origin = np.zeros(len(cost), np.int8)
    dx, dz = ((r[:,3:5] - r[:,:2]) / r[:,15,None]).T
    for facade, (xyz, indices) in enumerate(sources):
        for start in range(0, len(indices), 50000):
            ids = indices[start:start+50000]
            a, b = xyz[ids], xyz[ids+1]
            ei, i = tree.query(geo.linestrings(np.stack((a[:,:2], b[:,:2]), axis=1)))
            ex, ez, _ = (b-a)[ei].T
            dot = ex*dx[i]+ez*dz[i]
            ok = np.abs(dot) > .94*np.hypot(ex, ez)
            i, ei, dot = i[ok], ei[ok], dot[ok]
            x, z = (r[i,:2]-a[ei,:2]).T
            along = x*dx[i]+z*dz[i]
            for j, t in enumerate(stations):
                u = (along + t*r[i,15])/dot
                take = (u>=0) & (u<=1)
                m, e, f = i[take], ei[take], u[take]
                X, Z, Y = (a[e]+(b[e]-a[e])*f[:,None]).T
                h = r[m,2]*(1-t)+r[m,5]*t
                known = (a[e,2]>100) & (b[e,2]>100)
                coherent = np.abs(b[e,2]-a[e,2]) < .3 + .24*np.hypot(*(b[e,:2]-a[e,:2]).T)
                valid = np.where(known, (np.abs(Y-h)<1.25) & coherent, ~mixed[m])
                d = (Z-r[m,1])*dx[m] - (X-r[m,0])*dz[m]
                side = (d>0).astype(int)
                w = r[m,6]*(1-t)+r[m,7]*t
                walk = r[m,18+side]*(1-t)+r[m,20+side]*t
                # A line cannot be both the gutter and the back of a narrow walk.
                outer = (np.abs(d) > w + walk*.5) | bool(facade)
                err = np.abs(d)-w-outer*walk
                good = valid & (walk>=.55) & (np.abs(err) < np.where(outer, 1.15, .95))
                key = np.ravel_multi_index((m[good], side[good], outer[good].astype(int),
                                             np.full(good.sum(), j)), shape)
                # Prefer a facade for the outer limit, but only near the prior.
                score = np.abs(err[good]) + (~known[good])*.14 - facade*.28
                order = np.lexsort((score,key))
                first = order[np.r_[True, np.diff(key[order])!=0]] if len(order) else order
                best = first[score[first]<cost[key[first]]]
                target = key[best]
                cost[target] = score[best]
                distance[target] = err[good][best]
                origin[target] = (1+known[good][best].astype(int)+2*facade)
    return distance.reshape(shape), origin.reshape(shape)


def consensus(d):
    # Require two stations on the same line of travel. Ignore a lone outlier.
    a,b,c = np.moveaxis(d,-1,0)
    pairs = np.stack((a+b,b+c,a+c), axis=-1)*.5
    error = np.stack((a-b,b-c,a-c), axis=-1)
    votes = np.abs(error)<.35
    return np.where(votes, pairs, 0).sum(axis=-1)/np.maximum(1,votes.sum(axis=-1)), votes.any(axis=-1)


def profile(roads, rows, obs):
    residual, supported = consensus(obs)
    gutter, outer = residual[:,:,0], residual[:,:,1]
    # Require both kerbs before changing the rolling width. If just one
    # side is observed, it can still constrain its own sidewalk extent.
    paired = supported[:,:,0].all(axis=1) & (np.abs(gutter[:,0]-gutter[:,1])<.85)
    outside = supported[:,:,1] & supported[:,:,0] & (np.abs(outer-gutter)<1.05)
    shift = np.zeros((len(roads),3))
    mask = np.zeros_like(shift,bool)
    shift[rows,0] = gutter.mean(axis=1)
    shift[rows,1:] = outer
    mask[rows,0] = paired
    mask[rows,1:] = outside
    # Only update interior vertices with support on both adjoining segments.
    agree = mask[1:] & mask[:-1] & (np.abs(shift[1:]-shift[:-1])<.45)
    agree &= (roads[1:,12]==roads[:-1,12])[:,None]
    delta = np.where(agree, (shift[1:]+shift[:-1])*.5, 0)
    # Quieter transitions across short bends. Never widen into a facade
    # clearance, change an absent sidewalk or consume a driving lane.
    taper = np.minimum(roads[1:,15],roads[:-1,15])*.105
    half = roads[1:,6]
    floor = np.maximum(1.55, np.maximum(roads[1:,25], roads[:-1,25])*1.18)
    inner = np.clip(delta[:,0], -np.minimum.reduce([taper, np.maximum(0,half-floor),half*.14]), 0)
    base = roads[1:,18:20]
    usable = (base>=.55) & (np.abs(base-roads[:-1,20:22])<.01)
    inner[~usable.all(axis=1)] = 0
    bound = np.minimum(.68,taper[:,None])
    walk = np.clip(delta[:,1:]-inner[:,None], -bound,bound)
    walk = np.where(usable, np.clip(walk, .45-base,6.4-base), 0)
    change = np.rint(np.column_stack((inner,walk))*100).astype(int)
    change[np.abs(change)<3] = 0
    return change, paired, outside


def encode(roads, change):
    ids, starts, lengths = np.unique(roads[:,12].astype(int),return_index=True,return_counts=True)
    data = {}
    for i in np.flatnonzero(change.any(axis=1))+1:
        j = np.searchsorted(starts,i,side='right')-1
        data.setdefault(int(ids[j]), [int(lengths[j])+1]).extend([int(i-starts[j]), *change[i-1].tolist()])
    raw = json.dumps(data,separators=(',',':')).encode('ascii')
    return base64.b64encode(zlib.compress(raw,9)).decode('ascii')


def main():
    roads = np.fromfile(cache/'pcrs-roads.f64','<f8').reshape(-1,26)
    roads = roads[np.argsort(roads[:,14])]
    flags = roads[:,13].astype(int)
    rows = np.flatnonzero(((flags&127)==0) & (roads[:,24]==0) & (roads[:,15]>=1.6)
                          & (roads[:,18:22].max(axis=1)>.55))
    mixed = stacked(roads,rows)
    files = [cache/'pcrs.npz', cache/'pcrs-facades.npz']
    obs, source = measure(roads[rows], mixed, (edges(f) for f in files))
    change, paired, outside = profile(roads,rows,obs)
    packed = encode(roads,change)
    report = dict(segments=len(roads), eligible=len(rows), multiLevel=int(mixed.sum()),
                  observations=np.bincount(source.ravel(),minlength=5)[1:].tolist(),
                  bilateral=int(paired.sum()), sidewalkPairs=int(outside.sum()),
                  vertices=int(change.any(axis=1).sum()), halfWidths=int((change[:,0]!=0).sum()),
                  sidewalks=int((change[:,1:]!=0).sum()), bytes=len(packed))
    if not report['halfWidths'] or not report['sidewalks']:
        raise ValueError('No PCRS support. Check the source CRS and road survey.')
    print(report)
    (cache/'kerbs-report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    Path('src/map/kerbs.js').write_text('// Generated by scripts/lyon_kerbs.py. See public/licences/lyon.txt\n'
                                        f"export default {{ data: '{packed}' }}\n", encoding='utf8')


if __name__ == '__main__':
    main()
