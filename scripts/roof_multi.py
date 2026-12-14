"""Piecewise planar modelling of complex roofs from the 25 cm elevation grids.

A small binary partition of the original footprint allows several pitches,
ridges, valleys and stepped sections. It cannot change the road outline.
No mesh samples or laser returns are shipped with the game.
"""
import math
from roof_source import Patch, cv, np
import shapely as geo
from roof_geometry import basis
from roof_wings import directions
from roof_analysis import swatches


def observations(contours, old, angle, pitched):
    rings = [np.asarray(c).reshape(-1,2)/10 for c in contours]
    patch = Patch(rings[0],.25)
    if patch.w*patch.h>500000 or min(patch.w,patch.h)<18:
        return
    laser = patch.get(True)*.01
    inner = cv.erode(patch.region(rings),np.ones((5,5),'B'))>0
    valid = (laser>0)&inner
    if valid.sum()<max(270,inner.sum()*.70):
        return
    row,col = np.nonzero(valid)
    x = patch.x + col*.25 - rings[0][0,0]
    z = patch.z + row*.25 - rings[0][0,1]
    # Keep one fifth entirely out of candidate selection and quality checks.
    # A different fifth controls acceptance of the quantised surface.
    split = (row+2*col)%5
    train, check, test = split>1, split==1, split==0
    y = laser[valid]
    if check.sum()<45 or test.sum()<45:
        return
    lo,hi = np.percentile(y[train],[4,96])
    if hi-lo<1.05 or hi-lo>12 or old[0]+old[1]<hi-2.7 or old[0]+old[1]>hi+3:
        return
    valid[valid] = train
    datum = round(np.median(y[train])*10)
    xyz = np.column_stack([x,z,np.ones(len(x))])
    coords = [(ring-rings[0][0]) for ring in rings]
    previous = np.full(len(x),sum(old))
    if pitched and len(rings)==1 and len(rings[0])==4:
        axis = basis(angle)
        outline = coords[0] @ axis.T
        uv = (xyz[:,:2] @ axis.T-outline.min(0))/np.maximum(np.ptp(outline,0),.1)
        previous -= (1-2*np.minimum(uv,1-uv).min(1))*min(2,old[1]*.2)
    return patch, coords, valid, xyz, y-datum*.1, previous-datum*.1, datum, train, check, test


def local_planes(patch, valid, xyz, y):
    """Least-squares fits on overlapping neighbourhoods. Moment sums ignore
    missing returns and the entirely withheld validation and test positions."""
    def total(v):
        grid = np.zeros(patch.shape)
        grid[valid] = v
        return cv.boxFilter(grid,-1,(7,7),normalize=False)[valid]
    x,z = xyz[:,:2].T
    n = total(1.)
    a,b,c = total(x)/n,total(z)/n,total(y)/n
    xx = total(x*x)/n-a*a
    zz = total(z*z)/n-b*b
    xz = total(x*z)/n-a*b
    xy = total(x*y)/n-a*c
    zy = total(z*y)/n-b*c
    det = xx*zz-xz*xz
    safe = np.maximum(det,1e-6)
    u = (zz*xy-xz*zy)/safe
    v = (xx*zy-xz*xy)/safe
    error = total(y*y)/n-c*c-u*xy-v*zy
    candidates = (n>=16) & (det>.012) & (u*u+v*v<1.21) & (error<.011)
    return np.column_stack([u,v,c-u*a-v*b]), candidates


def surfaces(xyz,y,local,eligible,seed):
    """Sample several plane hypotheses and iteratively remove supported
    panels. A mode needs area, not just a long line of gutter returns."""
    rng = np.random.default_rng(seed)
    if len(xyz)>3600:
        ids = rng.choice(len(xyz),3600,replace=False)
        xyz,y,local,eligible = xyz[ids],y[ids],local[ids],eligible[ids]
    remaining = np.ones(len(xyz),bool)
    threshold = max(48,len(xyz)*.042)
    out = []
    for _ in range(8):
        choices = np.flatnonzero(remaining & eligible)
        if len(choices)<threshold*.38:
            break
        ids = rng.choice(choices,min(60,len(choices)),replace=False)
        pts = xyz[remaining]
        obs = y[remaining]
        # Score without averaging under chimneys or over the next wing.
        fits = local[ids]
        d = np.abs(pts[:,0,None]*fits[:,0]+pts[:,1,None]*fits[:,1]+fits[:,2]-obs[:,None])
        best = int(np.argmin(np.minimum(d,.20).sum(0)))
        value = fits[best]
        for tol in (.30,.20,.16):
            use = remaining & (np.abs(xyz @ value-y)<tol)
            if use.sum()<threshold:
                break
            value = np.linalg.lstsq(xyz[use],y[use],rcond=None)[0]
        if use.sum()<threshold:
            break
        slope = np.linalg.norm(value[:2])
        if slope<.045:
            value = np.array([0.,0.,np.median(y[use])])
        if slope>1.05 or np.linalg.eigvalsh(np.cov(xyz[use,:2].T))[0]<.16:
            break
        out.append(value)
        remaining &= np.abs(xyz @ value-y)>.18
        if remaining.sum()<threshold:
            break
    if len(out)<3:
        return
    planes = np.asarray(out)
    # Quantise the exact functions sent to the game before locating joins.
    scale = np.array([1024,1024,50])
    planes = np.rint(planes*scale)/scale
    if np.count_nonzero(np.linalg.norm(planes[:,:2],axis=1)>.105)<2:
        return
    error = np.abs(xyz @ planes.T-y[:,None])
    scores = error + .35*eligible[:,None]*np.minimum(1,np.linalg.norm(local[:,None,:2]-planes[:,:2],axis=2))
    labels = np.argmin(scores,axis=1)
    reliable = scores.min(1)<.205
    if reliable.mean()<.73:
        return
    return planes, xyz[reliable], labels[reliable]


