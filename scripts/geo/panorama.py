"""Lightweight horizon beyond the 240 m street and district sectors.

Each independently streamable kilometre group contains 16 independently
maskable surfaces. No additional downloads or raster inputs. Heights are NGF
decimetres. Roof colour is already quantised to RGB565 by the roof survey.
"""
import base64
from collections import Counter, defaultdict
import json
from struct import pack, unpack_from
import zlib

from municipal_fit import ASSETS, block, footprint_key, geo, np, source, surface
from roof_level import roof_levels

SIZE = 240
STEP = 20
COUNT = SIZE // STEP + 1
GRID = np.meshgrid(*(np.arange(COUNT)*STEP,)*2)
TALL = 525


def colours(data):
    if not data:
        return {}, {}
    b = zlib.decompress(base64.b64decode(data))
    models, outlines = unpack_from('<HH', b)
    at = 4
    def u24(i):
        return int.from_bytes(b[i:i+3], 'little')
    a, f = {}, {}
    for _ in range(models):
        idx, rgb = unpack_from('<H4xH', b, at)
        a[idx] = rgb
        at += 12 + u24(at+9)
    for _ in range(outlines):
        f[u24(at)] = unpack_from('<H', b, at+3)[0]
        kind = b[at+7]
        at += 10 + b[at+9]*8 + {254:17, 253:3, 252:b[at+8]}.get(kind, 0)
    assert at == len(b)
    return a, f


def project(xyz, indices):
    """Project the actual roof triangles, including disconnected wings."""
    v = np.asarray(xyz, dtype=np.int64).reshape(-1, 3)
    y = v[:, 1]
    lo, hi = int(y.min()), int(y.max())
    tris = np.asarray(indices).reshape(-1, 3)
    p = v[tris][:, :, [0,2]]
    u, w = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    valid = (np.abs(u[:, 0]*w[:, 1]-u[:, 1]*w[:, 0])>2) & (y[tris].max(axis=1)>lo+4)
    if not np.any(valid):
        return
    poly = geo.union_all(geo.polygons(p[valid]*.1), grid_size=.1)
    # A chimney or antenna should not raise the whole block.
    top = min(hi, max(lo+5, round(np.percentile(y[tris[valid]], 80))))
    return poly, lo, top


