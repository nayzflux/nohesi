"""PCRS masonry, fences and retaining faces. No geographic exceptions.

Prepare horizontal pieces in local metres before the final road/structure
clipping in survey-walls.mjs. A PCRS line can be a surveyed *foot* of a
wall, one side of a coping or a completely unlevelled footprint. Infer
vertical support from the two terrain shelves and confirm with LiDAR.
"""
import json
import pickle
from collections import Counter
import warnings
from lyon_breaklines import local_coords, sample, root, np
from lyon_dem import shared, to_l93
from lyon_enclosures import Survey, exclusions, extent, geo
from lyon_sources import xy, number
from wall_heights import run as measure_masonry

# Higher bits carry site context to survey-walls.mjs only. 07 is a new
# game material for an open rail. It isn't a PCRS survey classification.
PUBLIC, CREST, LOW, RAIL = 16, 32, 64, 7


class StreetSurvey(Survey):
    def __init__(self):
        super().__init__()
        self.rails = []
        self.views = []

    def node(self, node):
        if not node.tags:
            return
        if node.tags.get('tourism') == 'viewpoint':
            self.views.append(xy(node))
        super().node(node)

    def way(self, way):
        t = way.tags
        if t.get('barrier') != 'guard_rail':
            return super().way(way)
        if (number(t.get('layer')) or t.get('bridge','no') != 'no'
                or t.get('tunnel','no') != 'no' or t.get('location') == 'underground'):
            return
        points = [xy(n) for n in way.nodes if n.location.valid()]
        if len(points) > 1:
            line = geo.LineString(points)
            if line.intersects(extent):
                self.rails.append(line.simplify(.06))


def public_edges():
    # Named gardens and squares can be far from any vehicle axis. Preserve
    # their surveyed edges, without fencing the whole OSM land-use polygon.
    places = pickle.loads((root/'areas.pkl').read_bytes())
    return geo.STRtree([p.buffer(2.2, quad_segs=3) for kind,p,name in places
                        if name and kind in ('green','plaza') and p.area > 100])


def touches(lines, places):
    result = np.zeros(len(lines), dtype=bool)
    if len(lines):
        result[places.query(lines, predicate='intersects')[0]] = True
    return result


def open_parts(lines, tree):
    """Split at exact outlines of entrances, paths, buildings and OSM walls."""
    for batch in range(0, len(lines), 4096):
        group = lines[batch:batch+4096]
        i, j = tree.query(group, predicate='intersects')
        if len(i):
            # For several blockers on one wall work on a single clipped copy.
            order = np.argsort(i, kind='stable')
            i, j = i[order], j[order]
            first = np.r_[True, np.diff(i) != 0]
            cut = group.copy()
            cut[i[first]] = geo.difference(group[i[first]], tree.geometries[j[first]])
            if (~first).any():
                for index, obj in zip(i[~first], j[~first]):
                    if not cut[index].is_empty:
                        cut[index] = cut[index].difference(tree.geometries[obj])
            group = cut
        parts, parent = geo.get_parts(group, return_index=True)
        good = (geo.get_type_id(parts) == 1) & (geo.length(parts) > .58)
        yield parts[good], parent[good]+batch


def remove_twins(p, types):
    """Collapse very thin survey rings and locally repeated parallel faces.

    Retain the longest representative within a band of a wall's thickness.
    The two sides of a pedestrian path lie outside the band. Posts at the
    ends and non-parallel corners do not extend a survey span.
    """
    lines = geo.linestrings(p[:, :, :2])
    lengths = geo.length(lines)
    vectors = (p[:, 1, :2]-p[:, 0, :2])/lengths[:, None]
    mid = p[:, :, :2].mean(axis=1)
    priority = np.choose(types, [0, 1, 5, 2, 3, 4, 5])
    tree = geo.STRtree(lines)
    skip = np.zeros(len(lines), dtype=bool)
    for k in range(0, len(lines), 20000):
        i, j = tree.query(geo.points(mid[k:k+20000]), predicate='dwithin', distance=.54)
        i += k
        cos = np.sum(vectors[i]*vectors[j], axis=1)
        along = np.sum((mid[i]-mid[j])*vectors[j], axis=1)
        stronger = ((priority[j] > priority[i]) |
                    ((priority[j] == priority[i]) & ((lengths[j] > lengths[i]) |
                     ((lengths[j] == lengths[i]) & (j < i)))))
        cover = np.abs(along)+np.minimum(.28*lengths[i], 1.0) < .5*lengths[j]+.015
        skip[i[stronger & cover & (np.abs(cos) > .971)]] = True
    return ~skip