def cut_line(a,b,c):
    direction = math.atan2(b,a)
    angle = round(direction*65536/math.tau)%65536
    distance = round(-c*100/math.hypot(a,b))
    if abs(distance)>32000:
        return
    return angle, distance


def normal(line):
    angle, distance = line
    a = angle*math.tau/65536
    return np.array([math.cos(a),math.sin(a),-distance*.01])


def partition(planes, points, labels, axes):
    """Build a partition from physical plane intersections or long step
    edges aligned to the principal walls. Never fit a free polygon boundary."""
    n = len(planes)
    counts = np.bincount(labels,minlength=n)
    if min(counts)<24:
        return
    candidates = []
    for i in range(n):
        for j in range(i):
            delta = planes[i]-planes[j]
            if np.linalg.norm(delta[:2])<.075:
                continue
            line = cut_line(*delta)
            if line:
                candidates.append((line,0.))
    for axis in axes:
        along = points[:,:2] @ axis
        ends = [np.percentile(along[labels==i],[2,50,98]) for i in range(n)]
        for i in range(n):
            for j in range(n):
                if i==j:
                    continue
                gap = ends[i][0]-ends[j][2]
                if -1.3<gap<3.8 and ends[i][1]>ends[j][1]:
                    line = cut_line(*axis,-.5*(ends[i][0]+ends[j][2]))
                    if line:
                        candidates.append((line,.012))
    options=[]
    for line, penalty in candidates:
        left = np.bincount(labels[points @ normal(line)<0],minlength=n)
        options.append((line,left,penalty))
    profile = points @ planes.T
    expected = profile[np.arange(len(points)),labels]
    def solve(ids):
        if len(ids)==1:
            return [int(ids[0])]
        # Convex hips and ordinary gables need no arbitrary split through
        # their summit. Intersect the actual planes as a lower envelope.
        use = np.isin(labels,ids)
        fitted = profile[use][:,ids]
        if np.mean(np.abs(fitted.min(1)-expected[use])<.16)>.958:
            return list(map(int,ids))
        masses = counts[ids]
        best = None
        for line,left,penalty in options:
            side = left[ids]>masses*.5
            if side.all() or not side.any():
                continue
            balance = min(masses[side].sum(),masses[~side].sum())
            miss = np.minimum(left[ids],masses-left[ids]).sum()
            cost = miss/balance+penalty+.004*sum(masses)/balance
            if best is None or cost<best[0]:
                best = cost,line,side
        if best is None or best[0]>.24:
            return
        _,line,side = best
        a,b = solve(ids[side]),solve(ids[~side])
        if a is not None and b is not None:
            return (line,a,b)
    return solve(np.arange(n))


def assign(tree,xyz,planes):
    if isinstance(tree,list):
        if len(tree)==1:
            return np.full(len(xyz),tree[0])
        return np.asarray(tree)[np.argmin(xyz @ planes[tree].T,axis=1)]
    line,left,right = tree
    return np.where(xyz @ normal(line)<0,assign(left,xyz,planes),assign(right,xyz,planes))


def halfspace(poly, boundary):
    a = poly[-1]
    d = a @ boundary[:2] + boundary[2]
    out = []
    for b in poly:
        e = b @ boundary[:2] + boundary[2]
        if d*e<0:
            out.append(a+(b-a)*d/(d-e))
        if e<=0:
            out.append(b)
        a,d = b,e
    return out


def regions(tree,planes,constraints=()):
    if isinstance(tree,list):
        for i in tree:
            yield i, constraints+tuple(planes[i]-planes[j] for j in tree if i!=j)
    else:
        line,left,right = tree
        yield from regions(left,planes,constraints+(normal(line),))
        yield from regions(right,planes,constraints+(-normal(line),))


