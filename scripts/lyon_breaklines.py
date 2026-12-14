"""Intersect verified 3D slope breaks with the edges of the terrain triangles.

Rebuild after lyon_refine.py and fetch-breaklines.py. A crossing belongs to one
edge, even when two adjacent ground triangles use it. Store the observation,
not the expanded triangles. The road mesher has final say about open cuts.
"""
import base64
import json
import zlib
from collections import Counter
from lyon_dem import np, root, local, Transformer, Path, map_coordinates

PROJECT = Transformer.from_crs(2154, 4326, always_xy=True)
# Roads, bridges and tunnel records are observations of different *levels*.
# Never use them to change the free terrain over/under a carriageway.
CODES = ['TALUS', 'MUR', 'FOSSE', 'CRETE', 'THALWEG', 'CHEMIN_DE_FER', 'TERRAIN_DE_SPORT']
SIZE = 240
STEP = 2
CELLS = SIZE // STEP


def local_coords(coords):
    x, z = local(*PROJECT.transform(coords[:, 0], coords[:, 1]))
    return np.column_stack((x, z, coords[:, 2]))


def sample(grid, x, z):
    return map_coordinates(grid, [(z+5760)/STEP, (x+5760)/STEP], order=1, mode='nearest')


def observations():
    with np.load(root/'breaklines.npz') as data:
        types = data['types']
        code = np.full(len(types), -1, np.int8)
        for i, kind in enumerate(CODES):
            code[types == kind] = i
        starts = data['offsets']
        which = np.repeat(code, np.diff(starts))
        which[starts[1:] - 1] = -1
        verts = local_coords(data['coords'])
    ids = np.flatnonzero(which >= 0)
    a, b = verts[ids], verts[ids+1]
    d = np.linalg.norm(b[:, :2]-a[:, :2], axis=1)
    # Reject a vertical end face, the closing edge of a survey ring and
    # zero/missing altitude. A single segment never spans a whole hillside.
    good = ((d > .03) & (d < 80) & (np.abs(b[:, 2]-a[:, 2]) < .63*d+.28)
            & (np.minimum(a[:, 2], b[:, 2]) > 120) & (np.maximum(a[:, 2], b[:, 2]) < 510))
    return a[good], b[good], which[ids[good]]


def crossings(a, b, axis):
    """Vectorised intersections with x, z and x-z grid families.

    Edges are oriented from their minimum grid coordinate. Half-open line
    intervals ensure exactly one sample when a survey vertex is on the grid.
    """
    u = a[:, axis] if axis < 2 else a[:, 0]-a[:, 1]
    v = b[:, axis] if axis < 2 else b[:, 0]-b[:, 1]
    first = np.ceil(np.minimum(u, v)/STEP).astype(int)
    count = np.ceil(np.maximum(u, v)/STEP).astype(int)-first
    idx = np.repeat(np.arange(len(a)), count)
    level = (first-count.cumsum()+count)[idx] + np.arange(len(idx))
    t = (level*STEP-u[idx])/(v[idx]-u[idx])
    p = a[idx]+(b[idx]-a[idx])*t[:, None]
    w = p[:, 1 if axis == 0 else 0] / STEP
    start = np.floor(w).astype(int)
    frac = w-start
    if axis == 0:
        return idx, level, start, frac, p
    if axis == 1:
        return idx, start, level, frac, p
    return idx, start, start-level, frac, p


def supported(grid, a, b, code, axis):
    idx, i, j, f, p = crossings(a, b, axis)
    x, z, y = p.T
    valid = ((i >= -2880) & (i < 3600) & (j >= -2880) & (j < 3840)
             & (f > .05) & (f < .95))
    # Never displace the common edge of a tile. A cross-tile street cut may
    # own the other half. Diagonals have both halves in the current tile.
    if axis < 2:
        valid &= (i if axis == 0 else j) % CELLS != 0
    idx, i, j, f, x, z, y = [s[valid] for s in (idx, i, j, f, x, z, y)]
    kind = code[idx]
    dx, dz = (b[idx, :2]-a[idx, :2]).T
    length = np.hypot(dx, dz)
    nx, nz = dz/length, -dx/length
    left = sample(grid, x-2.25*nx, z-2.25*nz)
    right = sample(grid, x+2.25*nx, z+2.25*nz)
    start = grid[j+2880, i+2880]
    end = grid[j+2880+(axis != 1), i+2880+(axis != 0)]
    base = start + (end-start)*f
    low = np.minimum(np.minimum(left, right), np.minimum(start, end))
    high = np.maximum(np.maximum(left, right), np.maximum(start, end))
    # Preserve a crest/toe confirmed by the class-2 terrain on either side.
    # An uncorroborated top of fence or a former building is not terrain.
    relief = high-low
    wall = kind == 1
    gap = np.abs(y-base)
    good = ((relief > np.where(wall, .52, .26)) & (gap > .105)
            & (gap < np.where(wall, 2.85, 1.65))
            & (y >= low-.32) & (y <= high+.32))
    # Two lines can cross the same edge. Select the most strongly supported
    # break, preferring central intersections over slivers at grid corners.
    weight = gap*np.minimum(1, relief)*np.minimum(.28, np.minimum(f, 1-f))
    return (i[good], j[good], f[good], y[good], weight[good], kind[good], gap[good])


def compile_edges():
    grid = np.load(root/'ground-2m.npy', mmap_mode='r')
    a, b, code = observations()
    parts, report = [], {}
    for axis in range(3):
        i, j, f, y, score, kind, gap = supported(grid, a, b, code, axis)
        tile = (i//CELLS)*1000+j//CELLS
        edge = ((j % CELLS)*(CELLS+1)+i % CELLS)*3+axis
        parts.append(np.column_stack((tile, edge, f, y, score, kind, gap)))
    rows = np.concatenate(parts)
    rows = rows[np.lexsort((-rows[:, 4], rows[:, 1], rows[:, 0]))]
    keep = np.r_[True, np.any(np.diff(rows[:, :2], axis=0) != 0, axis=1)]
    report['competing'] = int(len(rows)-keep.sum())
    rows = rows[keep]
    out = {}
    counts = Counter()
    for part in np.split(rows, np.flatnonzero(np.diff(rows[:, 0]))+1):
        if not len(part):
            continue
        key = int(part[0, 0])
        # Five bytes per target before compression. XY at ~1 cm, NGF at 5 cm.
        packed = np.empty(len(part), dtype=[('edge', '<u2'), ('f', 'u1'), ('y', '<u2')])
        packed['edge'] = np.diff(part[:, 1], prepend=0)
        packed['f'] = np.rint(part[:, 2]*255)
        packed['y'] = np.rint(part[:, 3]*20)
        counts.update(CODES[int(c)] for c in part[:, 5])
        out[key] = base64.b64encode(zlib.compress(packed.tobytes(), 9)).decode()
    dst = Path('src/map/breaklines.js')
    dst.write_text('// Métropole de Lyon · scripts/lyon_breaklines.py\nexport default '
                   + json.dumps(out, separators=(',\n', ':'))+'\n', encoding='utf8')
    report.update(segments=len(a), observations=len(rows), sourceTypes=counts, tiles=len(out),
                  bytes=dst.stat().st_size, medianDelta=float(np.median(rows[:, 6])))
    (root/'terrain-breaks.json').write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == '__main__':
    compile_edges()
