"""Compare road profiles with measured 3D breaklines. No edits to game data.

Run after fetch-breaklines.py and road-section.mjs --kerbs. Input rows refer
to the fitted axes before lateral kerb refinements. A portal realignment can
change chainage, so identify each sample by route and section ordinal as well.

The JSON report lists survey deltas in metres and the ambiguous tunnel cuts.
The NPZ stores one row per accepted sample. Section is zero-based within
route, fraction runs from 0 to 1, measured and prior are NGF heights in m.
Source indexes categories below. gidA/gidB are original WFS identifiers
(-1 for the unused side of a transverse sample). No sample from a tunnel
rim should be used as an observation of pavement inside a bore.
"""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, '.geo/lib')
import numpy as np
from pyproj import Transformer
import shapely as geo

folder = Path('.geo')
categories = ('ROUTE', 'ROUTE_SOUS_PONT', 'TUNNEL', 'ENTREE_SUR_PONT')


def lines(file):
    """Keep actual segment starts, never a segment across two WFS lines."""
    with np.load(file) as data:
        xyz, offsets, ids = data['coords'], data['offsets'], data['ids']
        types = data['types']
    kind = np.full(len(types), -1, dtype=int)
    for k, label in enumerate(categories):
        kind[types == label] = k
    feature = np.repeat(np.arange(len(ids)), np.diff(offsets))
    use = kind[feature] >= 0
    use[offsets[1:] - 1] = False
    lon, lat = Transformer.from_crs(2154, 4326, always_xy=True).transform(*xyz[:, :2].T)
    xyz[:, 0] = (lon-4.83365)*77800
    xyz[:, 1] = (45.7578-lat)*111140
    start = np.flatnonzero(use)
    delta = xyz[start+1] - xyz[start]
    length = np.hypot(*delta[:, :2].T)
    # Missing NGF, almost vertical kerbs or long extrapolations are unsafe.
    good = ((xyz[start, 2] > 100) & (xyz[start+1, 2] > 100)
            & (length > .08) & (length < 35)
            & (np.abs(delta[:, 2]) < .05 + .19*length))
    start = start[good]
    row = feature[start]
    return xyz[start], delta[good], length[good], kind[row], ids[row]


def road_frames(r):
    order = np.argsort(r[:, 14])
    r = r[order]
    head = (r[:, 3:5] - r[:, :2])/r[:, 15, None]
    return r, head


def transverse(r, head, a, d, length, kind, gid):
    """An entrance is a transverse deck sample. A TUNNEL line can instead
    cross the roof, and ROUTE_SOUS_PONT can cross the upper axis in XY.
    Report these signed differences independently of the acceptance gate.
    """
    layer = r[:, 24]
    rows = np.flatnonzero(layer != 0)
    tree = geo.STRtree(geo.linestrings(np.stack((r[rows, :2], r[rows, 3:5]), axis=1)))
    k = np.flatnonzero(kind > 0)
    e, i = tree.query(geo.linestrings(np.stack((a[k, :2], a[k, :2]+d[k, :2]), axis=1)))
    e, i = k[e], rows[i]
    dx, dz = head[i].T
    x, z = (a[e, :2] - r[i, :2]).T
    det = dx*d[e, 1] - dz*d[e, 0]
    wide = np.abs(det) > .65*length[e]
    denom = np.where(wide, det, 1.)
    u = (dz*x - dx*z) / denom
    t = (d[e, 1]*x - d[e, 0]*z) / (denom*r[i, 15])
    valid = wide & (t >= 0) & (t < 1) & (u >= 0) & (u < 1)
    i, e, t, u = (v[valid] for v in (i, e, t, u))
    y = a[e, 2]+u*d[e, 2]
    err = y - r[i, 2] - (r[i, 5]-r[i, 2])*t
    stats = {}
    for label, ix in [('bridge', layer[i]>0), ('tunnel', layer[i]<0)]:
        for j in (1, 2, 3):
            values = err[ix & (kind[e] == j)]
            if len(values):
                stats[categories[j]+'_'+label] = dict(count=len(values),
                    signedP10P50P90=np.percentile(values, [10, 50, 90]).round(3).tolist())
    # A bridge entrance at the wrong level is not evidence to move that deck.
    keep = ((kind[e] == 3) & (layer[i] > 0) & (np.abs(err) < 1.2)
            & (np.abs(d[e, 2]) < .025 + .08*length[e]))
    count = np.bincount(i[keep], minlength=len(r))
    take = keep & (count[i] == 1)
    inspect = (kind[e] == 2) & (layer[i] < 0)
    stats['tunnelCuts'] = [
        dict(route=int(r[j, 12]), chainage=round(float(r[j, 14]+f*r[j, 15]), 3),
             gid=int(gid[g]), ngf=round(float(z), 3), aboveRoad=round(float(h), 3))
        for j, f, g, z, h in zip(i[inspect], t[inspect], e[inspect], y[inspect], err[inspect])]
    return (i[take], t[take], y[take], gid[e[take]]), stats