def build(assets, key, stats):
    tiles, models, municipal, renewals, volumes, roof, terraces, levels = assets
    step, deltas, areas, footprints, _, points, *_ = block(tiles, key)
    rows = block(models, key)
    hidden = set()
    col, row = round(key/1000), key-round(key/1000)*1000
    x0, z0 = col*SIZE, row*SIZE
    if key in municipal:
        version, offset, replaced, more = block(municipal, key)
        assert version == 1 and len(rows) == offset
        hidden = {i for i, ident in replaced if footprint_key(footprints[i][3])==ident}
        rows.extend(more)
    vm = block(volumes, key) or {}
    vm.update(block(terraces, key) or {})
    ca, cf = colours(roof.get(key))
    heights = np.cumsum(deltas).reshape((SIZE//step+1,)*2)
    gx, gz = (g / step for g in GRID)
    a, b = (np.minimum(g.astype(int), SIZE//step-1) for g in (gx, gz))
    u, v = gx-a, gz-b
    surface_grid = np.rint((1-v)*((1-u)*heights[b,a]+u*heights[b,a+1])+
                           v*((1-u)*heights[b+1,a]+u*heights[b+1,a+1])).astype(int)
    green = np.zeros_like(surface_grid, dtype=bool)
    water = []
    for kind, rings, *level in areas:
        if kind not in ('water','green'):
            continue
        p = surface(rings)
        if p.area < 55:
            continue
        if not p.is_valid:
            p = geo.make_valid(p)
        mask = geo.intersects_xy(p, GRID[0]+x0, GRID[1]+z0)
        if kind == 'green':
            green |= mask
        else:
            low, high = level[0], level[-1]
            surface_grid[mask] = np.minimum(surface_grid[mask], min(low, high)-9)
            # Use metric shores, including islands. Adjacent sectors share clipped nodes.
            tri = geo.constrained_delaunay_triangles(p.simplify(1.0))
            for t in geo.get_parts(tri):
                pts = [(round(x-x0), round(z-z0)) for x,z in list(t.exterior.coords)[:3]]
                if len(set(pts)) == 3:
                    water.append(pack('<hhHhhHhhH',
                                      *(v for x,z in pts for v in (x,z,round(low+(high-low)*z/SIZE)))))
    surface_grid |= green.astype(int) << 15
    packed = bytearray([col%4*4+row%4])
    packed += surface_grid.astype('<u2').tobytes()
    packed += pack('<H', len(water)) + b''.join(water)
    stats['water'] += len(water)
    blocks = []

    def add(shape, bottom, top, colour, bridge=False):
        if top-bottom < 38 and not bridge:
            return
        if not shape.is_valid:
            shape = geo.make_valid(shape)
        for part in geo.get_parts(shape):
            if part.geom_type != 'Polygon' or part.area < 55:
                continue
            poly = geo.set_precision(part.simplify(1.75), 2)
            for piece in geo.get_parts(poly):
                if piece.geom_type != 'Polygon' or piece.is_empty or piece.area < 48:
                    continue
                pts = list(piece.exterior.coords)[:-1]
                coords = [round((v-org)/2)+64 for xy in pts for v,org in zip(xy, (x0,z0))]
                n = len(pts)
                if n>126:
                    stats['complex'] += 1
                    continue
                flags = n | (128 if bridge else 0)
                # Full-size industrial halls may overhang the owner by >128 m.
                wide = min(coords)<0 or max(coords)>255
                b = pack('<BHHH', flags, bottom | (32768 if wide else 0), top, colour)
                blocks.append(b+(pack('<%dh' % len(coords), *coords) if wide else bytes(coords)))
                stats['vertices'] += n
                stats['bridges' if bridge else 'roofs'] += 1

    for idx, (bridge, xyz, indices, *_) in enumerate(rows):
        if not indices:
            continue
        lo, hi = min(xyz[1::3]), max(xyz[1::3])
        if not bridge and (hi-lo < 45 or hi-lo >= TALL):
            continue
        shape = project(xyz, indices)
        if shape:
            p, base, top = shape
            add(p, base if not bridge else max(base, top-22), top, ca.get(idx, 0xA369 if not bridge else 0x738E), bridge)
    footprints += renewals.get(key, [])
    for idx, (h, style, _, rings, *_) in enumerate(footprints):
        if h>=TALL or idx in hidden or (h < 50 and str(footprint_key(rings)) not in vm):
            continue
        x, z = rings[0][:2]
        gx = min(SIZE//step, max(0, round((x*.1-x0)/step)))
        gz = min(SIZE//step, max(0, round((z*.1-z0)/step)))
        base = int(heights[gz,gx])
        uid = footprint_key(rings)
        top = round(10*levels.get(key, {}).get(uid, (base+h)/10))
        ink = cf.get(uid, 0x8CB2 if style else 0xB34A)
        vol = vm.get(str(uid))
        if vol:
            _, _, base, top, _, tiers = vol
            if max((s[0] for s in tiers), default=top)-base >= TALL:
                continue
            for y, parts, *_ in tiers:
                for outer, *holes in parts:
                    add(surface([outer]), base, y, ink)
        add(surface(rings), base, top, ink)
    packed += pack('<H', len(blocks)) + b''.join(blocks)

    crowns = {}
    for kind, x, z, *shape in points:
        if kind not in ('tree', 'wood'):
            continue
        h = round(shape[0] if shape and isinstance(shape[0], (float, int)) and shape[0] else 9)
        x, z = round(x*.1)-x0, round(z*.1)-z0
        if h<7 or not (0<=x<=240 and 0<=z<=240):
            continue
        cell = x//15,z//15
        prev = crowns.get(cell, (0,0,0,0))
        crowns[cell] = max((h,x,z),prev[:3]) + (prev[3]+1,)
    packed += pack('<H', len(crowns))
    for h, x, z, count in crowns.values():
        packed += bytes((x,z,min(h,45),min(count,8)))
    stats['crowns'] += len(crowns)
    return col//4*1000+row//4, bytes(packed)


def main():
    assets = [source(name) for name in ('tiles','models','municipal','renewals','volumes','roof','terraces')]
    assets.append(roof_levels())
    stats = Counter()
    groups = defaultdict(list)
    for n,key in enumerate(sorted(assets[0])):
        group, data = build(assets, key, stats)
        groups[group].append(data)
        if n%250 == 0:
            print(n, dict(stats), flush=True)
    output = {}
    for group, items in groups.items():
        raw = bytes([80, 1, len(items)])+b''.join(items)
        payload = zlib.compress(raw, 9)
        output[group] = base64.b64encode(payload).decode('ascii')
        stats['bytes'] += len(payload)
        stats['groups'] += 1
        stats['sectors'] += len(items)
    print(dict(stats))
    assert not stats['complex']
    (ASSETS/'panorama.js').write_text('// Generated by scripts/geo/panorama.py\nexport default '+json.dumps(output,separators=(',',':'))+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
