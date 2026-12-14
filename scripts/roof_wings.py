"""Two real roof levels, crossing slopes or an off-centre ridge.

Candidate separators come from re-entrant corners or long, sharp height
steps. A step does not suffice: *both* wings must independently fit a roof,
and together they must predict laser returns reserved for validation.
"""
import math
from collections import Counter

from roof_source import Patch, cv, np
from roof_geometry import basis, fit, fitted_height, orientation
from roof_analysis import swatches


def directions(ring, initial):
    # A minimum rectangle can follow the diagonal of an L-shaped block.
    # Also consider its length-weighted consensus of parallel walls.
    delta = np.roll(ring, -1, axis=0) - ring
    lengths = np.linalg.norm(delta, axis=1)
    angle = np.arctan2(delta[:, 1], delta[:, 0]) * 4
    main = math.atan2(np.sin(angle) @ lengths, np.cos(angle) @ lengths)
    second = round(main * 64 / math.tau) % 64
    turns = [initial % 64]
    if abs((turns[0]-second+32) % 64-32) > 1:
        turns.append(second)
    return [i+k for i in turns for k in (0, 64)]


def candidates(patch, ring, initial, valid, laser):
    # Search for a line of abrupt height changes at least a few metres long.
    # Local peaks and aerials do not normally provide this support.
    midpoints = []
    for axis in (0, 1):
        a = valid & np.roll(valid, -2, axis)
        a &= np.abs(laser - np.roll(laser, -2, axis)) > 1.15
        y, x = np.nonzero(a)
        if len(y):
            midpoints.append(np.column_stack([x, y]) + [axis, 1-axis])
    abrupt = (patch.start + np.vstack(midpoints) * patch.step) if midpoints else np.empty((0, 2))
    edge = np.roll(ring, -1, axis=0) - ring
    before = np.roll(edge, 1, axis=0)
    turn = before[:, 0]*edge[:, 1]-before[:, 1]*edge[:, 0]
    reflex = ring[(turn < 0) == (cv.contourArea(ring.astype('f'), oriented=True) > 0)]
    options = []
    for angle in directions(ring, initial):
        axis = basis(angle)[0]
        u = (ring-ring[0]) @ axis
        proposals = []
        if len(abrupt) >= 13:
            centres = (abrupt-ring[0]) @ axis
            for _ in range(3):
                if len(centres) < 13:
                    break
                peak, count = Counter(np.rint(centres*2).astype(int)).most_common(1)[0]
                near = np.abs(centres-peak*.5)<.51
                if count < 10:
                    break
                proposals.append((int(near.sum()), np.median(centres[near])))
                centres = centres[np.abs(centres-peak*.5)>1.3]
        proposals.extend((8, d) for d in (reflex-ring[0]) @ axis)
        done = []
        for strength, d in proposals:
            if min(d-u.min(),u.max()-d)<2.7 or any(abs(d-j)<.61 for j in done):
                continue
            done.append(d)
            options.append((strength, angle, round(d*10)))
    return sorted(options, reverse=True)[:6]


def split(ring, axis, threshold):
    d = ring @ axis - threshold
    e = np.roll(d, -1)
    ids = np.flatnonzero(d * e < 0)
    nextpoint = np.roll(ring, -1, axis=0)
    shared = ring[ids] + (nextpoint[ids] - ring[ids]) * (d[ids]/(d[ids]-e[ids]))[:, None]
    return [np.vstack([ring[mask], shared]) for mask in (d<=0, d>=0)]


def wing_fit(patch, ring, laser, region, training, testing):
    train = region & training
    hold = region & testing
    if train.sum() < 215 or hold.sum() < 46 or train.sum() < region.sum()*.48:
        return
    angle = orientation(ring)
    form = fit(patch, [ring], laser, train.astype('B'), angle)
    if not form:
        return
    y, x = np.nonzero(hold)
    xy = patch.start + np.column_stack([x, y])*patch.step
    error = np.abs(fitted_height(xy, [ring], angle, form) - laser[y, x]*.01)
    if np.median(error) > .295 or np.mean(error < .55)<.79:
        return
    return angle, form, float(np.minimum(error, 1.).mean())