def paired(r, head, a, d, length, kind, gid):
    """Find both edges along a road normal, interpolating NGF between the
    sides to remove crossfall. Single-sided and isolated contacts are unsafe.
    """
    mid = (r[:, :2]+r[:, 3:5])*.5
    width = r[:, 6:8].mean(axis=1)
    extent = (width + 2.4)[:, None] * head[:, ::-1] * [-1, 1]
    tree = geo.STRtree(geo.linestrings(np.stack((mid-extent, mid+extent), axis=1)))
    layer = r[:, 24]
    grade = (r[:, 5]-r[:, 2])/r[:, 15]
    level = (r[:, 2]+r[:, 5])*.5
    # Side and kind are independently scored. Never pair a road edge below
    # a bridge with a line on top, or assume a tunnel rim is a road edge.
    candidates = []
    for start in range(0, len(a), 50000):
        s = slice(start, start+50000)
        e, i = tree.query(geo.linestrings(np.stack((a[s, :2], a[s, :2]+d[s, :2]), axis=1)))
        e += start
        dot = np.sum(d[e, :2]*head[i], axis=1)
        ok = (np.abs(dot) > .95*length[e]) & (layer[i] <= 0) & (kind[e] < 3)
        e, i, dot = e[ok], i[ok], dot[ok]
        u = np.sum((mid[i]-a[e, :2])*head[i], axis=1)/dot
        x, z, y = (a[e]+d[e]*u[:, None]).T
        offset = (z-mid[i, 1])*head[i, 0] - (x-mid[i, 0])*head[i, 1]
        edge_error = np.abs(np.abs(offset)-width[i])
        slope = np.abs(d[e, 2]/dot-grade[i])
        ok = ((u >= 0) & (u < 1) & (slope < .085)
              & (edge_error < np.minimum(2.4, width[i]*.56))
              & (np.abs(y-level[i]) < 1.6)
              & ((kind[e] != 0) | (layer[i] == 0)))
        cost = edge_error+.5*np.abs(y-level[i])+5*slope
        candidates.append(np.stack([i, e, offset, y, cost], axis=1)[ok])
    i, e, offset, y, cost = (np.concatenate(candidates) if candidates else np.empty((0, 5))).T
    i, e = i.astype(int), e.astype(int)
    key = 6*i+2*kind[e]+(offset>0)
    order = np.lexsort((e, cost, key))
    left = np.flatnonzero(np.diff(key[order]) != 0)+1
    starts = np.r_[0, left] if len(order) else left
    # Keep only unambiguous edges. Another line nearby at a different height
    # may be a ramp, a parallel carriageway or a sidewalk above the roadway.
    top = order[starts]
    low, high = (op.reduceat(y[order], starts) for op in (np.minimum, np.maximum))
    top = top[high-low < .36]
    ix = np.flatnonzero((key[top[:-1]]%2 == 0) & (np.diff(key[top]) == 1))
    l, h = top[ix], top[ix+1]
    span = offset[h]-offset[l]
    value = y[l] - offset[l]*(y[h]-y[l])/span
    k = i[l]
    ok = ((np.abs(y[l]-y[h]) < .10+.045*span)
          & (np.abs(offset[l]+offset[h]) < 1.65))
    k, l, h, value = (v[ok] for v in (k, l, h, value))
    return k, kind[e[l]], value, gid[e[l]], gid[e[h]], y[l], y[h]


def coherent(r, i, kind, y):
    """Require a second section on the same road, same class and level,
    whose discrepancy changes gradually along the route."""
    chain = r[i, 14] + r[i, 15]*.5
    err = y - (r[i, 2]+r[i, 5])*.5
    ix = np.lexsort((chain, kind))
    a, b = ix[:-1], ix[1:]
    distance = chain[b]-chain[a]
    valid = ((kind[a] == kind[b]) & (r[i[a], 12] == r[i[b], 12])
             & (r[i[a], 24] == r[i[b], 24]) & (distance < 16) & (distance > .4)
             & (np.abs(err[b]-err[a]) < .1+.035*distance))
    support = np.zeros(len(i), bool)
    support[a[valid]] = support[b[valid]] = True
    return support


