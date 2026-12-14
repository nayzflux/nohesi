"""Recognise painted joinery and repeatable glazing divisions at 12 px/m.

The detector supplies a rough window rectangle. A line reading is based on
an interior, two-sided ridge rather than a single edge (shadows), then
combined over similar lights on the same elevation. One byte per opening
is sufficient. No photographic pixels are copied into game materials.
"""
from collections import Counter, defaultdict
import cv2
import numpy as np


def pigment(b,g,r,value):
    """Exposure-normalized colour families. See paintedWood in the shader."""
    spread=max(r,g,b)-min(r,g,b)
    if spread<max(7.,.1*max(r,g,b)):
        return 8 if value<.28 else 9 if value<.5 else 15 if value<.76 else 1
    if r>max(g,b):
        if b>=g-1:
            return 5
        if r-g < (g-b)*.68:
            return 2 if value>.62 else 7
        if r-g>2.3*(g-b) and r-b>21:
            return 5 if value<.45 else 6
        if value<.56:
            return 3
        return 4 if value<.78 else 7
    if g>=b or g-r>(b-g)*2.65:
        if b>r+5:
            return 14
        return 12 if value<.52 else 13
    return 11 if value<.64 else 10


def lacquer(v,q,year):
    # Reject the sky in the fanlight, the masonry of the jambs and bright
    # decals on the glass. Use the margins of the leaf to avoid reading the
    # street reflected in a shop window as the colour of the door frame.
    area=v.region(q.x,q.y+.12*q.h,q.w*.82,q.h*.49)
    crop=v.bgr[area]
    mask=v.mask[area]!=0
    if min(mask.shape)<5 or np.count_nonzero(mask)<mask.size*.74:
        return None
    local=v.region(q.x,q.y-.24,q.w+1.6,q.h+.56)
    light=v.bgr[local][v.mask[local]>0]
    if len(light)<28:
        return None
    white=np.percentile(light,85,axis=0)
    if min(white)<46:
        return None
    if q.kind==2 and mask.shape[1]>=13:
        # Credible painted frame pixels on either side of a shop, or dark
        # framing at its base. Keep colourful samples over neutral glass.
        width=max(2,mask.shape[1]//5)
        mask[:-2,width:-width]=False
    parts=crop[mask]
    mid=np.median(parts,axis=0)
    # Restrict white balancing so that a bright ochre wall cannot turn
    # neutral joinery blue. 2023 radiometry has a brighter black point.
    corrected=mid*(white.mean()/white).clip(.928,1.08)
    value=float(mid.mean()/white.mean())
    if year==23:
        value=max(0.,(value-.237)/.763)
    if corrected.max()<14 or value>1.15:
        return None
    return pigment(*corrected,value)


def reading(data):
    """Signed contrast of a narrow line with both neighbours in a profile."""
    n=len(data)
    delta=min(4,max(2,n//6))
    v=data[delta:-delta]
    a=v-data[:-2*delta]
    b=v-data[2*delta:]
    core=np.maximum(a*b,0.) / np.maximum(1.,np.maximum(abs(a),abs(b)))
    return np.pad(core,(delta,delta))


def bars(field,kind=0):
    # Raw contrast is deliberately conservative, especially at the
    # irregular scale of a view rectified from oblique 2018 imagery.
    h,w=field.shape
    if h<11 or w<8:
        return 0,0
    cols=field[max(1,h//8):-max(1,h//9),:].mean(axis=0,dtype=np.float32)
    rows=field[:,max(1,w//7):-max(1,w//7)].mean(axis=1,dtype=np.float32)
    vertical=reading(cols)
    horizontal=reading(rows)
    def at(u):
        a,b=round(w*(u-.092)),round(w*(u+.092))
        return float(vertical[a:max(a+1,b)].max())
    middle=at(.5)
    thirds=min(at(.333),at(.667)) if w>=16 else 0
    panes=0
    if thirds>max(11,middle*1.14):
        panes=3
    elif middle>11:
        panes=2
    elif w<13 and not kind and middle<5 and np.ptp(cols)>22:
        panes=1
    split=0
    if h>=14:
        # The transom is always above the mid-rail. Only report it if it
        # has measurable contrast on both sides, away from the head.
        a,b=max(3,round(h*.15)),round(h*.54)
        i=int(horizontal[a:b].argmax())+a
        if horizontal[i]>12:
            ratio=(i+.5)/h
            split=1 if ratio>.4 else 2 if ratio>.266 else 3
    return panes,split


def consensus(votes,count):
    if not votes:
        return 0
    code,n=votes.most_common(1)[0]
    return code if n>=2 and n>=.28*count and n>sum(votes.values())*.57 else 0


def motifs(views,year,bands):
    # Use the older unlit images for crisp narrow frames only where their
    # geometry is registered with the recent mesh. Keep independent dates
    # for the layout and the pigment (e.g. a parked bus occluding a shop).
    aligned=year==18 or getattr(views.get(18,(None,))[0],'registered',False)
    groups=defaultdict(list)
    for row in bands:
        for q in row:
            if q.code&128:
                continue
            order=(18,23) if aligned else (year,)
            colour=0
            panes=split=0
            for source in order:
                if source not in views:
                    continue
                v=views[source][0]
                roi=v.region(q.x,q.y,q.w,q.h)
                mask=v.mask[roi]
                if not mask.size or cv2.mean(mask)[0]<229:
                    continue
                if q.kind and not colour:
                    colour=lacquer(v,q,source) or 0
                if ((q.code>>2)&7)<4 and q.kind!=1:
                    a,b=bars(v.grey[roi],q.kind)
                    panes=panes or a
                    split=split or b
                if not q.kind or colour:
                    break
            q.motif=colour | (panes<<4) | (split<<6)
            if not q.kind:
                groups[round(q.w*1.55),round(q.h*.91)].append(q)
        # Repeated arcaded fronts typically share a shop surround, but a
        # neighbouring door or a different bright paint is not overwritten.
        arcade=[q for q in row if q.kind==2 and q.shape&15]
        tone=consensus(Counter(q.motif&15 for q in arcade if q.motif&15),len(arcade))
        if tone:
            for q in arcade:
                if (q.motif&15) in (0,8,9,15):
                    q.motif=(q.motif&240)|tone
    for lights in groups.values():
        for shift in (4,6):
            votes=Counter((q.motif>>shift)&3 for q in lights if (q.motif>>shift)&3)
            code=consensus(votes,len(lights))
            if code:
                for q in lights:
                    if not q.motif&(3<<shift):
                        q.motif|=code<<shift
