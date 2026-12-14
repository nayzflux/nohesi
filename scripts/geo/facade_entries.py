"""A metric test for an arched porte cochère below a residential elevation.

A traditional tall carriage door can span the whole mezzanine. A detector
trained on the much more common narrow windows can split its fanlight
from the panels, or miss it altogether. Here the two full-height jambs,
curved crown and a clear threshold are all required in a rectified image.
No spatial priors. All dimensions below are translated from metres.
"""
import cv2
import numpy as np
from facade_images import SCALE


def find_gates(view, current, cells):
    floor=max(0.,current['street']-current['base'])
    if (current['width']<3.8 or current['top']-current['street']<8.3 or
            not any(q.y>=floor+4.4 for q in cells) or
            sum(q.kind and q.h>4.1 and q.shape&15 for q in cells)>=3):
        return []
    # Height in local pixels from the foot, increasing upwards.
    stop=min(view.h,round((view.altitude-floor)*SCALE))
    start=max(0,stop-round(8.15*SCALE))
    if stop-start<53 or view.w<34:
        return []
    grey=view.grey[start:stop][::-1]
    mask=view.mask[start:stop][::-1]!=0
    if mask[6:45].mean()<.22:
        return []
    # Opposite vertical steps bounding the *same* dark band. The support
    # requirement is evaluated on individual scanlines, not an XY blur.
    flat=cv2.blur(grey,(3,3)).astype(np.float32)
    y=slice(8,44)
    contrast=(flat[y,:-4]-flat[y,4:])*(mask[y,:-4]&mask[y,4:])
    foot=contrast.mean(axis=0)
    def jambs(side):
        data=foot*side
        peaks=(data>10)&(data>=cv2.dilate(data[None,:],np.ones((1,7),np.uint8))[0])
        return np.flatnonzero(peaks & ((contrast*side>9).mean(0)>.55))+2
    lefts,rights=jambs(1),jambs(-1)
    if not len(lefts) or not len(rights):
        return []
    candidates=[]
    for a in lefts:
        for b in rights[(rights-a>=20)&(rights-a<=49)]:
            if a<5 or b>view.w-5:
                continue
            n=b-a
            # At the two edges follow the lightness of the masonry as a
            # function of height. A broad horizontal shadow must cancel.
            l=flat[:,a-5:a-2].mean(1)
            r=flat[:,b+2:b+5].mean(1)
            wall=(l+r)*.5
            patch=flat[:,a:b]
            ok=mask[:,a:b]
            threshold=np.maximum(15,wall*.175)
            dark=(wall[:,None]-patch>threshold[:,None])&ok
            inside=dark[:,2:-2].mean(1)
            if np.mean(inside[7:42]>.56)<.73 or ok[6:47].mean()<.8:
                continue
            # Keep the glazed transom of a double-leaf door when the
            # meeting rail is bright. Test the actual crown separately.
            filled=cv2.morphologyEx(dark.astype(np.uint8),cv2.MORPH_CLOSE,
                                    np.ones((6,3),np.uint8))
            last=np.argmax(filled[14:]==0,axis=0)+14
            last[~(filled[14:]==0).any(0)]=len(filled)
            # Stop at the first clear interval above the transom. A
            # second-floor window on axis can otherwise extend the door.
            cap=np.flatnonzero((inside[:-1]<.16)&(inside[1:]<.21))
            cap=cap[cap>=45]
            if len(cap):
                last=np.minimum(last,cap[0]+3)
            crown=int(np.percentile(last[n//4:-n//4],85))
            if not 47<=crown<=90 or crown<n*1.52:
                continue
            if (np.mean(inside[43:int(crown)-2])<.45 or
                    ok[30:int(crown)].mean()<.78):
                continue
            edge=max(2,n//6)
            l=crown-np.median(last[:edge])
            r=crown-np.median(last[-edge:])
            if min(l,r)<max(1.5,n*.046) or max(l,r)>n*.62 or abs(l-r)>n*.24:
                continue
            arc=1-np.sqrt(1-np.linspace(-1,1,n)**2)
            profile=np.clip(crown-last,-n*.3,n*.65)
            rise=float(np.dot(profile,arc)/np.dot(arc,arc))
            if not .17*n<=rise<=.76*n or np.median(abs(profile-rise*arc))>.107*n:
                continue
            if crown+6<len(flat) and inside[int(crown)+2:int(crown)+7].mean()>.40:
                continue
            w=n/(SCALE*view.along)
            x=((a+b)*.5/SCALE-view.delta)/view.along
            sill=max(.035,view.altitude-stop/SCALE)
            top=sill+crown/SCALE
            if x-w*.5<.06 or x+w*.5>current['width']-.06:
                continue
            # Tall windows stop well above the pavement. An entrance also
            # needs supporting structure in at least one of the upper floors.
            if inside[2:10].mean()<.38 or not any(abs(q.x-x)<w*.52 and
                    q.y>top-.09 and q.y<top+6.6 for q in cells):
                continue
            score=float(inside[7:int(crown)-4].mean())
            candidates.append((score,x,sill,w,top-sill,min(w*.48,1.22*rise/SCALE)))
    keep=[]
    for item in sorted(candidates,reverse=True):
        if all(abs(old[1]-item[1])>(old[3]+item[3])*.5+.15 for old in keep):
            keep.append(item)
    return keep


def gates(views, selected, current, cells, Bay):
    # The historical sheets retain fine stone edges which a photomesh may
    # have softened. Use them only when we can register the two planes.
    order=[selected]
    if 18 in views and 23 in views and getattr(views[18][0],'registered',False):
        order=[18,23]
    result=list(cells)
    used=[]
    for year in order:
        view=views[year][0]
        for score,x,y,w,h,rise in find_gates(view,current,cells):
            if any(abs(x-q.x)<(q.w+w)*.5 for q in used):
                continue
            # Keep rows of identical arcades classified as shop bays.
            if any((q.shape&15) and q.kind==2 and q.h>=3.9 and abs(q.x-x)<w*.5 for q in cells):
                continue
            bay=Bay(x,y,w,h,min(.99,.74+.24*score),1,year,shape=max(2,min(15,round(rise*10))))
            result=[q for q in result if abs(q.x-x)>w*.49+q.w*.16 or q.y>bay.head-.15]
            used.append(bay)
    return result+used