def footprint(places):
    with np.load(root/'pcrs-walls.npz') as data:
        points = local_coords(data['coords'])
        types = data['types'].astype('i4')
        if not np.isin(types, np.arange(1, 7)).all():
            raise ValueError('Unexpected PCRS wall classification')
        lines = geo.linestrings(points, indices=np.repeat(np.arange(len(types)), np.diff(data['offsets'])))
    # Ignore tiny survey noise. Do not join rings, driveway gates or corners.
    valid = np.flatnonzero((geo.length(lines)>.58) & geo.intersects(lines, extent))
    lines = geo.simplify(lines[valid], tolerance=.065, preserve_topology=False)
    types = types[valid]
    road = np.memmap(root/'pcrs-roads.f64', dtype='<f8', mode='r').reshape(-1,26)
    axes = geo.STRtree(geo.linestrings(road[:, [0,1,3,4]].reshape(-1,2,2)))
    keep = []
    for k in range(0, len(lines), 2048):
        chunk = lines[k:k+2048]
        near = geo.distance(chunk, axes.geometries[axes.nearest(chunk)])
        # Preserve retaining features off the road. Bound garden detail to
        # what can be seen from streets, paths and the tops of ramps.
        keep.extend(near < np.where(np.isin(types[k:k+len(chunk)], [2,5,6]), 65, 27))
    del axes
    keep = np.asarray(keep) | touches(lines, places)
    lines, types = lines[keep], types[keep]
    stats = dict(near=len(lines))
    print('Road corridor', stats['near'], flush=True)
    survey = StreetSurvey()
    survey.apply_file(str(root/'lyon.osm.pbf'), locations=True)
    masks = exclusions(survey.doors)
    osm = geo.buffer(np.array([r[0] for r in survey.lines]), .78, quad_segs=2)
    cuts = geo.STRtree(np.r_[masks.geometries, osm])
    del masks
    print('Exclusions', len(cuts.geometries), flush=True)
    lines = geo.intersection(lines, extent)
    vertices, classes = [], []
    for spans, parent in open_parts(lines, cuts):
        xyz, segment = geo.get_coordinates(spans, include_z=True, return_index=True)
        k = np.flatnonzero((segment[1:]==segment[:-1]) & (np.hypot(*np.diff(xyz[:, :2],axis=0).T)>.54))
        vertices.append(np.stack((xyz[k], xyz[k+1]), axis=1))
        classes.append(types[parent[segment[k]]])
    p, codes = np.concatenate(vertices), np.concatenate(classes)
    stats['unmasked'] = len(codes)
    valid = remove_twins(p, codes)
    stats['twins'] = int((~valid).sum())
    del cuts
    return p[valid], codes[valid], stats, survey, osm


def railings(survey, osm, walls):
    # The low OSM retaining face already exists in paths.js. Recover its
    # position for upper railings, without subtracting it from itself.
    paths = pickle.loads((root/'paths.pkl').read_bytes())
    retainers = [path for k,path,_,bridge,_ in paths if k=='retaining_wall' and not bridge]
    lines = geo.intersection(np.asarray(survey.rails + retainers), extent)
    masks = exclusions(survey.doors, retainers=False)
    occupied = geo.buffer(geo.linestrings(walls[:, :, :2]), .48, quad_segs=2)
    cuts = geo.STRtree(np.r_[masks.geometries, osm, occupied])
    vertices, classes = [], []
    for spans, parent in open_parts(lines, cuts):
        xy, segment = geo.get_coordinates(spans, return_index=True)
        k = np.flatnonzero((segment[1:]==segment[:-1]) & (np.hypot(*np.diff(xy,axis=0).T)>.54))
        pts = np.column_stack((xy,np.zeros(len(xy))))
        vertices.append(np.stack((pts[k],pts[k+1]),axis=1))
        classes.append(np.where(parent[segment[k]]<len(survey.rails),RAIL,CREST+RAIL))
    data, kinds = np.concatenate(vertices), np.concatenate(classes)
    valid = remove_twins(data, np.where(kinds == RAIL, 5, 2))
    return data[valid], kinds[valid]


