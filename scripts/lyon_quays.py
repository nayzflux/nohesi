"""Fit the top of each bank independently of the river surface and bridge deck.

Run after pack-lyon.py, fetch-pcrs.py --quays and fetch-breaklines.py.
Métropole de Lyon (Licence Ouverte 2.0), Quai fluvio-maritime and
Lignes de rupture de pente 3D. The original OSM polygon remains the shared
water boundary for rendering, terrain collision and navigation.
"""
import base64
import json
import zlib

from lyon_breaklines import local_coords, sample, np, root, Path
import shapely as geo


def observations(name):
    with np.load(root / (name+'.npz')) as file:
        sizes = np.diff(file['offsets'])
        keep = np.ones(len(sizes), bool)
        if name == 'breaklines':
            keep = np.isin(file['types'], ['BORD_SURFACE_D_EAU','BORD_PLAN_D_EAU'])
        xyz = local_coords(file['coords'][np.repeat(keep, sizes)])
    mask = np.ones(len(xyz), bool)
    mask[sizes[keep].cumsum()-1] = False
    j = np.flatnonzero(mask)
    seg = np.stack((xyz[j], xyz[j+1]), axis=1)
    return seg[np.linalg.norm(xyz[j,:2]-xyz[j+1,:2], axis=1) > .08]


