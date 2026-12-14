"""Measure multi-bay slabs from the rectified 2023 photomesh, in metres.

The depth raster is a z-buffer of *valid frontal returns*. A missing strip
is not evidence for a projecting floor. Neither a shadow nor a sill over a
single window should cause an entire storey to sprout a balcony.
"""
from statistics import median

from facade_images import SCALE
import cv2
import numpy as np


def crests(view):
    # A local symmetric baseline cancels offsets and first-order wall lean,
    # even with a setback that varies along the facade. Demand a return on
    # BOTH sides, so a change of facade plane isn't itself a projection.
    mask = np.isfinite(view.depth) & (view.mask != 0)
    if mask.mean() < .18:
        return
    blur = (7, 3)  # 58 x 25 cm at the 12 samples/m observation scale
    count = cv2.blur(mask.astype(np.float32), blur)
    z = cv2.blur(np.where(mask, view.depth, 0), blur) / np.maximum(.01, count)
    step = round(1.25*SCALE)
    high, mid, low = z[:-2*step], z[step:-step], z[2*step:]
    valid = (count[:-2*step]>.72) & (count[step:-step]>.73) & (count[2*step:]>.72)
    relief = mid - (low+high)*.5
    ok = valid & (mid > np.maximum(low, high)+.18) & (relief > .26)
    if not ok.any():
        return
    # Only bridge brief interruptions (a downpipe or an oblique fragment).
    # Fitting and length checks below always use the original evidence.
    ridge = cv2.morphologyEx(ok.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 7), np.uint8))
    ridge = cv2.erode(ridge, np.ones((1, 15), np.uint8))
    _, _, stats, _ = cv2.connectedComponentsWithStats(ridge)
    for left, top, w, h, area in stats[1:]:
        if w<2.1*SCALE or h>1.8*SCALE or area<2.6*SCALE:
            continue
        a, b = max(0, left-7), min(view.w, left+w+7)
        active = ok[top:top+h,a:b]
        # Recover a common floor height, not a tilted sequence of objects.
        delta = relief[top:top+h,a:b]
        prominence = np.where(active, delta, 0)
        strength = prominence.sum(axis=1)
        # A flat parapet can tie at several heights. Prefer its lower
        # edge, where the deck is, even in the presence of rounding noise.
        index = int(np.flatnonzero(strength >= .97*strength.max())[-1])
        nearby = prominence[max(0,index-2):index+3]
        peak = nearby.max(axis=0)
        if np.count_nonzero(peak)<.74*len(peak):
            continue
        measured = peak[peak>0]
        depth = float(np.median(measured))
        if not .34<depth<1.38 or np.median(np.abs(measured-depth))>.16:
            continue
        # The reconstructed mesh rounds a slab into a crest. Its lowest
        # front-facing return often sits a little below the true deck.
        x0 = (a/SCALE-view.delta)/view.along
        x1 = (b/SCALE-view.delta)/view.along
        y = view.altitude-(top+index+step+.5)/SCALE
        # A broad front half a metre *above* the crest can indicate
        # opaque balcony panels, if the same section recurs upstairs.
        j = top+index
        above = j+step-round(.52*SCALE)
        front = z[above,a:b]-.5*(high[j,a:b]+low[j,a:b])
        broad = np.mean((count[above,a:b]>.75) & (front>.65*depth) & valid[j,a:b])>.57
        yield x0, x1, y, depth, broad


def balconies(views, year, current, bands, style):
    recent = views.get(23)
    if not recent or (year!=23 and not getattr(views[year][0], 'registered', False)):
        return []
    view = recent[0]
    width = current['width']
    roof = current['top']-current['base']
    street = current['street']-current['base']
    if (view.depth is None or view.along<.995 or not 4.1<width<=138 or
            not 5.2<roof<=95 or view.h<4*SCALE or view.w<4*SCALE):
        return []
    rows = [[q for q in r if not q.code&128] for r in bands]
    rows = [r for r in rows if r]
    if not any(len(r)>=2 for r in rows):
        return []
    result, solid = [], []
    for left, right, y, depth, broad in crests(view):
        if y<street+2.35 or y>roof-1.6:
            continue
        # Avoid wrapping a corner or bridging an entire party wall.
        inset = .18+.27*depth
        a, b = max(inset,left), min(width-inset,right)
        if not 3.35<b-a<42:
            continue
        # The vision system sees the window ABOVE an opaque balustrade.
        # Allow a missing metre below the observed sill, never a slab that
        # intersects the floor's windows or the lintel of the floor below.
        covered = [q for row in rows for q in row if a<q.x<b]
        candidates = []
        for row in rows:
            windows = [q for q in row if not q.kind and q.h>=1.28 and
                       a<q.x<b and -.16<q.y-y<1.24]
            if len(windows)>=2 and windows[-1].x-windows[0].x>=1.5:
                candidates.append(windows)
        if candidates:
            group = max(candidates, key=len)
            # Shallow cornices are frequent below Lyon's mansard roofs.
            if depth<(.47 if style<=1 else .36) or y>roof-2.95:
                continue
            if style<=1 and (median(q.h for q in group)<1.72 or y>roof-3.85):
                continue
            y = min(y+.13, min(q.y for q in group)-.055)
            kind = 0
        else:
            group = [q for q in covered if q.kind and -.32<y-q.head<.58]
            if len(group)<2 or depth<.47 or y>street+5.1:
                continue
            y = max(y, max(q.head for q in group)+.25)
            kind = 1
        if (y<street+2.75 or y>roof-1.25 or
                any(q.y+.04<y and q.head>y-.21 for q in covered)):
            continue
        if any(abs(h-y)<1.32 and x+w*.5>a and x-w*.5<b for x,h,w,_,_ in result):
            continue
        if broad and not kind:
            solid.append(len(result))
        result.append((float((a+b)*.5),float(y),float(b-a),depth,kind))
    for i in solid:
        x,y,w,d,_ = result[i]
        # Approximate recurring deep loggias with a low parapet and
        # shallow returns. The data cannot justify cutting into the wall.
        if any(2.4<abs(y-result[j][1])<4.7 and
               abs(x-result[j][0])<.24*min(w,result[j][2]) and
               abs(d-result[j][3])<.22 for j in solid):
            result[i] = x,y,w,d,2
    return sorted(result, key=lambda p:(p[1],p[0]))[:16]
