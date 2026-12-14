"""Small architectural members derived from measured elevations.

Return only metric pilasters and continuous ledges. Furniture, trees and
blind gaps are not extrapolated. Photographic contrast is used as evidence
of section changes, never encoded as an actual texture.
"""
from statistics import median
import cv2
import numpy as np
from facade_images import SCALE


def projections(view):
    # Project onto both axes with area weights. Trimming a local neighbourhood
    # rather than normalizing the whole wall keeps a sun/shade break from
    # becoming a shelf.
    if view.depth is None:
        return None
    depth=view.depth
    mask=np.isfinite(depth)
    anchor=cv2.mean(depth,mask=mask.astype(np.uint8))[0]
    if not np.isfinite(anchor):
        return None
    clean=np.where(mask & (np.abs(depth-anchor)<1.9),depth,np.nan)
    return clean


def strips(views,year,wall,bands,style):
    if (len(bands)<2 or wall['width']<4 or wall['width']>175
            or wall['top']-wall['base']<6.2):
        return []
    rec=views.get(23)
    photo=views[year][0]
    view=rec[0] if rec and (year==23 or getattr(views.get(18,(None,))[0],'registered',False)) else photo
    depth=projections(view)
    street=wall['street']-wall['base']
    roof=wall['top']-wall['base']
    length=wall['width']
    upper=[row for row in bands if median(q.mid for q in row)>street+5.73
           and sum(not q.kind for q in row)>=2]
    result=[]
    # Inter-storey ledges are fitted in the clear band between heads
    # and sills. Long horizontal discontinuities distinguish them from
    # tiny, individual shade lines on window surrounds.
    for low,high in zip(bands,bands[1:]):
        y=min(q.y for q in high)
        a=max(q.head for q in low)+.16
        b=y-.19
        if b-a<.40 or b-a>4.45 or b<street+2.3:
            continue
        cut=view.region(length*.5,a,length*.92,b-a)
        area=view.grey[cut]
        mask=view.mask[cut]!=0
        if area.shape[0]<5 or area.shape[1]<20 or mask.mean()<.69:
            continue
        z=depth[cut] if depth is not None else None
        found=False
        if z is not None and np.isfinite(z).mean()>.65:
            # Remove large occluders and average only near the wall plane.
            center=np.nanmedian(z)
            keep=np.abs(z-center)<.86
            sm=np.sum(np.where(keep,z-center,0),axis=1)/np.maximum(keep.sum(axis=1),1)
            k=int(sm.argmax())
            d=sm[k]-np.percentile(sm,20)
            support=np.sum(z[max(0,k-1):k+2,:]>center+.04,axis=1).max()/area.shape[1]
            if .073<d<.64 and support>.42:
                h=view.altitude-(cut[0].start+k+.5)/SCALE
                result.append((1,h,.14,min(.49,float(d)+.046)))
                found=True
        if not found and style<=2:
            grad=np.diff(area,axis=0).astype(np.int8)
            valid=mask[1:]&mask[:-1]
            strength=np.mean((np.abs(grad)>16)&valid,axis=1)
            k=int(strength.argmax())
            if strength[k]>.46 and abs(grad[k].mean())>15:
                h=view.altitude-(cut[0].start+k+1)/SCALE
                result.append((1,h,.11,.115))

    if len(upper)<2 or style>=3 or length<6 or roof>48:
        return result
    y=max(street+3.0,min(median(q.y for q in row) for row in upper)-.26)
    top=min(roof-.24,max(q.head for r in upper for q in r)+.21)
    if top-y<4.2:
        return result
    # Find masonry uninterrupted through several independently measured
    # floors, then require a persistent bright return or a depth ridge.
    gaps=[]
    for row in upper:
        for i,j in zip(row,row[1:]):
            a=i.x+i.w/2
            b=j.x-j.w/2
            if (not .98<b-a<5.4 or i.kind or j.kind):
                continue
            u=(a+b)/2
            if any(abs(u-x)<.49 for x in gaps):
                continue
            if any(q.x-q.w/2-.23<u<q.x+q.w/2+.23 for band in upper for q in band):
                continue
            gaps.append(u)
    pillars=[]
    for x in gaps:
        gap=2*min(abs(q.x-x)-q.w/2 for row in upper for q in row)
        if gap<.84:
            continue
        w=min(2.48,gap+.08)
        roi=view.region(x,y,w,top-y)
        z=depth[roi] if depth is not None else None
        grey=view.grey[roi]
        if grey.shape[1]<10 or grey.shape[0]<42 or cv2.mean(view.mask[roi])[0]<192:
            continue
        k=max(2,grey.shape[1]//5)
        # The central section must stand proud of *both* neighbouring
        # strips. Sloping ground, a cast shadow or a wall leaning by
        # 1-2 degrees cannot by itself meet both constraints.
        pixels=grey.astype(np.float32)
        white=pixels[:,k:-k].mean(axis=1)
        edge=np.maximum(pixels[:,:k].mean(axis=1),pixels[:,-k:].mean(axis=1))
        contrast=float(np.median(white-edge))
        d=.0
        if z is not None:
            v=np.isfinite(z)
            ok=lambda m:float(np.nanmedian(m)) if np.isfinite(m).any() else 0
            if v[:,:k].mean()>.64 and v[:,-k:].mean()>.64 and v[:,k:-k].mean()>.64:
                left,right=ok(z[:,:k]),ok(z[:,-k:])
                mid=ok(z[:,k:-k])
                if mid>max(left,right)-.008:
                    # Remove small wall lean before measuring the peak.
                    n=z.shape[1]
                    a=np.linspace(-k*.5,n-k*.5-1,n)/(n-k)
                    profile=np.nanmedian(np.where(v,z,mid),axis=0)-(left+(right-left)*a)
                    column=int(np.argmax(profile[k:-k]))+k
                    peak=profile[column]
                    if peak<.5:
                        d=.55*(mid-.5*(left+right))+.45*peak
                        x+=.68*((column+.5)-n*.5)/(SCALE*view.along)
        if .041<d<.39 or (contrast>10 and np.mean(white>edge+8)>.6):
            pillars.append((0,x,min(1.06,w*.49),max(.085,d+.045)))
    if len(pillars)>=2:
        result.extend(pillars)
    return result[:64]