def source():
    tiles = Path('src/map/tiles.js').read_text(encoding='utf8')
    packed = json.loads(tiles.split('export default ')[1].strip().rstrip(';'))
    nodes, shore, paths = set(), [], []
    for key, text in packed.items():
        tile = json.loads(zlib.decompress(base64.b64decode(text)))
        for kind, width, bridge, p, *_ in tile[4]:
            if bridge or kind not in ('cycleway','bankCycle','bankWalk','pedestrian'):
                continue
            w = (width/10 or (2.7 if kind in ('bankCycle','cycleway') else 4))/2
            paths.extend([((x/10,z/10,w),(X/10,Z/10,w)) for x,z,X,Z in
                          zip(p[::2],p[1::2],p[2::2],p[3::2]) if x!=X or z!=Z])
        if len(tile)<7 or not tile[6]:
            continue
        x0 = round(int(key)/1000)*240
        z0 = (int(key)-round(int(key)/1000)*1000)*240
        for cell, _ in tile[6]:
            x, z = x0+4*(cell%60), z0+4*(cell//60)
            nodes.update((x+u,z+v) for u in range(-6,11,2) for v in range(-6,11,2))
        for kind, rings, *h in tile[2]:
            if kind != 'water':
                continue
            for ring in rings:
                p = np.array(ring).reshape(-1,2)/10
                y = (h[0]+(p[:,1]-z0)*(h[-1]-h[0])/240)/10
                a = np.column_stack((p, y))
                for u,v in zip(a,np.roll(a,-1,axis=0)):
                    # The clipping edges of adjacent tiles are not the bank.
                    if any(u[k]==v[k] and u[k]%240==0 for k in (0,1)):
                        continue
                    if np.linalg.norm(u[:2]-v[:2]) > .05:
                        shore.append((u,v))
    return np.array(sorted(nodes)), np.array(shore), np.array(paths)


def project(p, lines):
    tree = geo.STRtree(geo.linestrings(lines[:,:,:2]))
    a,b = lines[tree.nearest(geo.points(p))].transpose(1,0,2)
    delta = b-a
    direction = delta[:,:2]
    length = np.linalg.norm(direction,axis=1)
    tangent = direction/length[:,None]
    t = np.clip(np.sum((p-a[:,:2])*tangent,axis=1)/length,0,1)
    hit = a + t[:,None]*delta
    distance = np.linalg.norm(hit[:,:2]-p,axis=1)
    return hit, tangent, distance, np.min([a[:,2],b[:,2]],axis=0)>120


def fit():
    nodes, shore, paths = source()
    grid = np.load(root/'ground-2m.npy', mmap_mode='r')
    hit, tangent, distance, _ = project(nodes, shore)
    keep = distance <= 11
    nodes, hit, tangent = nodes[keep],hit[keep],tangent[keep]
    water = hit[:,2]
    p = hit[:,:2]
    # Never infer a quay from one perpendicular jetty crossing a shoreline.
    def evidence(name, limit):
        q, t, d, known = project(p, observations(name))
        ok = (d < limit) & (np.abs(np.sum(tangent*t,axis=1)) > .90)
        return q, known, ok
    q, known, stone = evidence('pcrs-quays', 1.65)
    b, valid, same = evidence('breaklines', 1.9)
    same &= valid & (np.abs(b[:,2]-water) < 1.05)
    keep = stone|same
    nodes,p,tangent,water,q,b,stone,same,known = (
        row[keep] for row in (nodes,p,tangent,water,q,b,stone,same,known))
    edge = np.where(stone[:,None], q[:,:2], b[:,:2])
    normal = np.column_stack((-tangent[:,1],tangent[:,0]))
    def level(d):
        # Median along the coast rejects solitary pontoons, steps and piers.
        return np.median([sample(grid, *(edge+d*normal+s*tangent).T)
                          for s in (-3.5,0,3.5)],axis=0)
    normal[level(-4)>level(4)] *= -1
    depth = ((nodes-edge)*normal).sum(axis=1)
    low,near,far = level(1.7),level(3.2),level(5.2)
    base = sample(grid,*nodes.T)
    # Breaklines describe the waterline. Only a separate PCRS height can
    # be the top of a wall. Where it is absent require a corroborating shelf.
    measured = stone & known & (q[:,2]>water+.13) & (q[:,2]<water+7) & (np.abs(q[:,2]-low)<1.6)
    lip = np.where(measured, q[:,2], low)
    abrupt = (near>water+1.25) & (np.abs(near-far)<.6) & (near>low+.36)
    lip = np.where(abrupt & ~measured,near,lip)
    built = stone | abrupt
    lip = np.where(built,np.maximum(water+.10,lip),np.maximum(water+.04,np.minimum(low,water+.25)))
    # A cycleway on a high terrace is not the lower shelf at the toe.
    # Protect its full width only when the DEM supports a parallel path.
    path, axis, away, _ = project(nodes,paths)
    centre = np.median([sample(grid,*(path[:,:2]+s*axis).T) for s in (-3.5,0,3.5)],axis=0)
    lateral = ((path[:,:2]-edge)*normal).sum(axis=1)
    # Sample the path at the grid vertex, not the toe: on bends they do
    # not have a common normal. Let the shelf roll off beyond the pavement.
    beyond = np.maximum(0,away-np.minimum(path[:,2],2.3))
    pathfit = ((built | (centre>water+1.85)) & (lateral>1.3) & (lateral<11)
               & (np.abs((tangent*axis).sum(axis=1))>.78)
               & (np.abs(centre-far)<3.15) & (centre>water+.24)
               & ((beyond<3.1)|(depth<lateral)) & (depth>.45) & (np.abs(centre-base)<3.8))
    # Ease the *whole* profile from the landing to the terrace. Abruptly
    # switching at the outermost bike-lane vertex leaves triangular teeth
    # along a diagonal bank. The inland edge rolls back into the hillside.
    run = np.maximum(2.4,lateral-np.minimum(path[:,2],2.3)-1.65)
    t = np.clip((depth-.7)/run,0,1)
    rise = np.maximum(0,centre-.04-lip)*t*t*(3-2*t)
    target = np.where(pathfit, lip+np.maximum(0,rise-.095*beyond**2*(depth>lateral)), lip)
    keep = ((stone|same) & ((np.abs(depth)<2.95)|pathfit)
            & (target<water+7.5) & (base>water-.9) & (base<water+8))
    # One value per global 2m vertex, including vertices on tile boundaries.
    tag = np.where(stone,3,np.where(built,2,1))
    stats = dict(vertices=int(keep.sum()), pcrs=int((keep&stone).sum()),
                 measuredZ=int((keep&measured).sum()), waterBreak=int((keep&same).sum()),
                 pathShelf=int((keep&pathfit).sum()))
    return nodes[keep], target[keep], tag[keep], pathfit[keep], stats


def main():
    points, heights, tags, shelves, stats = fit()
    if not len(points) or not np.isfinite(heights).all():
        raise ValueError('Missing or invalid bank observations')
    x,z = points.T
    tile = (x//240)*1000 + z//240
    index = (z%240//2)*120+x%240//2
    # 2.5 cm from 140 m NGF, one bit for a supported path terrace.
    levels = np.rint((heights-140)*40).astype(int)
    if levels.min() < 1 or levels.max() >= (1<<13):
        raise ValueError(f'Unsupported bank elevations {heights.min()} to {heights.max()}')
    packed = levels + (shelves.astype(int)<<13) + (tags<<14)
    order = np.lexsort((index,tile))
    data = {}
    for ids in np.split(order,np.flatnonzero(np.diff(tile[order]))+1):
        rows = np.column_stack((np.diff(index[ids],prepend=0),packed[ids])).astype('<u2')
        data[int(tile[ids[0]])] = base64.b64encode(zlib.compress(rows.tobytes(),9)).decode()
    dst = Path('src/map/quays.js')
    dst.write_text('// Métropole de Lyon · scripts/lyon_quays.py\nexport default '
                   + json.dumps(data,separators=(',\n',':'))+'\n',encoding='utf8')
    print(stats, len(data), 'tiles,', dst.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