def divide(p, types):
    # Limit curvature/slope error on long lines without resampling the
    # whole city at a fixed pitch. Keep all original corners.
    lengths = np.hypot(*(p[:, 1, :2]-p[:, 0, :2]).T)
    counts = np.ceil(lengths/np.where(np.isin(types & 7, [2, 5, 6, 7]), 4.5, 8)).astype(int)
    i = np.repeat(np.arange(len(p)), counts)
    s = np.arange(len(i))+(counts-counts.cumsum())[i]
    start, delta = p[i, 0], (p[i, 1]-p[i, 0])/counts[i, None]
    a = start + delta*s[:, None]
    b = a + delta
    # Never interpolate a nodata Z into a plausible altitude.
    bad = ~(np.all((p[i, :, 2]>120) & (p[i, :, 2]<510), axis=1))
    a[bad, 2], b[bad, 2] = 0, 0
    return np.stack((a,b), axis=1), types[i]


def break_walls(points, vectors):
    """Match nearby 3D breaklines parallel to this particular panel."""
    with np.load(root/'breaklines.npz') as data:
        starts = data['offsets']
        which = np.repeat(data['types']=='MUR', np.diff(starts))
        which[starts[1:] - 1] = False
        i = np.flatnonzero(which)
        xyz = data['coords']
        xyz = local_coords(np.vstack((xyz[i],xyz[i+1]))).reshape(2, len(i), 3)
    a, b = xyz
    l = np.hypot(*(b[:, :2]-a[:, :2]).T)
    ok = ((l>.12)&(l<60)&(np.minimum(a[:,2], b[:,2])>120)&
          (np.maximum(a[:,2],b[:,2])<510)&(np.abs(a[:,2]-b[:,2])<.52*l+.25))
    a,b,l = a[ok], b[ok], l[ok]
    unit = (b[:, :2]-a[:, :2])/l[:,None]
    index = geo.STRtree(geo.linestrings(np.stack((a[:, :2],b[:, :2]),axis=1)))
    out = np.full((2,len(points)),np.nan)
    for k in range(0,len(points),20000):
        i,j = index.query(geo.points(points[k:k+20000,:2]), predicate='dwithin', distance=1.1)
        i += k
        along = np.sum((points[i,:2]-a[j,:2])*unit[j],axis=1).clip(0,l[j])
        ok = np.abs(np.sum(vectors[i]*unit[j],axis=1))>.925
        y = a[j,2]+along/l[j]*(b[j,2]-a[j,2])
        np.fmin.at(out[0], i[ok], y[ok])
        np.fmax.at(out[1], i[ok], y[ok])
    return out


class Laser:
    """One metre class-2 grid. Reading just one channel keeps memory bounded."""
    def __init__(self):
        blocks = sorted((shared/'survey-1m').glob('????-?????.npz'))
        if not blocks:
            raise RuntimeError('No laser returns, run lyon_survey.py --offline first')
        self.left, self.top = 836000, 6526000
        self.grid = np.zeros((15500,15000),'<u2')
        for file in blocks:
            a,b = map(int,file.stem.split('-'))
            x,z = a*100-self.left, self.top-b*100
            if 0<=z<=len(self.grid)-500 and 0<=x<=self.grid.shape[1]-500:
                with np.load(file) as data:
                    self.grid[z:z+500,x:x+500] = data['layers'][0]
        self.count=len(blocks)

    def series(self, x, z):
        e, n = to_l93.transform(4.83365+x/77800, 45.7578-z/111140)
        i,j = self.top-1-n.astype(int),e.astype(int)-self.left
        points = self.grid[i,j]
        return np.where(points>0,points*.01,np.nan)


