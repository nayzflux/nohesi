"""Measure masonry in the original CRAIG Lyon point clouds, offline.

Run after lyon_walls.py and lyon_enclosures.py, before survey-walls.mjs.
The cache stores only narrow strips of returns on known masonry. It is
independent of the vertical fit, never shipped and safe to rebuild by tile.
"""
import argparse
import base64
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import time
import zlib

from lyon_breaklines import np, root, sample
from lyon_dem import shared, to_l93
import laspy


CACHE = Path(os.environ.get('LYON_WALL_CACHE', 'F:/lyon-work/wall-laser' if os.name == 'nt'
                            else '.geo/wall-laser'))
STRIP = .72
RETURN = np.dtype([('u','u1'), ('v','i1'), ('z','<u2'), ('kind','u1')])


def osm_stone():
    """Exactly the control lines after path, gate and building exclusions.

    Index the *encoded* edge and its original subdivision, never a nearest
    wall: opposing sides of a stair can be separated by less than a metre.
    Keep explicitly tagged heights and non-masonry barriers as supplied.
    """
    src = Path('src/map/enclosures.js').read_text(encoding='utf8')
    data = json.loads(src.split('export default ')[1])
    keys, points = [], []
    for key, block in data.items():
        tile = int(key)
        i = round(tile/1000)
        decoded = json.loads(zlib.decompress(base64.b64decode(block)))
        for record, (style, h, x, z, *deltas) in enumerate(decoded):
            if style > 3 or h != (32 if style == 3 else 16):
                continue
            x, z = 240*i+x/10, 240*(tile-1000*i)+z/10
            for edge, (dx, dz) in enumerate(zip(deltas[::2], deltas[1::2])):
                dx, dz = dx/10, dz/10
                n = int(np.ceil(np.hypot(dx,dz)/3.6))
                for k in range(n):
                    keys.append((tile,record,edge,k))
                    points.append((x+dx*k/n,z+dz*k/n,x+dx*(k+1)/n,z+dz*(k+1)/n))
                x, z = x+dx, z+dz
    return np.asarray(keys), np.asarray(points)


def targets(rows):
    # PCRS 01, 02, 06 and OSM retaining faces. Skip real fences,
    # parapets and sight-line terraces, even where an object stands behind.
    codes = rows[:,1].astype(int)
    eligible = (np.isin(codes & 7, [1,2,6]) | (codes & 32 != 0)) & (codes & 64 == 0)
    indices = np.flatnonzero(eligible)
    keys, osm = osm_stone()
    xy = np.vstack((rows[indices][:,[3,4,7,8]],osm)).reshape(-1,2,2)
    return indices, keys, xy


def jobs(xy):
    """Cover both sides of each 500 m LAZ seam. Empty strips are legal."""
    x,z = xy.reshape(-1,2).T
    e,n = to_l93.transform(4.83365+x/77800,45.7578-z/111140)
    p = np.column_stack((e,n)).reshape(-1,2,2)
    first = np.floor((p.min(axis=1)-STRIP)/500).astype(int)
    last = np.floor((p.max(axis=1)+STRIP)/500).astype(int)
    buckets = {}
    for i, ((a,b),(c,d)) in enumerate(zip(first,last)):
        for w in range(a,c+1):
            for h in range(b,d+1):
                buckets.setdefault((5*w,5*(h+1)),[]).append(i)
    for (a,b),ids in sorted(buckets.items()):
        name = f'{a}-{b}'
        path = shared/'global_2023'/(name+'.laz')
        if path.is_file():
            yield path, np.asarray(ids), p[ids]-[100*a,100*b-500]


