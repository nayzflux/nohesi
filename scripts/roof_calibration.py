"""Fit just the vertical translation of a rendered OSM roof to NGF returns.

The existing roof profile stays fixed. All estimates use three fifths of
the LiDAR, another fifth decides acceptance, and the final fifth contributes
only to the audit. Split by one metre squares, not adjacent 25 cm samples.
The reserve tests vertical alignment conditional on the existing shape.
"""
from roof_geometry import basis, fitted_height, orientation
from roof_source import Patch, cv, np
from roof_wings import split


def shape(rings, pitched, record, wings, offset):
    """Relative height profiles matching roof-shapes.js, including the
    unknown shape fallback and the low-building clamp on eave height."""
    angle,form = (record[1],record[2]) if record else (orientation(rings[0]),None)
    if wings:
        normal,distance,parts,_ = wings
        axis = basis(normal)[0]
        pivot = rings[0][0] @ axis + distance*.1
        outlines = split(rings[0], axis, pivot)
        depth = max(p[4]+p[5] for p in parts)*.1
        def relative(xz):
            distance = xz @ axis - pivot
            out = np.full(len(xz),-np.inf)
            for idx,(_,_,turn,kind,rise,base) in enumerate(parts):
                # The scanner sees the higher of the two faces exactly
                # on the vertical step, just like building-section.mjs.
                here = distance>=-1.e-7 if idx else distance<=1.e-7
                side = fitted_height(xz[here],[outlines[idx]],turn,(kind,rise*.1,base*.1-depth,0))
                out[here] = np.maximum(out[here],side)
            return out
        return 'wings',depth,relative
    if offset:
        angle,spot,left,right,_ = offset
        normal = basis(angle)[1]
        u = rings[0] @ normal
        def relative(xz):
            v = (xz @ normal-u.min())/np.ptp(u)
            return -.1*np.maximum(left*(1-255*v/spot),right*(1-255*(1-v)/(255-spot)))
        return 'offset',max(left,right)*.1,relative
    if form and form[0]:
        kind,rise = form[:2]
        return 'slope',rise,lambda xz:fitted_height(xz,rings,angle,(kind,rise,-rise,0))
    if not form and pitched and len(rings)==1 and len(rings[0])==4:
        if not record:
            # architecture.js emits four triangles to the midpoint of the
            # first diagonal when this footprint has no tone survey at all.
            a = rings[0]
            vec = np.roll(a,-1,axis=0)-a
            normal = vec[:,::-1]*[1,-1]
            centre = (a[0]+a[2])*.5
            limit = np.sum((centre-a)*normal,axis=1)
            if min(abs(limit))>1.e-6:
                def pyramid(xz):
                    u = np.sum((xz[:,None,:]-a)*normal,axis=2)/limit
                    return 2*(np.clip(u.min(1),0,1)-1.)
                return 'cap',2.,pyramid
        return 'cap',2.,lambda xz:fitted_height(xz,rings,angle,(4,2.,-2.,0))
    return 'flat' if form else 'unknown',0.,lambda xz:np.zeros(len(xz))


def sample(rings):
    patch = Patch(rings[0],.25)
    if patch.w*patch.h>2_500_000:
        return
    mask = patch.region(rings)
    # Exclude returns on walls or immediately outside the parapet. Narrow
    # annexes get the smaller erosion only when the normal mask is tiny.
    inner = cv.erode(mask,np.ones((5,5),'B'))>0
    if inner.sum()<155:
        inner = cv.erode(mask,np.ones((3,3),'B'))>0
    if inner.sum()<78:
        return
    laser = patch.get(True)
    row,col = np.nonzero(inner & (laser>0))
    if len(row)<max(78,inner.sum()*.68):
        return
    xz = patch.start + np.column_stack([col,row])*.25
    # Stable absolute folds even for adjacent or overlapping outlines.
    cells = np.floor(xz).astype('i')
    fold = (cells[:,0]+2*cells[:,1])%5
    if min(np.bincount(fold,minlength=5))<8:
        return
    # Rough foliage and walls can be several metres above the real roof.
    # Compare second differences along both raster axes. A pitched plane
    # is locally smooth too, even with a large total change in elevation.
    available = np.zeros(patch.shape,'B')
    available[row[fold!=0],col[fold!=0]] = 1
    smooth = seen = 0
    for axis in (0,1):
        minus = np.roll(available,1,axis)
        plus = np.roll(available,-1,axis)
        j,i = np.nonzero(minus & plus & available)
        if len(i):
            step = 1-axis
            laplace = (laser[j+step,i+axis].astype('i')+laser[j-step,i-axis]-
                       laser[j,i].astype('i')*2)
            smooth += int((abs(laplace)<24).sum())
            seen += len(i)
    if len(row)>32000:
        take = np.random.default_rng(2023).choice(len(row),32000,replace=False)
        row,col,xz,fold = row[take],col[take],xz[take],fold[take]
    return xz,laser[row,col]*.01,fold,smooth/max(1,seen)