def structure(tree,planes,rings,xyz,groups,train,check,error):
    """Audit the polygons all the way to the eaves, not just at the laser
    returns. Reject slivers, disconnected faces, extrapolated spikes, and
    steps whose immediate surroundings are poorly explained."""
    shape = geo.Polygon(rings[0],rings[1:])
    if not shape.is_valid:
        return
    bbox = geo.get_coordinates(shape.envelope)[:-1]
    low,high = math.inf,-math.inf
    for i, constraints in regions(tree,planes):
        poly = bbox
        for line in constraints:
            poly = halfspace(poly,line)
            if len(poly)<3:
                return
        piece = geo.intersection(shape,geo.Polygon(poly))
        if piece.area<5 or piece.geom_type!='Polygon':
            return
        use = groups==i
        measured = xyz[train & use] @ planes[i]
        bounds = geo.get_coordinates(piece) @ planes[i,:2]+planes[i,2]
        if (len(measured)<max(32,piece.area*3.2) or bounds.min()<measured.min()-.96
                or bounds.max()>measured.max()+.96):
            return
        local = error[check & use]
        if len(local)<9 or np.mean(local<.42)<.75:
            return
        low = min(low,bounds.min())
        high = max(high,bounds.max())
    return low,high


def supported(patch,contours,tree,planes,common,xyz,error,test,photograph):
    """A step between wings must coincide with returns on both sides.
    No input from the final test fold (even an apparent chimney) is used."""
    rings = [np.asarray(c).reshape(-1,2)/10 for c in contours]
    labels = np.zeros(patch.shape,'i')
    y,x = np.nonzero(patch.region(rings))
    points = np.column_stack([x*.25+patch.x-rings[0][0,0], y*.25+patch.z-rings[0][0,1],np.ones(len(x))])
    ids = assign(tree,points,planes)
    labels[y,x] = ids+1
    height = np.zeros(patch.shape,'f')
    height[y,x] = (points*planes[ids]).sum(1)
    edge = np.zeros(patch.shape,bool)
    for axis in (0,1):
        diff = np.abs(height-np.roll(height,1,axis))
        large = (diff>.43) & (labels>0) & (np.roll(labels,1,axis)>0)
        if np.any(large & (diff>4.5)):
            return
        edge |= large | np.roll(large,-1,axis)
    if edge.any():
        good = np.zeros(patch.shape,'B')
        i,j = patch.pixel(xyz[~test,:2]+rings[0][0]).T
        good[j,i] = np.where(error[~test]<.38,1,2)
        for label in np.unique(labels[edge]):
            side = (labels==label) & (good>0)
            yes = cv.boxFilter((side & (good==1)).astype('B'),-1,(9,9),normalize=False)
            seen = cv.boxFilter(side.astype('B'),-1,(9,9),normalize=False)
            take = edge & (labels==label)
            if take.sum()>=5 and np.mean(((yes>=4)&(yes>=seen*.60))[take])<.63:
                return
    if not photograph:
        return []
    pans = [None]+[(0,math.hypot(u,v),[]) for u,v,_ in planes]
    _,values = swatches(patch.get(),labels,pans)
    return [values.get(i+1,common) for i in range(len(planes))]


def measure(record,datum_lookup,reason,photograph=False):
    key,handle,h,_,pitched,rings,colour,angle = record
    base = datum_lookup(rings[0])
    if base is None:
        return
    data = observations(rings,(base,h*.1),angle,pitched)
    if not data:
        reason['support']+=1
        return
    patch,coords,valid,xyz,y,previous,datum,train,check,test = data
    sample = xyz[train]
    local,allowed = local_planes(patch,valid,sample,y[train])
    fits = surfaces(sample,y[train],local,allowed,handle)
    if fits is None:
        reason['planes']+=1
        return
    planes,pts,ids = fits
    axes = [basis(turn)[0] for turn in directions(coords[0],angle)]
    tree = partition(planes,pts,ids,axes)
    if tree is None:
        reason['partition']+=1
        return
    groups = assign(tree,xyz,planes)
    prediction = (xyz*planes[groups]).sum(1)
    error = np.abs(prediction-y)
    before = np.abs(previous-y)
    previous_shape = np.abs(previous+np.median((y-previous)[train])-y)
    new_shape = np.abs(prediction+np.median((y-prediction)[train])-y)
    def score(data):
        return float(np.mean(np.minimum(data,4.)))
    after = score(error[check])
    prior = score(before[check])
    if (after>.215 or np.median(error[check])>.115 or (error[check]<.4).mean()<.89
            or prior-after<.18 or after>.65*prior
            or score(new_shape[check])+.08>.83*score(previous_shape[check])):
        reason['residual']+=1
        return
    extent = structure(tree,planes,coords,xyz,groups,train,check,error)
    if extent is None:
        reason['panel']+=1
        return
    low,high = np.asarray(extent)+datum*.1
    if low<base+2.25 or abs(high-(base+h*.1))>2. or high-low>min(6.5,max(3.2,h*.046)):
        reason['height']+=1
        return
    palette = supported(patch,rings,tree,planes,colour,xyz,error,test,photograph)
    if palette is None:
        reason['step']+=1
        return
    reason['accepted']+=1
    metrics = (len(error[test]), score(before[test]), score(error[test]),
               score(previous_shape[test]), score(new_shape[test]),
               float(before[test].mean()), float(error[test].mean()),
               float(np.mean(error[test]<.5)))
    return planes,tree,datum,palette,metrics,math.floor(low*10-.01)