def wings(contours, initial, height):
    ring = np.asarray(contours[0]).reshape(-1, 2)/10
    area = cv.contourArea(ring.astype('f'))
    if len(contours)>1 or len(ring)>50 or not (82<=area<=3300) or height<5.4:
        return
    patch = Patch(ring,.25)
    if patch.w * patch.h > 230000:
        return
    mask = patch.region([ring])
    inner = cv.erode(mask,np.ones((5,5),'B'))>0
    laser = patch.get(True)
    valid = (laser>0) & inner
    if valid.sum() < max(590, inner.sum()*.72):
        return
    lo, hi = np.percentile(laser[valid]*.01, [7,93])
    if not (1.3 < hi-lo < min(13, height-.8)):
        return
    lines = candidates(patch,ring,initial,valid,laser.astype('f')*.01)
    if not lines:
        return
    row, col = np.indices(patch.shape)
    # Spatially interleaved check points. Never use these in the fitted
    # slope or height, even for the final exported measurements.
    training = valid & ((col + 2*row) % 5 != 0)
    testing = valid & ~training
    best = None
    for _, normal, distance in lines:
        axis = basis(normal)[0]
        pivot = ring[0] @ axis + distance*.1
        dx = (patch.x+col*patch.step)*axis[0]+(patch.z+row*patch.step)*axis[1]-pivot
        left,right = split(ring, axis, pivot)
        a = wing_fit(patch, left, laser, (dx<-.32)&inner, training, testing)
        if not a:
            continue
        b = wing_fit(patch, right, laser, (dx>.32)&inner, training, testing)
        if not b:
            continue
        if not (a[1][0] or b[1][0]):
            continue  # terraces are handled by volumes.py
        floor = min(a[1][2], b[1][2])
        peak = max(a[1][1]+a[1][2], b[1][1]+b[1][2])
        if peak-floor > min(14.,height-2.25) or abs(a[1][2]-b[1][2])>4.5:
            continue
        score = a[2]+b[2]
        if best is None or score<best[0]:
            best = score, normal, distance, a, b, floor, dx
        if score < .265:
            break
    if not best:
        return
    score, normal, distance, a, b, floor, dx = best
    groups = np.where(mask>0, 1+(dx>0).astype('i'),0)
    planes = [None,(a[0],.3 if a[1][0] else 0,[]),(b[0],.3 if b[1][0] else 0,[])]
    _, tones = swatches(patch.get(), groups, planes)
    if len(tones)!=2:
        return
    parts=[]
    for i,(angle,(kind,rise,eave,_),_) in enumerate((a,b),1):
        parts.append((*tones[i], angle, kind, round(rise*10),round((eave-floor)*10)))
    return normal,distance,parts,round(score/2,3)


def offset_ridge(contours, height):
    """Solve two slopes separately: adjoining streets may have different
    eaves, even when both faces share a continuous ridge. Estimate the roof
    axis from gradients modulo pi, then regress each facing independently.
    """
    rings = [np.asarray(c).reshape(-1, 2)/10 for c in contours]
    area = cv.contourArea(rings[0].astype('f'))
    if len(rings)>2 or len(rings[0])>42 or not 31<=area<=2500 or height<3.6:
        return
    patch = Patch(rings[0],.25)
    if patch.w*patch.h>150000:
        return
    inner = cv.erode(patch.region(rings),np.ones((5,5),'B'))>0
    laser = patch.get(True)*.01
    valid = (laser>0) & inner
    if valid.sum()<max(210,.68*inner.sum()):
        return
    low, high = np.percentile(laser[valid],[7,93])
    if not .95<=high-low<=min(height-.7,8):
        return
    row,col = np.indices(valid.shape)
    test = valid & ((3*col+row)%5==0)
    train = valid & ~test
    norm = cv.blur(train.astype('f'),(3,3))
    smooth = cv.blur(laser*train,(3,3))/np.maximum(norm,.001)
    gz,gx = np.gradient(smooth,.25)
    usable = cv.erode((norm>.35).astype('B'),np.ones((3,3),'B'))>0
    magnitude = np.hypot(gx,gz)
    sel = (magnitude>.14) & (magnitude<1.1) & usable
    if sel.sum()<.46*train.sum():
        return
    angles = np.arctan2(gz[sel],gx[sel])
    mean = np.exp(angles*2j).mean()
    if abs(mean)<.45:
        return
    near = np.abs((angles-np.angle(mean)*.5+math.pi/2)%math.pi-math.pi/2)<.33
    if near.sum()<max(100,.53*train.sum()):
        return
    normal = round(np.angle(np.exp(angles[near]*2j).mean())*64/math.pi)%128
    axis = basis(normal)[0]
    limits = rings[0] @ axis
    extent = np.ptp(limits)
    if not 3.4<=extent<90:
        return
    u = (col*.25+patch.x)*axis[0]+(row*.25+patch.z)*axis[1]-limits.min()
    projection = gx*axis[0]+gz*axis[1]
    lines = []
    for sign in (-1,1):
        use = usable & train & (projection*sign>.14) & (projection*sign<1.05) & (magnitude<1.1)
        if use.sum()<max(50,.14*train.sum()):
            return
        x,y = u[use], laser[use]
        weight = np.ones(len(y))
        for cutoff in (1.,.55,.3):
            centre = (x*weight).sum()/weight.sum()
            slope = ((x-centre)*y*weight).sum()/max(.01,((x-centre)**2*weight).sum())
            base = np.median(y-slope*x)
            weight = np.clip(1.-abs(y-slope*x-base)/cutoff,0,1)
            if weight.sum()<40:
                return
        if not .125<=slope*sign<=1.:
            return
        lines.append((slope,base))
    (m,b),(n,c) = lines
    crest = (b-c)/(n-m)
    fraction = round(255*crest/extent)
    if not 28<=fraction<=227:
        return
    peak = crest*m+b
    left = round((peak-c)*10)
    right = round((peak-m*extent-b)*10)
    if min(left,right)<5 or max(left,right)>min(90,(height-2.2)*10):
        return
    # Validate exactly the quantised form that will be reconstructed in JS.
    v = u[test]/extent
    predicted = peak-np.maximum(left*(1-255*v/fraction),right*(1-255*(1-v)/(255-fraction)))*.1
    residual = np.abs(predicted-laser[test])
    if np.median(residual)>.21 or np.mean(residual<.45)<.85:
        return
    return (normal-64)%256, fraction, left, right, round(float(np.median(residual)),3)