def steps(heights):
    """Find concentrated, distinct levels for a separate stepped-volume fit.
    Input excludes test heights. These modes never alter a roof peak here."""
    if len(heights)<300 or np.ptp(heights)<2.3:
        return {}
    dm = np.rint(heights*10).astype('i')
    smooth = np.convolve(np.bincount(dm),np.ones(11),'same')
    low = np.argmax(smooth)
    nearby = np.abs(np.arange(len(smooth))-low)<23
    high = np.argmax(np.where(nearby,0,smooth))
    low,high = sorted((low,high))
    if min(smooth[low],smooth[high])<max(65,len(dm)*.083):
        return {}
    if smooth[low:high].min()>.72*min(smooth[low],smooth[high]):
        return {}
    out = {}
    for name,value in [('lower',low),('upper',high)]:
        take = abs(dm-value)<=5
        out[name] = round(float(np.median(heights[take])),2)
        out[name+'_share'] = round(float(take.mean()),3)
    return out


def profile(kind,depth,height):
    if kind=='cap':
        return min(1.,height*.1)
    if kind in ('slope','offset'):
        rise = min(depth,max(0.,height-2.))
        return rise/depth if rise>=.1 else 0.
    return 1.


def assess(base,height,kind,depth,relative,laser,fold,smooth):
    old = base+height
    train, check, test = fold>1, fold==1, fold==0
    # Mirror the subtraction in JS. On a 2.10 m shed it can leave a rise
    # just below 10 cm, which the renderer treats as a flat cap.
    before = old+relative*profile(kind,depth,old-base)
    # Some very short blocks have a height-dependent pitch. Solve for
    # their new clamped slope instead of simply offsetting the first fit.
    target = old
    for _ in range(5):
        scale = profile(kind,depth,target-base)
        peak = np.median(laser[train]-relative[train]*scale)
        candidate = float(round(float(peak),1))
        if target==candidate or scale==profile(kind,depth,candidate-base):
            target = candidate
            break
        target = candidate
    scale = profile(kind,depth,target-base)
    after = target+relative*scale
    delta = target-old
    amplitude = abs(delta)
    a,b = np.abs(before[check]-laser[check]),np.abs(after[check]-laser[check])
    gain = (a-b).mean()
    win = np.mean(a>b+.03)
    med = np.median(b)
    support = np.mean(b<.60)
    spread = np.mean(b<1.6)
    coverage = np.mean(a>2.5)-np.mean(b>2.5)
    # Estimate uncertainty conservatively with one vote per square metre.
    # For mixed blocks also require an improvement on the training fold,
    # agreement on the main level, and improvement of the large errors.
    error_bar = np.std(a-b)/max(1.,np.sqrt(len(laser)/16))
    own = np.abs(before[train]-laser[train])-np.abs(after[train]-laser[train])
    # Require the training and selection folds to agree on the peak.
    shift = abs(np.median(after[check]-laser[check]))
    height2 = target-base
    stable = med<=.32 and support>=.69 and shift<.23
    # A large flat building may also have setbacks. Permit a correction
    # of its main terrace only with a real, well-populated level and an
    # improvement in both absolute error and the large-error tail.
    terrace = (len(laser)>=1800 and support>=.27 and med<1.8 and shift<.62 and
               win>.54 and (gain>.14 and coverage>.12 or gain>.32 and coverage>=-.02))
    levels = steps(laser[~test])
    broad = (med<1.25 and spread>.70 and shift<.48 and gain>.17 and
             (coverage>=-.015 or np.mean(b>2.5)<.065))
    if amplitude<.12:
        status = 'aligned'
    elif height2-depth*scale<2.-1e-6 or height2<2.25:
        status = 'low'
    elif (amplitude>30 or height2>max(16,height*4.25) or
          delta< -5 and height2<height*.51):
        status = 'conflict'
    elif gain<max(.055,1.35*error_bar) or own.mean()<.035 or win<.535 or np.median(a)-med<.065:
        status = 'gain'
    elif levels and amplitude>2 and win<.59:
        status = 'mixed'
    elif not (stable or broad or terrace):
        status = 'spread'
    elif smooth<.42 or smooth<.68 and (amplitude>2 or not stable):
        status = 'rough'
    elif amplitude>5 and not (stable and len(laser)>360 or
            len(laser)>1800 and (terrace or broad) and (support>.30 or spread>.89)):
        status = 'conflict'
    elif amplitude>12 and (len(laser)<1250 or support<.72 or shift>.22):
        status = 'conflict'
    elif amplitude>2 and (len(laser)<185 or (not stable and len(laser)<420)):
        status = 'support'
    else:
        status = 'level'

    # Report the *actual* selected peak at all test locations. Diagnostics
    # about unresolved steps are never read by the decision above.
    diff = np.abs(before[test]-laser[test])
    final = np.abs(after[test]-laser[test]) if status=='level' else diff
    q10,q50,q90 = np.percentile(laser[train],[10,50,90])
    residual = ((b if status=='level' else a)>2.5).mean()
    return dict(status=status,level=target if status=='level' else round(old,3),
                proposed=target,check_support=round(float(support),3),smooth=round(smooth,3),
                check_bad=round(float(residual),4),**levels,
                check_gain=round(float(gain),3),observations=len(laser),held=len(final),
                p10=round(float(q10),2),median=round(float(q50),2),p90=round(float(q90),2),
                old_mae=round(float(diff.mean()),5),mae=round(float(final.mean()),5),
                old_p50=round(float(np.median(diff)),3),p50=round(float(np.median(final)),3),
                old_bad=int((diff>2.5).sum()),bad=int((final>2.5).sum()))
