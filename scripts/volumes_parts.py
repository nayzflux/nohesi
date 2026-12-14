"""Use surveyed building:part partitions without enlarging the game footprint."""
from functools import lru_cache
from pathlib import Path

from roof_source import cv, np
from roof_geometry import basis, orientation
import shapely as geo

PBF = Path('.geo/lyon.osm.pbf')


def tower_planes(laser, train, datum):
    """Broader height peaks on slabs cluttered with plant and penthouses.
    Require a measured break, not just a histogram of a continuous slope."""
    heights = np.rint(laser[train]*10).astype(int)
    if np.count_nonzero(heights > (datum+22)*10) < .06*len(heights):
        return []
    weights = np.exp(-(np.arange(-32,33)/18)**2)
    density = np.convolve(np.bincount(heights), weights, mode='same')
    candidates = []
    for _ in range(5):
        i = int(np.argmax(density))
        if density[i] < .060*len(heights):
            break
        nearby = abs(heights-i) <= 24
        candidates.append(round(float(np.median(heights[nearby])))/10)
        density[max(i-52,0):i+53] = 0
    candidates.sort()
    if (len(candidates) < 2 or candidates[-1] < datum+23 or
            candidates[-1]-candidates[0] < 12 or min(np.diff(candidates)) < 3):
        return []
    # A nearby pair of returns spanning most of the largest drop should
    # occur along a measurable length of the edge, never at one pixel.
    i = int(np.argmax(np.diff(candidates)))
    lo, hi = candidates[i:i+2]
    kernel = np.ones((7,7), 'B')
    below = cv.dilate((train & (laser <= lo+.25*(hi-lo))).astype('B'),kernel)
    above = cv.dilate((train & (laser >= hi-.25*(hi-lo))).astype('B'),kernel)
    return candidates if np.count_nonzero(below & above) >= 55 else []


@lru_cache(maxsize=1)
def components():
    import osmium

    class Reader(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.factory = osmium.geom.WKBFactory()
            self.shapes = []

        def area(self, obj):
            tags = obj.tags
            kind = tags.get('building:part', 'no')
            if (kind in ('no', 'roof', 'steps', 'balcony') or tags.get('location') == 'underground'
                    or tags.get('min_height', '0') != '0' or tags.get('building:min_level', '0') != '0'):
                return
            try:
                outline = geo.from_wkb(self.factory.create_multipolygon(obj))
            except RuntimeError:
                return
            local = geo.transform(outline, lambda xy: (xy - (4.83365, 45.7578)) * (77800, -111140))
            for shape in geo.get_parts(local):
                if shape.area >= 20 and shape.is_valid:
                    self.shapes.append(shape)

    reader = Reader()
    reader.apply_file(str(PBF), locations=True)
    return geo.STRtree(reader.shapes)


def partition(shape):
    """Only nearly exact partitions. A large overhang, a partial footprint
    or a set of vertically overlapping parts requires a different model."""
    tree = components()
    indices = tree.query(shape)
    if len(indices) < 2:
        return []
    pieces = []
    for k in sorted(indices):
        raw = tree.geometries[k]
        part = shape.intersection(raw)
        if part.area >= raw.area*.94 and part.geom_type == 'Polygon':
            pieces.append(raw)
    if len(pieces) not in range(2, 15):
        return []
    joint = geo.union_all(pieces)
    if joint.intersection(shape).area < .95*shape.area or sum(p.area for p in pieces) > joint.area*1.005:
        return []
    return pieces


def swept_roof(part, points, heights):
    """Find a sloping or curved crown across a principal axis. Require
    support from many strips and reject steps, spikes and isolated returns."""
    if len(heights) < 250 or part.interiors:
        return None
    low, high = np.percentile(heights, (10, 90))
    if high-low < 7:
        return None
    boundary = np.asarray(part.exterior.coords)
    for normal in basis(orientation(boundary)):
        u = points @ normal
        edge = boundary @ normal
        n = int(np.clip(round(np.ptp(edge)/1.1), 8, 24))
        ends = np.linspace(edge.min(), edge.max(), n+1)
        strip = np.clip(np.digitize(u, ends)-1, 0, n-1)
        coords, levels = [], []
        for i in range(n):
            mask = strip == i
            if mask.sum() < 15:
                continue
            values = heights[mask]
            avg = np.median(values)
            if avg < high-32 or np.median(np.abs(values-avg)) > 1.65:
                continue
            coords.append(float(np.median(u[mask])))
            levels.append(round(float(avg), 2))
        if len(levels) < n*.68 or np.ptp(levels) < 6:
            continue
        slopes = np.diff(levels)/np.diff(coords)
        if (np.max(np.abs(slopes)) > 5.2 or np.max(np.diff(coords)) > 2.6*np.ptp(edge)/n
                or np.sum(abs(slopes) > .3) < len(slopes)*.5):
            continue
        dist = np.abs(heights-np.interp(u, coords, levels))
        if np.mean(dist < 1.5) > .65 and np.median(dist) < .75:
            return normal, coords, levels
    return None


def crown(shape, curve, patch, laser, nominal):
    """Slice the cap into planar strips at build time. Share indexed
    boundary vertices so the upper cladding ends exactly on the roof."""
    normal, coords, levels = curve
    tangent = np.array([-normal[1], normal[0]])
    corners = np.asarray(shape.exterior.coords)
    l, r = (corners@tangent).min()-1, (corners@tangent).max()+1
    lo, hi = (corners@normal).min()-1, (corners@normal).max()+1
    cuts = [lo, *[x for x in coords if lo < x < hi], hi]
    points, indices, exterior = {}, [], set()

    def vertex(xz):
        x, z = np.rint(xz*10000).astype(int).tolist()
        y = round(float(np.interp(xz@normal, coords, levels))*100)
        return points.setdefault((x,y,z), len(points))

    for a,b in zip(cuts, cuts[1:]):
        window = geo.Polygon([u*normal+v*tangent for u,v in [(a,l),(a,r),(b,r),(b,l)]])
        part = shape.intersection(window)
        for t in geo.get_parts(geo.constrained_delaunay_triangles(part)):
            tri = [vertex(p) for p in np.asarray(t.exterior.coords)[:-1]]
            if len(set(tri)) != 3:
                return None
            indices.extend(tri)
            for i,j in zip(tri, tri[1:]+tri[:1]):
                exterior.symmetric_difference_update([tuple(sorted((i, j)))])
    if not indices or len(indices) > 720:
        return None
    vertices = np.asarray(list(points))[:, [0,2]]/10000
    # Check the tessellation after packing. Small rounded boundary changes
    # are harmless, but two unmatched internal edges are not.
    for i, j in exterior:
        if shape.boundary.distance(geo.Point((vertices[i]+vertices[j])/2)) > .0002:
            return None
    mast = None
    if nominal > max(levels)+6:
        rows, cols = np.nonzero((laser > max(levels)+6) & (abs(laser-nominal)<6))
        xy = patch.start + np.column_stack((cols,rows))*patch.step
        if (2 <= len(xy) <= 35 and np.ptp(xy, axis=0).max() < 1.5
                and shape.buffer(-.4).contains(geo.MultiPoint(xy))):
            x,z = np.median(xy, axis=0)
            base = np.interp([x,z]@normal, coords, levels)
            mast = [round(x*10),round(z*10),round((base-1)*10),round(laser[rows,cols].max()*10)]
    return [list(points), indices, sorted(exterior), mast, round(shape.area,3)]