def profiles(p, types):
    laser = Laser()
    grid = np.load(root/'ground-2m.npy', mmap_mode='r')
    uv = p[:,1,:2]-p[:,0,:2]
    uv /= np.hypot(*uv.T)[:,None]
    uv = np.repeat(uv, 2, axis=0)
    pts = p.reshape(-1,3)
    x,z,y = pts.T
    low, high = break_walls(pts,uv)
    print('Breakline vertex matches', np.isfinite(low).sum(), flush=True)
    centre = sample(grid,x,z)
    q = np.repeat(types & 7, 2)
    sides, verified = [], np.ones(len(x), bool)
    for sign in [-1, 1]:
        ux, uz = uv[:, 1]*sign, -uv[:,0]*sign
        # Independent samples on each side. Interpolating through a wall
        # would give a ramp halfway up the actual retaining face.
        samples = []
        for off,shift in [(.9,0), (1.55,-.58), (1.55,.58), (2.35,0), (2.9,0)]:
            samples.append(laser.series(x+off*ux+shift*uv[:,0],z+off*uz+shift*uv[:,1]))
        levels = np.column_stack(samples)
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore','All-NaN slice encountered')
            median = np.nanmedian(levels,axis=1)
        stable = np.sum(np.abs(levels-median[:,None]) < .4, axis=1) >= 3
        fallback = sample(grid,x+ux*1.72,z+uz*1.72)
        ok = stable & (np.abs(median-fallback)<2.1)
        verified &= ok
        sides.append(np.where(ok,median,fallback))
    bottom, top = np.minimum(*sides), np.maximum(*sides)
    retaining_line = np.repeat((types & CREST) != 0, 2)
    backing = np.isin(q, [2, 6]) | retaining_line
    # Don't invent a retaining wall on the basis of an unverified single
    # return. Some parapets belong to a deck many metres above these shelves.
    gap = top-bottom
    matched = (np.isfinite(low)&((np.abs(low-bottom)<.64)|(np.abs(high-top)<.64)))
    retain = ((backing | ((q==1)&(matched|verified))) &
              (gap > np.where(backing,.44,1.08)) & (gap<9.5) &
              (verified|matched) & (bottom < centre+.48) & (top > centre-.48))
    floor = np.where(np.abs(y-bottom)<.36, y, bottom)
    floor = np.where(np.abs(low-floor)<.42, low, floor)
    crest = np.where(np.abs(high-top)<.48, high, top)
    base = np.where(np.abs(y-centre)<.5, y, centre)
    # Urban design priors are for free-standing masonry only. The inferred
    # top of a retaining wall follows its upper shelf, never the MNS canopy.
    parapet = np.choose(q,[0.,1.48,.72,.56,1.56,1.04,.55,1.06])
    foot = np.where(retain, np.minimum(floor, centre), base)
    cap = np.where(retain, np.maximum(crest+.15, foot+.42), base+parapet)
    # OSM records a retaining wall, not necessarily a railing. Only add
    # protection on measured drops or along a public terrace. Keep the
    # existing wall face in the path mesh below the crest.
    cap = np.where(retaining_line, np.where(retain, np.maximum(crest, centre), centre)+1.27, cap)
    foot = np.where(retaining_line, centre, foot)
    valid = ~((q==5)&(y>120)&(np.abs(y-centre)>1.65))
    valid &= ((cap-foot>.29)&(cap-foot<10))
    result = np.column_stack((x,z,foot,cap)).reshape(-1,2,4)
    retained = retain.reshape(-1,2).any(axis=1)
    good = valid.reshape(-1,2).all(axis=1)
    good &= ((types & CREST)==0) | ((types & PUBLIC)!=0) | retained
    stats = dict(blocks=laser.count, matchedBreaks=int(matched.sum()), bothSidesLaser=int(verified.sum()),
                 rejected=int((~good).sum()), retaining=int(retained[good].sum()))
    return result[good], types[good], retained[good], stats