def approaches(r, head, i, t):
    """Near an outward continuation of a tunnel axis at the same grade.

    Chainage resets where the database changes route ID. Project onto
    the outward tangent and reject adjacent carriageways or upper levels.
    """
    tunnel = r[:, 24] < 0
    cuts = np.diff(r[:, 12]) != 0
    start = np.flatnonzero(tunnel & np.r_[True, cuts | ~tunnel[:-1]])
    end = np.flatnonzero(tunnel & np.r_[cuts | ~tunnel[1:], True])
    tips = np.vstack((r[start, :3], r[end, 3:6]))
    axis = np.vstack((-head[start], head[end]))
    pts = r[i, :3] + t[:, None]*(r[i, 3:6]-r[i, :3])
    tree = geo.STRtree(geo.points(pts[:, :2]))
    x, z = tips[:, :2].T
    j, m = tree.query(geo.box(x-31, z-31, x+31, z+31))
    dx, dz, dh = (pts[m]-tips[j]).T
    tx, tz = axis[j].T
    along = dx*tx+dz*tz
    valid = ((r[i[m], 24] == 0) & (along > 0) & (along <= 30)
             & (np.abs(dx*tz-dz*tx) < 1.8+.08*along)
             & (np.abs(dh) < .6+.08*along)
             & (np.abs(np.sum(head[i[m]]*axis[j], axis=1)) > .90))
    result = np.zeros(len(i), bool)
    result[m[valid]] = True
    return result


def proposal(prior, observed):
    """Bounded sensitivity experiment, not a replacement for the grade solver."""
    return prior + np.clip(.35*(observed-prior), -.20, .20)


def observe(r, source):
    r, head = road_frames(r)
    crossing, stats = transverse(r, head, *source)
    i, kind, y, a, b, low, high = paired(r, head, *source)
    supported = coherent(r, i, kind, y)
    stats['pairedWithNeighbours'] = {name: int(np.sum((kind == j) & supported))
                                     for j, name in enumerate(categories[:3])}
    # TUNNEL perimeter elevations often lie on the roof or the approach
    # walls. No direct height targets from those lines or inside a bore.
    use = supported & (a != b) & (kind != 2) & (r[i, 24] == 0)
    use &= np.bincount(i[use], minlength=len(r))[i] == 1
    j, fraction, value, gid = crossing
    # Compare one edge with the other after matching. This is a consistency
    # diagnostic, not independent validation: selection already saw both.
    stats['oppositeEdgeMAE'] = {}
    for k in (0, 1):
        m = use & (kind == k)
        if not m.any():
            continue
        h = np.tile(r[i[m], 2:6:3].mean(axis=1), 2)
        left, right = np.r_[low[m], high[m]], np.r_[high[m], low[m]]
        stats['oppositeEdgeMAE'][categories[k]] = {
            'prior': round(float(np.abs(h-right).mean()), 4),
            'bounded': round(float(np.abs(proposal(h, left)-right).mean()), 4)}
    i = np.r_[i[use], j]
    t = np.r_[np.full(use.sum(), .5), fraction]
    measured = np.r_[y[use], value]
    origin = np.r_[kind[use], np.full(len(j), 3)]
    prior = r[i, 2] + t*(r[i, 5]-r[i, 2])
    portal = approaches(r, head, i, t)
    start = np.maximum.accumulate(np.where(np.r_[True, np.diff(r[:, 12]) != 0],
                                           np.arange(len(r)), 0))
    stats['accepted'] = {}
    for name, mask in [(n, origin == k) for k, n in enumerate(categories)] + [('approaches', portal)]:
        diff = np.abs(measured[mask]-prior[mask])
        stats['accepted'][name] = dict(count=int(mask.sum()), routes=len(np.unique(r[i[mask], 12])),
            absP50P90=np.percentile(diff, [50, 90]).round(3).tolist() if len(diff) else [],
            above50cm=int((diff > .5).sum()))
    observations = dict(route=r[i, 12].astype(int), section=i-start[i], fraction=t,
                        measured=measured, prior=prior, source=origin, nearTunnel=portal,
                        gidA=np.r_[a[use], gid], gidB=np.r_[b[use], np.full(len(j), -1)])
    return observations, stats


def main():
    profile, survey = folder/'pcrs-roads.f64', folder/'breaklines.npz'
    r = np.fromfile(profile, '<f8').reshape(-1, 26)
    if not len(r) or not np.isfinite(r[:, :16]).all() or np.any(r[:, 15] <= 0):
        raise ValueError('Invalid road section survey. Run node scripts/road-section.mjs --kerbs')
    observations, stats = observe(r, lines(survey))
    np.savez_compressed(folder/'portal-observations.npz', **observations)
    inputs = {}
    for path in (profile, survey):
        with path.open('rb') as stream:
            inputs[path.name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    report = dict(sources=categories, sections=len(r), observations=len(observations['route']),
                  sha256=inputs, **stats)
    (folder/'portal-observations.json').write_text(json.dumps(report, indent=2))
    print(stats['accepted'])


if __name__ == '__main__':
    main()