def spatial_index(p):
    # Associate 2 m cells with the nearby source strips. A point enters
    # a strip at most once, even when both endpoints occupy the same cell.
    lo = np.floor((p.min(axis=1)-STRIP)/2).astype(int).clip(0,249)
    count = np.floor((p.max(axis=1)+STRIP)/2).astype(int).clip(0,249)+1-lo
    n = np.prod(count,axis=1)
    ids = np.repeat(np.arange(len(p)), n)
    index = np.arange(len(ids))+(n-n.cumsum())[ids]
    cell = lo[ids,0]+index%count[ids,0]+250*(lo[ids,1]+index//count[ids,0])
    sizes = np.bincount(cell,minlength=62500)
    return sizes, sizes.cumsum()-sizes, ids[np.argsort(cell)]


def collect(job):
    path, ids, p = job
    target = CACHE/(path.stem+'.npz')
    # Coordinate changes invalidate this cell even when the count is equal.
    meta = path.stat()
    digest = hashlib.sha256(f'v1:{STRIP}:{meta.st_size}:{meta.st_mtime_ns}'.encode())
    digest.update(p.tobytes())
    key = digest.hexdigest()
    if target.exists():
        with np.load(target,allow_pickle=False) as data:
            if str(data['key'])==key:
                return path.stem, 0, target.stat().st_size
    left,bottom = map(int,path.stem.split('-'))
    a,b = p[:,0],p[:,1]
    length = np.linalg.norm(b-a,axis=1)
    unit = (b-a)/length[:,None]
    sizes, start, panels = spatial_index(p)
    found, groups = [], []
    with laspy.open(path) as las:
        head = las.header
        if not (np.allclose(head.scales,.01) and np.allclose(head.offsets,0)):
            raise ValueError(f'Unsupported units: {path}')
        for block in las.chunk_iterator(2000000):
            x = block.X-left*10000
            z = block.Y-(bottom-5)*10000
            cell = (x//200).clip(0,249)+250*(z//200).clip(0,249)
            hit = np.flatnonzero(sizes[cell])
            if not len(hit):
                continue
            cell = cell[hit]
            n = sizes[cell]
            i = np.repeat(np.arange(len(hit)),n)
            j = panels[np.arange(len(i))+(start[cell]+n-n.cumsum())[i]]
            i = hit[i]
            dx,dz = x[i]*.01-a[j,0], z[i]*.01-a[j,1]
            u = dx*unit[j,0] + dz*unit[j,1]
            v = dz*unit[j,0] - dx*unit[j,1]
            good = (u>=0)&(u<length[j])&(np.abs(v)<STRIP)&(block.Z[i]>12000)&(block.Z[i]<51000)
            i,j = i[good],j[good]
            data = np.empty(len(i),dtype=RETURN)
            data['u'] = np.floor(256*u[good]/length[j]).clip(0,255)
            data['v'] = np.rint(v[good]*100)
            data['z'] = block.Z[i]
            # Multiple echoes are characteristic of foliage. The LAS
            # classification alone can put a blank stone wall in class 4.
            single = np.asarray(block.number_of_returns)[i]==1
            data['kind'] = np.asarray(block.classification)[i] | (single.astype('u1')<<7)
            found.append(data)
            groups.append(j)
    group = np.concatenate(groups) if groups else np.empty(0,dtype=int)
    raw = np.concatenate(found)[np.argsort(group)] if found else np.empty(0,dtype=RETURN)
    counts = np.bincount(group,minlength=len(ids)).astype('<i4')
    tmp = target.with_suffix('.tmp.npz')
    np.savez(tmp, key=key, counts=counts, raw=raw)
    tmp.replace(target)
    return path.stem, len(raw), target.stat().st_size


def process(items, workers):
    CACHE.mkdir(parents=True,exist_ok=True)
    total = size = 0
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for index,(name,n,stored) in enumerate(pool.map(collect,items),1):
            total += n
            size += stored
            if len(items)<=15 or index%10==0 or index==len(items):
                print(f'{index}/{len(items)} · {name} · {total:,} new samples · '
                      f'{size/1e6:.1f} MB · {time.monotonic()-start:.1f} s', flush=True)


def wall_plane(raw, base, length, diagnostics=False, canopy=False):
    """Fit a vertical or slightly battered wall, then seek its coping.

    The return class is advisory except for known roofs: Lyon has masonry
    tagged as vegetation. Require a narrow plane with support across both
    axes, not a trunk, a hedge, or a few echoes at upper-storey height.
    """
    if len(raw)<32 or length<1.6:
        return
    u = (raw['u'].astype(float)+.5)/256
    y = raw['z']*.01-base[0]-u*(base[1]-base[0])
    kind = raw['kind']
    single = kind>=128
    building = (kind&127)==6
    valid = ~building if canopy else ~building&single
    keep = (y>.34)&(y<10.5)&valid
    if np.count_nonzero(keep&(y>1.92))<12 or np.count_nonzero(keep&(y<1.9))<6:
        return
    v = raw['v']*.01
    # Vote in (batter, offset, height, station) cells. A dense top or
    # ground surface can vote only once per occupied height/station cell.
    h = y[keep]
    batter = np.array([-.10,-.05,0,.05,.10])
    col = ((v[keep]-batter[:,None]*h)/.075+10.5).astype(int).clip(0,20)
    bins = col+np.arange(5)[:,None]*21
    cells = (bins*33+(h/.32).astype(int))*5+(u[keep]*5).astype(int)
    votes = np.bincount(cells.ravel(),minlength=5*21*33*5).reshape(5,21,33,5)>0
    votes = (votes[:,:-2]|votes[:,1:-1]|votes[:,2:]).sum(axis=3)
    lower = votes[:,:,1:7]
    score = 4*lower.sum(axis=2)+2*votes[:,:,7:12].sum(axis=2)+votes[:,:,12:24].sum(axis=2)
    score -= np.abs(np.arange(19)-9)[None,:]
    slope, offset = np.unravel_index(score.argmax(),score.shape)
    line = votes[slope,offset]
    # Require support in the lower wall and successive bands above it.
    if np.count_nonzero(line[1:7])<4:
        return
    stops = np.flatnonzero((line[3:-1]+line[4:])==0)
    end = int(stops[0])+3 if len(stops) else len(line)
    if end<7:
        return
    visible = line[1:end]
    if np.mean(visible>0)<.69 or visible.mean()<1.52:
        return
    close = np.abs(v-batter[slope]*y-(offset-9)*.075)
    # A true coping carries many samples across the length at one
    # height. Measure a mode relative to the sloping foot of the panel.
    top = (close<.53)&(y>1.85)&(y<min(10,end*.32+.68))&valid
    counts = np.bincount((y[top]*10).astype(int),minlength=110)
    peaks = np.convolve(counts,[1,1,1],mode='same')
    peaks[:20] = 0
    centre = (peaks.argmax()+.5)/10
    lip = top&(np.abs(y-centre)<.19)
    if lip.sum()<max(12,length*3) or np.unique((u[lip]*6).astype(int)).size<4:
        return
    cap = np.median(y[lip])
    # Branches can form a high horizontal cluster just above a wall.
    # Require a change of density at a coping, not a random layer of a
    # continuously tall surface. A higher parallel leaf layer is allowed.
    if np.count_nonzero(top&(y>cap+.23)&(y<cap+.62))>.69*lip.sum():
        return
    body = (y>.42)&(y<cap-.35)
    near = body&(close<.125)
    face = near&valid
    count = face.sum()
    if count<max(11,length*1.7) or np.unique((u[face]*6).astype(int)).size<4:
        return
    purity = count/max(1,np.count_nonzero(body&(close<.34)))
    echo = count/max(1,near.sum())
    roof = building&(close<.45)&(y>.25)&(y<cap+.8)
    if purity<.45 or echo<.60 or roof.sum()>.18*count:
        return
    # A trunk near a hedge or an isolated post does not span the panel.
    band = ((y[face]-.42)*3/(cap-.77)).astype(int)
    span = (u[face]*5).astype(int)
    evidence = np.bincount(band*5+span,minlength=15).reshape(3,5)>0
    if evidence.sum()<8 or evidence.sum(axis=1).min()<2:
        return
    if canopy:
        # A first echo in the crown need not invalidate later echoes
        # from a wall. Only on PCRS masonry: require a very clean plane,
        # single-return support on both face and coping, and coverage
        # over nearly the entire panel. No generalisation to hedges.
        if (cap<3.1 or purity<.8 or count<max(35,6*length)
                or lip.sum()<max(40,8*length) or evidence.sum()<12
                or evidence.sum(axis=1).min()<3 or roof.sum()>2
                or single[face].mean()<.2 or single[lip].mean()<.12):
            return
    details = (round(float(purity),2),round(float(echo),2),int(count),int(lip.sum()),
               round(float(batter[slope]),2),round((int(offset)-9)*.075,2))
    if diagnostics:
        return float(cap),details
    return float(cap)


def sections(items):
    # When a panel straddles a LAS tile edge, evaluate the full strip once.
    seen = Counter(i for _,ids,_ in items for i in ids)
    stash = {}
    for path,ids,_ in items:
        with np.load(CACHE/(path.stem+'.npz'),allow_pickle=False) as data:
            points = data['raw']
            counts = data['counts']
        start = 0
        for i,n in zip(ids,counts):
            raw = points[start:start+n]
            start += n
            if seen[i]>1:
                stash.setdefault(i,[]).append(raw.copy())
                if len(stash[i])<seen[i]:
                    continue
                raw = np.concatenate(stash.pop(i))
            yield i,raw


def base_levels(rows, indices, xy):
    grid = np.load(root/'ground-2m.npy',mmap_mode='r')
    base = sample(grid,xy[:,:,0],xy[:,:,1]).astype(float)
    slopes = (rows[indices,2]>0)&(rows[indices,1].astype(int)&32==0)
    # A PCRS line can be the bottom or the top of an embankment. Compare
    # to the upper shelf rather than asking a plane to pass through earth.
    base[:len(indices)][slopes] = rows[indices[slopes]][:,[6,10]]-.15
    return base


def surveyed_foot(xy):
    """Match the original Z before it was reduced to a two-sided bank.

    A sloping PCRS base is often much more accurate than the DEM at a
    cliff, including on an OSM edge which superseded a PCRS duplicate.
    Require overlap, matching direction, valid Z and a plausible grade.
    """
    from lyon_breaklines import local_coords
    from lyon_sources import geo
    with np.load(root/'pcrs-walls.npz') as data:
        points = local_coords(data['coords'])
        selected = np.repeat(np.isin(data['types'].astype(int),[1,2,6]),np.diff(data['offsets']))
        selected[data['offsets'][1:]-1] = False
        j = np.flatnonzero(selected)
        a,b = points[j],points[j+1]
    span = np.linalg.norm(b[:,:2]-a[:,:2],axis=1)
    valid = ((span>.4)&(a[:,2]>120)&(b[:,2]>120)&(a[:,2]<510)&(b[:,2]<510)
             &(np.abs(a[:,2]-b[:,2])<span*.35+.09))
    a,b,span = a[valid],b[valid],span[valid]
    unit = (b[:,:2]-a[:,:2])/span[:,None]
    index = geo.STRtree(geo.linestrings(np.stack((a[:,:2],b[:,:2]),axis=1)))
    mids = xy.mean(axis=1)
    result = np.full((len(xy),2),np.nan)
    for k in range(0,len(xy),20000):
        i,j = index.query(geo.points(mids[k:k+20000]),predicate='dwithin',distance=.47)
        i += k
        ends = xy[i]-a[j,None,:2]
        station = (ends*unit[j,None]).sum(axis=2)
        across = ends[:,:,0]*unit[j,1:2]-ends[:,:,1]*unit[j,0:1]
        error = np.max(np.abs(across),axis=1)
        overrun = np.maximum(0,np.maximum(-station.min(axis=1),station.max(axis=1)-span[j]))
        valid = ((error<.52)&(np.abs(across[:,1]-across[:,0])<.34)&(overrun<1.6))
        pick = np.flatnonzero(valid)
        pick = pick[np.argsort((error+.18*overrun)[pick])]
        best = pick[np.unique(i[pick],return_index=True)[1]]
        source = j[best]
        result[i[best]] = a[source,2:3]+station[best]*(b[source,2:3]-a[source,2:3])/span[source,None]
    return result


def next_coping(raw,j,level,length,anchored=False):
    """Trace a measured coping through a short patch of shadow.

    Search for a dense, narrow ridge ending close to the previous level.
    No unchecked extrapolation and no matching roof/second storey.
    """
    u = raw['u']/256
    y = raw['z']*.01-level
    source = raw['kind']&127
    near = (np.abs(y)<1.9)&(np.abs(raw['v'])<61)
    if np.count_nonzero(near&(source==6))>5:
        return
    keep = near&(source!=6)
    u,y = u[keep],y[keep]
    single = raw['kind'][keep]>=128
    if len(u)<max(30,length*7):
        return
    found = None
    for slope in (0,-.08,.08,-.16,.16):
        h = y-(u-j)*length*slope
        clusters = np.bincount(np.clip(np.rint(h*10).astype(int)+12,0,24),minlength=25)
        smooth = np.convolve(clusters,[1,1,1],mode='same')
        peak = (smooth[7:18].argmax()-5)/10
        lip = np.abs(h-peak)<.17
        count = lip.sum()
        if anchored:
            if count<max(40,length*10):
                continue
        elif count<max(22,length*5) or single[lip].mean()<.36:
            continue
        if np.unique((u[lip]*6).astype(int)).size<5:
            continue
        if np.count_nonzero((h-peak>.21)&(h-peak<.71))>.6*count:
            continue
        if np.count_nonzero((h-peak<-.21)&(h-peak>-.71))>.68*count:
            continue
        score = count/(1+abs(peak))
        if found is None or score>found[0]:
            top = np.median(h[lip])+level
            found = (score,top+(np.array([0,1])-j)*length*slope)
    if found is not None:
        return found[1]


def fit(raw, base, length, canopy=False):
    """Compare a raked coping with a level one on a sloping site."""
    models = [base]
    if abs(base[1]-base[0])>.27:
        models.append(np.full(2,base.mean()))
    best = None
    for foot in models:
        measured = wall_plane(raw,foot,length,True,canopy)
        if measured is None:
            continue
        height,(purity, echo, count, lip, *_rest) = measured
        confidence = min(count,14*length)*purity*echo + .3*min(lip,28*length)
        solid = (count>=max(14,2.4*length) and lip>=max(17,4.2*length) and
                 purity>=.56 and echo>=.66 and height>=2.12)
        if best is None or (solid,confidence)>best[:2]:
            best = solid,confidence,height+foot
    return best


def facade_conflicts(lines):
    """Independent check against a building edge immediately behind a wall.

    A facade can give a perfect plane and a very crisp overhanging eave.
    Check multiple positions so an incidental corner does not erase the
    neighbouring wall. All true crossings were already split upstream.
    """
    import pickle
    from lyon_breaklines import local_coords
    from lyon_sources import geo
    sample_points = (lines[:,0:1]+(lines[:,1:2]-lines[:,0:1])*np.array([.18,.5,.82])[None,:,None])
    points = geo.points(sample_points.reshape(-1,2))
    nearby = np.zeros(len(points),bool)
    with np.load(root/'pcrs-facades.npz') as data:
        xy = local_coords(data['coords'])[:,:2]
        n = np.diff(data['offsets'])
        facades = geo.linestrings(xy,indices=np.repeat(np.arange(len(n)),n))
        nearby[geo.STRtree(facades).query(points,predicate='dwithin',distance=.82)[0]] = True
    shapes = [p for p,_,_,kind,_,_,clearance in pickle.loads((root/'buildings.pkl').read_bytes())
              if kind not in ('roof','carport') and clearance<2]
    nearby[geo.STRtree(shapes).query(points,predicate='dwithin',distance=.57)[0]] = True
    return nearby.reshape(-1,3).sum(axis=1)>=2


def supports_link(raw, cap):
    """Verify an interpolated coping in the presence of partial occlusion.

    Only used between two already measured panels. A gap without point
    support must stay a gap, even if the neighbouring walls are aligned.
    """
    u = raw['u']/256
    y = raw['z']*.01-cap[0]-u*(cap[1]-cap[0])
    kind = raw['kind']
    valid = (kind>=128)&((kind&127)!=6)
    if np.count_nonzero(((kind&127)==6)&(y> -2.6)&(y<.8))>5:
        return False
    lip = valid&(np.abs(y)<.27)
    if lip.sum()<10 or np.unique((u[lip]*5).astype(int)).size<3:
        return False
    # Look below the coping for a stepped run of genuinely coplanar
    # returns. Do not extrapolate a flat crown across a tree or a gate.
    # A wall under a canopy may receive only secondary echoes. Once
    # bracketed by matching copings, use all the non-roof echoes and
    # require a tight, continuous plane through the centre of the gap.
    mid = ((kind&127)!=6)&(y<-.52)&(y> -3.2)
    across = raw['v'][mid]
    if len(across)<12:
        return False
    height = ((-y[mid]-.52)*4/2.68).astype(int)
    station = (u[mid]*5).astype(int)
    offset = np.rint(across/8).astype(int)+9
    bins = np.bincount(offset*20+height*5+station,minlength=19*20).reshape(19,4,5)
    occupied = (bins[2:]+bins[1:-1]+bins[:-2])>0
    return bool(np.any((occupied.sum(axis=(1,2))>=9)&(occupied.any(axis=2).sum(axis=1)==4)))


def join_faces(xy, proposed, seeds, strips, excluded):
    # Only use exact source joints. Driving entrances, gates, stair cuts,
    # narrow paths, and T-junctions must not be joined by proximity.
    nodes = {}
    unit = xy[:,1]-xy[:,0]
    unit /= np.linalg.norm(unit,axis=1)[:,None]
    for i in strips:
        for j,(x,z) in enumerate(xy[i]):
            nodes.setdefault((round(x*100),round(z*100)),[]).append((i,j))
    neighbours = {}
    for pair in nodes.values():
        if len(pair)!=2:
            continue
        (i,j),(k,m) = pair
        if abs(unit[i]@unit[k])<.9:
            continue
        neighbours[i,j] = k,m
        neighbours[k,m] = i,j
    caps = {i: proposed[i].copy() for i in seeds}
    for i,cap in proposed.items():
        if i in seeds or i in excluded:
            continue
        for j in (0,1):
            k,m = neighbours.get((i,j),(None,None))
            if k in seeds and abs(proposed[k][m]-cap[j])<.55:
                caps[i] = cap.copy()
                break
    links = {}
    for i,raw in strips.items():
        if i in caps or i in excluded:
            continue
        a,m = neighbours.get((i,0),(None,None))
        b,n = neighbours.get((i,1),(None,None))
        if a not in caps or b not in caps:
            continue
        cap = np.array([caps[a][m],caps[b][n]])
        if (abs(cap[1]-cap[0])<.28*np.linalg.norm(xy[i,1]-xy[i,0])+.25
                and supports_link(raw,cap)):
            links[i] = cap
    caps.update(links)
    # Continue only on the same recorded wall and for a short distance.
    # A linked section cannot become another unrestricted anchor.
    queue = [(i,j,0.) for i in sorted(seeds) for j in (0,1)]
    for i,j,travel in queue:
        k,m = neighbours.get((i,j),(None,None))
        if k is None or k in caps or k in excluded:
            continue
        length = np.linalg.norm(xy[k,1]-xy[k,0])
        if travel+length>13:
            continue
        measured = next_coping(strips[k],m,caps[i][j],length)
        if measured is not None:
            caps[k] = measured
            queue.append((k,1-m,travel+length))
    for (i,j),(k,m) in neighbours.items():
        if i<k and i in caps and k in caps and abs(caps[i][j]-caps[k][m])<.65:
            caps[i][j] = caps[k][m] = (caps[i][j]+caps[k][m])/2
    return caps, len(links)


def covered_banks(xy,rows,indices,caps,strips,excluded):
    """Track a coping below dense foliage between two measured heights.

    Only raise an existing PCRS retaining panel. One surveyed end must
    coincide with another measured wall. The other can be separated by
    the OSM exclusion strip or an entrance. Never extend the geometry.
    """
    from lyon_sources import geo
    if not caps:
        return {}
    ids = np.asarray(sorted(caps),int)
    tree = geo.STRtree(geo.points(xy[ids].reshape(-1,2)))
    added = {}
    for i,k in enumerate(indices):
        if i not in strips or i in caps or i in excluded:
            continue
        if not rows[k,2] or int(rows[k,1])&7!=1:
            continue
        delta = xy[i,1]-xy[i,0]
        length = np.linalg.norm(delta)
        direction = delta/length
        nearest = tree.nearest(geo.points(xy[i]))
        ends = ids[nearest//2]
        side = nearest%2
        gap = np.linalg.norm(xy[i]-xy[ends,side],axis=1)
        if gap.min()>.025 or gap.max()>2.3:
            continue
        facing = xy[ends,side]-xy[ends,1-side]
        if np.any((facing@direction)*[1,-1]<.9*np.linalg.norm(facing,axis=1)):
            continue
        j = int(gap.argmin())
        level = caps[ends[j]][side[j]]
        far = caps[ends[1-j]][side[1-j]]
        cap = next_coping(strips[i],j,level,length,anchored=True)
        if cap is None or abs(cap[1-j]-far)>.54+.3*gap.max():
            continue
        if np.min(cap-rows[k,[6,10]])<.31:
            continue
        cap[j] = level
        if gap.max()<.025:
            cap[1-j] = far
        added[i] = cap
    return added


def measure(rows, indices, keys, xy, items):
    base = base_levels(rows,indices,xy)
    feet = surveyed_foot(xy)
    length = np.linalg.norm(xy[:,1]-xy[:,0],axis=1)
    proposed, seeds, strips = {}, set(), {}
    for i,raw in sections(items):
        # Skip confirmed low structures. Keep the candidate strips for
        # the small number of shadows bounded by matching neighbours.
        foot = feet[i]
        lower = np.isfinite(foot).all() and np.max(np.abs(foot-base[i]))<6
        low = min(base[i].min(),foot.min()) if lower else base[i].min()
        if len(raw)<32 or length[i]<1.6 or raw['z'].max()<100*(low+1.92):
            continue
        strips[i] = raw.copy()
        match = fit(raw,base[i],length[i])
        if lower and (match is None or not match[0]):
            alternate = fit(raw,foot,length[i])
            if alternate is not None and (match is None or alternate[:2]>match[:2]):
                match = alternate
        if ((match is None or not match[0]) and i<len(indices)
                and int(rows[indices[i],1])&7 in (1,2)
                and len(raw)>=100 and np.count_nonzero(raw['kind']<128)>=25):
            canopy = fit(raw,foot if lower else base[i],length[i],True)
            if canopy is not None:
                match = canopy
        if lower:
            base[i] = np.minimum(base[i],foot)
        if match is None:
            continue
        solid,confidence,cap = match
        proposed[i] = cap
        if solid:
            seeds.add(i)
    print('Planes',len(proposed),'strong',len(seeds),'strips',len(strips), flush=True)
    tested = np.asarray(list(strips),int)
    excluded = set(tested[facade_conflicts(xy[tested])]) if len(tested) else set()
    caps,linked = join_faces(xy,proposed,seeds-excluded,strips,excluded)
    covered = covered_banks(xy,rows,indices,caps,strips,excluded)
    caps.update(covered)
    corrected,osm = {},{}
    for i,cap in caps.items():
        if np.max(cap-base[i])>9.6 or np.min(cap-base[i])<1.46:
            continue
        a,b = (int(round(v*20)) for v in cap)
        if i<len(indices):
            k = int(indices[i])
            if np.mean(cap-rows[k,[6,10]])<.31:
                continue
            corrected[k] = [a,b]
        else:
            tile,record,edge,part = map(int,keys[i-len(indices)])
            osm.setdefault(tile,{})[f'{record}/{edge}/{part}'] = [a,b]
    print('Excluded near buildings',len(set(proposed)&excluded),'links',linked,'covered',len(covered),
          'panels',len(corrected),'OSM',sum(map(len,osm.values())),flush=True)
    return dict(panels=corrected,osm=osm)


def run(rows, workers=3, tiles=None):
    os.environ.setdefault('RAYON_NUM_THREADS','2')
    indices, keys, xy = targets(rows)
    items = list(jobs(xy))
    print(len(indices),'survey panels,',len(keys),'OSM,',len(items),'LAZ cells', flush=True)
    if tiles:
        items = [item for item in items if item[0].stem in tiles]
    if not items:
        raise FileNotFoundError(f'No LAZ tiles in {shared}/global_2023 for the selected survey')
    process(items,workers)
    report = measure(rows,indices,keys,xy,items)
    report['source'] = hashlib.sha256(rows.tobytes()).hexdigest()
    report['osmSource'] = hashlib.sha256(Path('src/map/enclosures.js').read_text(encoding='utf8').encode()).hexdigest()
    filename = 'wall-heights-partial.json' if tiles else 'wall-heights.json'
    (root/filename).write_text(json.dumps(report,separators=(',',':'),sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--tiles', nargs='+')
    options = parser.parse_args()
    rows = np.fromfile(root/'survey-walls.f32',dtype='<f4').reshape(-1,11)
    run(rows,options.workers,options.tiles)


if __name__ == '__main__':
    main()