def terraces(rows, views):
    """Distinguish a low terrace lip from a high wall at a public lookout.

    The 1 m class-2 layer alone cannot see the top of a low kerb. Check
    the original returns at the panel, in a 60 cm strip, in the few tiles
    concerned. No change without dense, near-horizontal positive evidence.
    """
    import laspy
    idx = np.flatnonzero((rows[:,1]==PUBLIC+1) & (rows[:,2]==0))
    if not len(idx) or not views:
        return 0
    segments = geo.linestrings(rows[idx][:,[3,4,7,8]].reshape(-1,2,2))
    i,_ = geo.STRtree(geo.points(views)).query(segments,predicate='dwithin',distance=16)
    groups = {}
    for k in idx[np.unique(i)]:
        points = rows[k,3:].astype(float).reshape(2,4)
        p = np.column_stack(to_l93.transform(4.83365+points[:,0]/77800,45.7578-points[:,1]/111140))
        left,top = int(p[0,0]//500)*5, int(np.ceil(p[0,1]/500))*5
        if np.any((p[:,0]-left*100<.32)|(p[:,0]-left*100>499.68)|
                  (top*100-p[:,1]<.32)|(top*100-p[:,1]>499.68)):
            continue
        path = shared/'global_2023'/f'{left}-{top}.laz'
        if path.is_file():
            groups.setdefault(path,[]).append((k,p[0],p[1]))
    count = 0
    for path, group in groups.items():
        hits = {k: [] for k,_,_ in group}
        with laspy.open(path) as las:
            for block in las.chunk_iterator(1000000):
                east,north = np.asarray(block.x),np.asarray(block.y)
                for k,a,b in group:
                    lo,hi = np.minimum(a,b)-.31,np.maximum(a,b)+.31
                    ids = np.flatnonzero((east>=lo[0])&(north>=lo[1])&(east<=hi[0])&(north<=hi[1]))
                    if not len(ids):
                        continue
                    u,v = east[ids]-a[0],north[ids]-a[1]
                    dx,dz = (b-a)/np.linalg.norm(b-a)
                    t = (u*dx+v*dz)/np.linalg.norm(b-a)
                    support = (np.abs(u*dz-v*dx)<.3)&(t>=0)&(t<=1)
                    hits[k].extend(np.asarray(block.z[ids[support]]))
        for k,a,b in group:
            h = np.asarray(hits[k])
            # Keep all returns at pedestrian height including unclassified
            # wall echoes, but exclude the tree canopy and lower shelves.
            h = h[(h>min(rows[k,5],rows[k,9])-.4)&(h<max(rows[k,5],rows[k,9])+2.65)]
            if len(h)<max(30,10*np.linalg.norm(b-a)):
                continue
            # At the outer edge some returns are on the shelf below the
            # lip. Measure the upper cluster, not the combined median.
            ground = np.quantile(h,.63)
            if (np.max(np.abs(rows[k,[5,9]]-ground))<1.12 and
                    np.mean(np.abs(h-ground)<.24)>.53 and
                    np.mean((h>ground+.35)&(h<ground+2.5))<.055):
                rows[k,1] += LOW
                rows[k,[6,10]] = ground+.15
                count += 1
    return count


def main():
    places = public_edges()
    p, kinds, stats, survey, osm = footprint(places)
    print(stats, flush=True)
    rails, materials = railings(survey, osm, p)
    pts, types = divide(np.concatenate([p,rails]),np.concatenate([kinds,materials]))
    types[touches(geo.linestrings(pts[:,:,:2]),places)] |= PUBLIC
    data, codes, retaining, measured = profiles(pts,types)
    tile = (np.floor(data[:,:,0].mean(axis=1)/240)*1000+np.floor(data[:,:,1].mean(axis=1)/240)).astype(int)
    # One row per proposed panel. Its source is recoverable during QA without
    # shipping any raw GIS or laser data. Final cuts are made after kerb fits.
    rows = np.column_stack((tile,codes,retaining,data.reshape(len(tile),8)))
    stats['lowTerraces'] = terraces(rows, survey.views)
    rows = rows[np.argsort(tile,kind='stable')].astype('<f4')
    rows.tofile(root/'survey-walls.f32')
    report = dict(**stats, **measured, proposed=len(rows), types=Counter(map(int,codes)))
    (root/'survey-walls.json').write_text(json.dumps(report,indent=2))
    print(report)
    measure_masonry(rows)


if __name__ == '__main__':
    main()
