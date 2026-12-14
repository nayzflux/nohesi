"""Fit visible openings and surface finish to one real, planar wall.

The detector locates irregular openings in image space. Everything after
that operates in metres. Rows serve as an acceleration structure, never
as a requirement for equal spacing or a fixed count of windows per floor.
"""
from dataclasses import dataclass, replace
from statistics import median
import math

from facade_images import read_png, SCALE
from facade_frames import transform
from facade_members import strips
from facade_entries import gates
from facade_joinery import motifs
from facade_balconies import balconies
import cv2
import numpy as np


@dataclass(slots=True)
class Bay:
    x: float                 # centre, from left in game wall coordinates
    y: float                 # sill, above the building datum
    w: float
    h: float
    score: float
    kind: int = 0            # window, door, shop
    source: int = 18
    code: int = 0
    relief: int = 0
    shape: int = 0
    motif: int = 0

    @property
    def head(self):
        return self.y+self.h

    @property
    def mid(self):
        return self.y+self.h*.5


def clamp(x,a,b):
    return min(b,max(a,x))


def rgb565(b,g,r):
    return (round(clamp(r,0,255))>>3)<<11 | (round(clamp(g,0,255))>>2)<<5 | round(clamp(b,0,255))>>3


def cluster(items):
    bands=[]
    for box in sorted(items,key=lambda q:q.mid):
        if bands:
            prev=bands[-1][0]
            if ((box.mid-prev.mid < .91 and box.y<prev.head-.14)
                    or abs(box.head-prev.head)<.45 or abs(box.y-prev.y)<.38):
                bands[-1].append(box)
                continue
        bands.append([box])
    return [sorted(row,key=lambda q:q.x) for row in bands]


def duplicate(a,b):
    w=min(a.x+a.w*.5,b.x+b.w*.5)-max(a.x-a.w*.5,b.x-b.w*.5)
    if w<.04:
        return False
    h=min(a.head,b.head)-max(a.y,b.y)
    return h>0 and w*h > .28*min(a.w*a.h,b.w*b.h)


def screen(candidates):
    # A confident single opening should not turn into a repeating grid.
    # Weaker hits need independent horizontal or vertical support.
    groups=cluster(candidates)
    out=[]
    for j,row in enumerate(groups):
        other=groups[max(j-2,0):j]+groups[j+1:j+3]
        for b in row:
            horizontal=any(abs(q.x-b.x)>.7 and abs(q.x-b.x)<6.4 and
                           (abs(q.head-b.head)<.38 or abs(q.y-b.y)<.34)
                           and q.score>.38 for q in row)
            vertical=any(abs(q.x-b.x)<.38 and q.score>.36 and 1.65<abs(q.mid-b.mid)<5.4
                         for band in other for q in band)
            needed=.5-.11*horizontal-.105*vertical-.045*bool(b.kind)
            if b.score>=needed:
                out.append(b)
    return out


class View:
    def __init__(self,frame,current,png,depth=None):
        self.bgr,self.mask=read_png(png)
        self.h,self.w=self.mask.shape
        self.delta,self.along,_=transform(frame,current)
        self.altitude=frame['top']-current['base']
        self.grey=cv2.cvtColor(self.bgr,cv2.COLOR_BGR2GRAY)
        b,g,r=cv2.split(self.bgr)
        leaves=(g.astype(np.int16)*2>r.astype(np.int16)+b+12)&(g>r)&(g>b)
        self.mask[leaves]=0
        self.depth=None
        if depth:
            raw=cv2.imdecode(np.frombuffer(depth,np.uint8),cv2.IMREAD_UNCHANGED)
            if raw.shape==self.mask.shape:
                metres=(raw.astype(np.float32)-32768)/1000
                metres[(raw==0)|(self.mask==0)]=np.nan
                self.depth=metres

    def region(self,x,y,w,h):
        # Left and right in metres, raster Y increases from the eaves down.
        a=clamp(round((self.delta+(x-w*.5)*self.along)*SCALE),0,self.w)
        b=clamp(round((self.delta+(x+w*.5)*self.along)*SCALE),0,self.w)
        c=clamp(round((self.altitude-y-h)*SCALE),0,self.h)
        d=clamp(round((self.altitude-y)*SCALE),0,self.h)
        return np.s_[c:d,a:b]

    def candidates(self,hits,wall,source):
        height=wall['top']-wall['base']
        width=wall['width']
        street=wall['street']-wall['base']
        out=[]
        for vx,vy,vw,vh,p,win,door,shop in hits.astype(float):
            if p<.21:
                continue
            x=(vx/SCALE-self.delta)/self.along
            y=self.altitude-(vy+vh*.5)/SCALE
            w,h=vw/(SCALE*self.along),vh/SCALE
            kind=0
            if max(door,shop)>win and y<street+1.12 and h>1.55:
                kind=1 if door>=shop else 2
            if not (.45<w<(9 if kind else 4.9) and .55<h<(6.8 if kind else 4.8)):
                continue
            if y+h<street+.6 or x<.3 or x>width-.3 or y<-.48:
                continue
            # A clipped photograph at a party wall often ends half-way
            # through the window of the next house. Do not copy it across.
            if x-w*.5<-.16 or x+w*.5>width+.16 or y+h>height+.27:
                continue
            w=min(w,2*min(x-.065,width-x-.065))
            y=max(y,.025)
            h=min(h,height-y-.06)
            if w<.44 or h<.55:
                continue
            region=self.region(x,y,w,h)
            if cv2.mean(self.mask[region])[0]<159:
                continue
            out.append(Bay(x,y,w,h,p,kind,source))
        return out

    def finish(self,items):
        # Do not bake another rendering of the photographic shadows. Sample
        # only masonry a short distance outside detected bays, in CIELAB.
        sample=np.zeros_like(self.mask)
        for q in items:
            sample[self.region(q.x,q.y-.48,q.w+1.35,q.h+1.04)]=255
        trim=np.zeros_like(self.mask)
        for q in items:
            trim[self.region(q.x,q.y-.18,q.w+.39,q.h+.39)]=255
        sample[trim>0]=0
        for q in items:
            trim[self.region(q.x,q.y,q.w,q.h)]=0
        body=(sample>0)&(self.mask!=0)
        if body.sum()<20:
            body=self.mask!=0
        lab=cv2.cvtColor(self.bgr,cv2.COLOR_BGR2Lab)
        colours=lab[body]
        if len(colours)<5:
            return 0xe6b8,0xe6b8,0x6b8e,150
        def tone(values):
            L=values[:,0]
            # Limit the contribution of shadows and saturated roof occlusions.
            lower,upper=np.percentile(L,[42,93])
            use=values[(L>=lower)&(L<=upper)]
            if not len(use):
                use=values
            return np.median(use,axis=0)
        l,a,b=tone(colours)
        # Relight to the game's diffuse palette, preserving hue on the
        # distribution of Lyon ochres, lime render, granite and tinted zinc.
        lift=clamp((178-l)/95,0,1)
        finish=(clamp(182+(l-140)*.54,126,235),
                129+clamp(1.33*(a-128),-16,26),
                131+clamp(1.45*(b-128)+lift*7,-17,35))
        edges=lab[(trim!=0)&(self.mask!=0)]
        frame=tone(edges) if len(edges)>20 else (l,a,b)
        gain=clamp((frame[0]-l)*1.24,-35,31)
        surround=(clamp(finish[0]+gain+9,110,246),
                  129+.47*(finish[1]-129)+.4*(frame[1]-128),
                  131+.48*(finish[2]-131)+.43*(frame[2]-128))
        # The lower level is often in shadow. Correct its chroma separately
        # instead of using a uniformly black or randomly painted plinth.
        lowest=self.region((self.w/SCALE*.5-self.delta)/self.along,.3,self.w/SCALE,2.4)
        lower=lab[lowest][(self.mask[lowest]!=0)&(trim[lowest]==0)]
        if len(lower)>80:
            foot=tone(lower)
            plinth=(clamp(finish[0]-14+.35*(foot[0]-l),104,220),
                    clamp(129+.9*(foot[1]-128),115,150),clamp(131+.85*(foot[2]-128),114,153))
        else:
            plinth=(finish[0]-22,*finish[1:])
        pixels=np.rint([[finish,surround,plinth]]).clip(0,255).astype(np.uint8)
        return (*[rgb565(*v) for v in cv2.cvtColor(pixels,cv2.COLOR_Lab2BGR)[0]],
                max(40,float(l)))

    def detail(self,box,light):
        # Retain visually important differences *within* a floor: amount of
        # visible shutter, glazing value, and wide vs divided lights.
        x,y,w,h=box.x,box.y,box.w,box.h
        roi=self.region(x,y+.06*h,w*.8,.87*h)
        z=self.grey[roi]
        if not z.size:
            return
        sides=self.region(x,y,w+1,h)
        local=cv2.mean(self.grey[sides],self.mask[sides])[0]
        ref=max(light*.55,local*1.25,44)
        row=z.mean(axis=1)
        raw=float(row.mean())/ref
        glass=clamp(int(4.5*raw-1.42),0,3)
        closed=0
        if box.kind==0:
            flat=z.std(axis=1)<max(12,ref*.105)
            curtain=(row>ref*.75)&flat
            # A continuous opaque upper band, not a few white mullions.
            span=int(np.cumprod(curtain.astype(np.int8)).sum())
            if span>=max(2,len(row)*.19):
                closed=clamp(round(span/len(row)*6),1,6)
            if raw>.79 and float(flat.mean())>.8 and z.std()<17:
                closed=6
        box.code=box.kind|(closed<<2)|(glass<<5)

    def geometry(self,q):
        # Median relief relative to the local returns around each opening;
        # values are in metres, positive towards the street.
        if self.depth is None:
            return
        x,y,w,h=q.x,q.y,q.w,q.h
        def sample(a,b,c,d):
            data=self.depth[self.region(a,b,c,d)]
            ok=data[np.isfinite(data)]
            return float(np.median(ok)) if ok.size>=max(6,data.size*.37) else None
        left=sample(x-w*.5-.24,y,.36,h)
        right=sample(x+w*.5+.24,y,.36,h)
        above=sample(x,y+h+.07,w,.36)
        support=[a for a in (left,right,above) if a is not None]
        if len(support)<2 or max(support)-min(support)>.38:
            return
        zero=median(support)
        pane=sample(x,y+.26*h,.66*w,.58*h)
        foot=sample(x,y-.18,w+.32,.37)
        if pane is not None:
            q.relief=clamp(round((zero-pane)*20),0,10)
        if foot is not None and .105<foot-zero<.78:
            q.relief|=clamp(round((foot-zero)*10),1,7)<<4


def register(views, current):
    """Align the older projection to the measured street-facing surface.

    A roof overhang in the 2018 model produces strong parallax in oblique
    images. The 2023 depth field comes from the actual wall. Estimate one
    rigid image offset from agreeing centres; unlike a fixed map shift
    this changes with the overhang and angle of each individual building.
    Never fit alternating bays of a repetitive facade to their neighbours.
    """
    if 18 not in views or 23 not in views:
        return False
    old,items=views[18]
    _,texture=views[23]
    if min(len(items),len(texture))<2:
        return False
    bins={}
    for i,a in enumerate(items):
        if a.score<.36 or a.kind:
            continue
        for j,b in enumerate(texture):
            dx=b.x-a.x
            dy=b.mid-a.mid
            if (abs(dx)>1.38 or abs(dy)>1.9 or b.kind or b.score<.36
                    or abs(a.h-b.h)>.65 or abs(a.w-b.w)>.54):
                continue
            vote=(i,j,dx,dy,min(a.score,b.score))
            ix,iy=round(dx/.28),round(dy/.34)
            for x in (ix,ix+1):
                for y in (iy,iy+1):
                    bins.setdefault((x,y),[]).append(vote)
    if not bins:
        return False
    # Prefer the nearest of two similar consensuses on repetitive grids.
    def score(key):
        x,y=key
        return sum(v[4] for v in bins[key])/(1+.012*(x-.5)**2+.006*(y-.5)**2)
    votes=bins[max(bins,key=score)]
    count=min(len(set(v[0] for v in votes)),len(set(v[1] for v in votes)))
    if count<2 or count==2 and len(items)+len(texture)>16:
        return False
    tx,ty=[float(median(v[k] for v in votes)) for k in (2,3)]
    if count<3 and math.hypot(tx,ty)>.83:
        return False
    old.registered=True
    old.delta-=tx*old.along
    old.altitude+=ty
    moved=[]
    for q in items:
        q.x+=tx
        q.y+=ty
        if q.x-q.w*.5<-.05 or q.x+q.w*.5>current['width']+.05 or q.y<-.65:
            continue
        if q.y<.03:
            q.h+=q.y-.03
            q.y=.03
        if q.h>.48:
            moved.append(q)
    views[18]=old,moved
    return True


def select(views, frame):
    if len(views)==1:
        year=next(iter(views))
        return year,screen(views[year][1])
    aligned=register(views,frame)
    old,new=(screen(views[year][1]) for year in (18,23))
    agree=sum(any(duplicate(q,r) for r in new) for q in old)
    def score(cells):
        return sum(max(0,q.score-.16) for q in cells)
    newer=score(new)>=.86*score(old) or (agree>.64*len(old) and len(new)>=len(old))
    year=23 if newer else 18
    picked=new if newer else old
    if aligned or agree>.68*min(len(new),len(old)):
        for q in (old if newer else new):
            if q.score<.5 or any(duplicate(q,r) for r in picked):
                continue
            # The same bay can shift vertically by a second, smaller
            # amount at the bottom of the wall due to perspective.
            if any(abs(q.x-r.x)<.55*(r.w+q.w) and
                   abs(q.mid-r.mid)<.59*(r.h+q.h) for r in picked):
                continue
            if not aligned and not any(abs(q.mid-r.mid)<.4 for r in picked):
                continue
            picked.append(q)
    return year,picked


# Splitting a double-height shop at its transom gives two stacked
# detections, often with half a metre of overlap. Keeping both would
# force a separator through every other entrance on the ground floor.
def consolidate(items):
    ranked=sorted(items,key=lambda q:-(q.score+.055*q.h+.16*bool(q.kind)))
    keep=[]
    for b in ranked:
        if any(duplicate(a,b) for a in keep):
            continue
        keep.append(b)
    rows=cluster(keep)
    clean=[]
    for row in sorted(rows,key=lambda g:-sum(a.score for a in g)):
        pending=[]
        for a in row:
            left,right=a.x-a.w/2,a.x+a.w/2
            if any(min(a.head,b.head)>max(a.y,b.y)+.08
                   and min(b.x+b.w/2,right)>max(b.x-b.w/2,left)+.04 for b in clean):
                continue
            pending.append(a)
        clean.extend(pending)
    return clean


def arcades(view,current,cells,year):
    """Recover the round-headed arcades, including the space above shops.

    Very tall openings with a glazed transom are underrepresented in the
    training set. Detect continuous shaded recesses independently. Require
    repeated vertical piers and a curved crown with two visible springings
    in the original image, and support from detections in that row.
    """
    street=current['street']-current['base']
    if (current['width']<7.4 or current['top']-current['street']<8.5
            or sum(q.y<street+4.0 and q.w>1.3 for q in cells)<2):
        return cells
    origin=max(0,round((view.altitude-street-8.5)*SCALE))
    grey=view.grey[origin:]
    mask=view.mask[origin:]
    if grey.shape[0]<38 or grey.shape[1]<62:
        return cells
    # Compare glazing to the neighbouring stone at the same altitude.
    flat=cv2.blur(grey,(3,3))
    wall=cv2.morphologyEx(flat,cv2.MORPH_CLOSE,np.ones((3,47),np.uint8))
    dark=np.uint8((cv2.subtract(wall,flat)>np.maximum(wall*.24,20))&(mask!=0))*255
    dark=cv2.morphologyEx(dark,cv2.MORPH_CLOSE,np.ones((8,5),np.uint8))
    dark=cv2.morphologyEx(dark,cv2.MORPH_OPEN,np.ones((5,7),np.uint8))
    _,labels,stats,_=cv2.connectedComponentsWithStats(dark)
    found=[]
    for i,(l,t,w,h,area) in enumerate(stats):
        if not i or w<18 or w>63 or h<42 or h<1.38*w or area<.59*w*h:
            continue
        mid=(l+w*.5)/SCALE
        x=(mid-view.delta)/view.along
        top=view.altitude-(origin+t)/SCALE
        y=view.altitude-(origin+t+h)/SCALE
        width=w/SCALE/view.along
        if (top-street<4 or y>street+2.25 or x<width*.5+.08
                or x+width*.5>current['width']-.08):
            continue
        local=labels[t:t+h,l:l+w]==i
        profile=np.argmax(local,axis=0)
        edge=max(2,w//6)
        center=np.median(profile[edge*2:-edge*2])
        left=float(np.median(profile[:edge])-center)
        right=float(np.median(profile[-edge:])-center)
        if max(left,right)>w*.71 or abs(left-right)>w*.33:
            continue
        if center>h*.17 or local.min(axis=0).sum()>w*.7:
            continue
        # Half-circle fit evaluated away from the least stable edge pixel.
        a=np.linspace(-1.,1.,w)
        model=1-np.sqrt(np.maximum(0,1-a*a))
        rise=clamp(float(np.dot(profile-center,model)/np.dot(model,model)),0,w*.51)
        err=float(np.mean(abs(profile-center-rise*model)))
        curved=min(left,right)>=max(1.7,w*.063) and rise>=w*.20 and err<.104*w
        # A shop may not yield a detector box at all (iron grille,
        # advertising etc). Accept its contour only when independently
        # supported by the same axis above the arch.
        if (not any(abs(x-q.x)<width*.5 and q.w>.42*width and q.y<top for q in cells)
                and not any(abs(x-q.x)<.38 and q.y>top and q.h>1.3 for q in cells)):
            continue
        found.append((x,top,y,width,rise/SCALE,curved))
    if len(found)<3:
        return cells
    crown=median(q[1] for q in found)
    span=median(q[3] for q in found)
    use=[q for q in found if abs(q[1]-crown)<.78 and abs(q[3]-span)<span*.25]
    curved=[q[4] for q in use if q[5]]
    if len(use)<3 or len(curved)<max(2,len(use)*.45):
        return cells
    arch=round(max(.35*span,median(curved))*10)
    bottom=clamp(median(q[2] for q in use),street-.1,street+.23)
    bottom=max(.035,bottom)
    crown=min(crown,bottom+7.5)
    if crown-bottom<3.6:
        return cells
    # Glare or foliage can disconnect the crown from its glazed bay in
    # the binary mask. Propagate it only to matching, dark recesses with
    # a shared axis in an upper floor and an observed sill or a
    # continuous dark rectangle between two piers below.
    for q in sorted(cells,key=lambda b:-b.score):
        if (q.w<span*.37 or any(abs(q.x-u[0])<span*.87 for u in use)
                or q.x<span*.6 or q.x+span*.6>current['width']):
            continue
        if not any(r.y>crown and abs(r.x-q.x)<.32 for r in cells):
            continue
        observed=any(abs(r.x-q.x)<.38 and r.y<street+2.35 for r in cells)
        inside=view.region(q.x,bottom+.4,span*.7,crown-bottom-.87)
        left=view.region(q.x-.6*span,bottom+.4,.38,crown-bottom-.87)
        right=view.region(q.x+.6*span,bottom+.4,.38,crown-bottom-.87)
        if cv2.mean(view.mask[inside])[0]<175:
            continue
        sides=min(cv2.mean(view.grey[left],view.mask[left])[0],cv2.mean(view.grey[right],view.mask[right])[0])
        if cv2.mean(view.grey[inside],view.mask[inside])[0] > (.84 if observed else .66)*sides:
            continue
        if not observed:
            # The top of the arcade must also be visible. Don't turn
            # blank shadows or a tree in front of a pier into a shop.
            cap=view.region(q.x,crown+.12,span*.7,.94)
            # Cornices cast a continuous shadow over the keystone.
            cap_light=cv2.mean(view.grey[cap],view.mask[cap])[0]
            if cap_light<.69*sides or cap_light<cv2.mean(view.grey[inside],view.mask[inside])[0]+19:
                continue
            if (view.grey[inside].mean(axis=1)<.78*sides).mean()<.72:
                continue
        use.append((q.x,crown,bottom,span,arch*.1,False))
    result=list(cells)
    for x,_,_,w,_,_ in use:
        bay=Bay(x,bottom,w,crown-bottom,.88,2,year,shape=clamp(arch,3,15))
        result=[q for q in result if abs(q.x-x)>w*.55 or q.y>crown-.15]
        result.append(bay)
    return result


def photometry(views,cells):
    """Distinguish reflected glass, blinds and bright masonry piers.

    A row of bright pilasters can look like yet another set of windows
    to the detector. Check contrast with the local jambs, internal texture
    and independently detected storeys. Retain the rhythm through shutters.
    """
    use=[]
    for q in cells:
        if q.shape or q.score>.79:
            use.append(q)
            continue
        v=views[q.source][0]
        area=v.region(q.x,q.y+.12*q.h,q.w*.77,q.h*.74)
        val,std=cv2.meanStdDev(v.grey[area],mask=v.mask[area])
        patch=v.region(q.x,q.y+.12*q.h,q.w+.97,q.h*.74)
        adj=cv2.mean(v.grey[patch],mask=v.mask[patch])[0]
        contrast=adj-val[0,0]
        if contrast<max(2,adj*.045) and std[0,0]<max(19,adj*.145):
            stack=sum(abs(b.x-q.x)<.29 and abs(b.mid-q.mid)>1.65 for b in cells)
            if not stack or q.score<.44 and stack<2:
                continue
        use.append(q)
    return use


def ornament(view,q):
    # Register a round head only when the two shoulders of an opening
    # are distinctly lower than the central section. Compare against
    # adjacent masonry at this height, not a city-wide colour threshold.
    cut=view.region(q.x,q.head-min(1.7,q.h*.65),q.w*1.36,min(1.7,q.h*.65)+.39)
    piece=view.grey[cut]
    h,w=piece.shape
    if w<14 or h<9 or cv2.mean(view.mask[cut])[0]<218:
        return
    central=piece[:,w//3:-w//3]
    side=max(2,w//8)
    limit=(cv2.mean(piece[:,:side])[0]+cv2.mean(piece[:,-side:])[0])*.5
    inner=cv2.mean(central[h//2:])[0]
    # A thin, light stone hood just above the opening.
    row=central[:max(3,h//3)].mean(axis=1)
    if row.max()>limit+15 and row.max()-row.min()>22:
        q.shape|=64
    if q.shape&15 or limit-inner<27 or q.h<1.6:
        return
    dark=cv2.blur(piece,(3,3))<limit*.46+inner*.54
    top=np.argmax(dark,axis=0)
    top[~dark.any(axis=0)]=h
    crown=float(np.median(top[w*3//8:w*5//8]))
    l=float(np.median(top[w//6:w//4]))-crown
    r=float(np.median(top[-w//4:-w//6]))-crown
    if min(l,r)>=2.5 and abs(l-r)<max(2.6,.18*w) and crown<=h*.44:
        rise=min(q.w*.46,q.h*.34,(l+r)*.91/SCALE)
        q.shape|=clamp(round(rise*10),1,15)


def align(items,width):
    # Keep real asymmetry. Only suppress centimetre-scale detector jitter
    # where a shared lintel or jamb has independent witnesses.
    bands=[]
    for group in cluster(items):
        row=[]
        for q in sorted(group,key=lambda q:-q.score):
            if all(abs(q.x-r.x)>.36*(q.w+r.w)+.055 for r in row):
                row.append(q)
        if not row:
            continue
        row.sort(key=lambda r:r.x)
        sill,head=median(r.y for r in row),median(r.head for r in row)
        for q in row:
            top=q.head
            if abs(sill-q.y)<.135:
                q.y=.32*q.y+.68*sill
            if abs(head-top)<.14:
                top=.3*top+.7*head
            q.h=top-q.y
            q.w=min(q.w,2*min(q.x-.075,width-.075-q.x))
        for a,b in zip(row,row[1:]):
            limit=(b.x-a.x-.09)*2
            if a.w+b.w>limit:
                scale=limit/(a.w+b.w)
                a.w*=scale
                b.w*=scale
        kept=[q for q in row if q.w>=.42 and q.h>=.5]
        if kept:
            bands.append(kept)
    return bands


def complete(bands, wall, view, year):
    # Infer a missing bay only when the pattern repeats in at least two
    # other rows, and the expected pixels are obstructed or absent. Never
    # overwrite visible blank stone or infer a door / shop from an upper floor.
    if len(bands)<3:
        return
    for row in bands:
        if len(row)<2 or any(q.kind for q in row):
            continue
        y,h=median(q.y for q in row),median(q.h for q in row)
        if y<wall['street']-wall['base']+2.55:
            continue
        similar=[g for g in bands if g is not row and abs(g[0].y-y)<10]
        for q in (q for g in similar for q in g if not q.kind):
            if any(abs(q.x-p.x)<(q.w+p.w)*.5+.22 for p in row):
                continue
            if sum(any(abs(q.x-t.x)<.23 and not t.kind for t in g) for g in similar)<2:
                continue
            area=view.region(q.x,y,q.w,h)
            if cv2.mean(view.mask[area])[0]>166:
                continue
            row.append(Bay(q.x,y,q.w,h,.25,0,year,128))
        row.sort(key=lambda q:q.x)


def describe(wall,building,bands):
    upper=[q for row in bands for q in row if q.kind==0]
    level=[median(q.y for q in row) for row in bands]
    gaps=[b-a for a,b in zip(level,level[1:]) if 2.2<b-a<5.4]
    step=median(gaps) if gaps else building['common'].get('storey') or 3.25
    year=building['common'].get('year') or 0
    era=0 if year<=0 else 1+sum(year>=t for t in [1789,1850,1920,1948,1975,2000])
    pitches=[b.x-a.x for row in bands for a,b in zip(row,row[1:]) if not a.kind and not b.kind]
    pitch=median(pitches) if pitches else wall['width']
    ww=median(q.w for q in upper) if upper else 1.4
    wh=median(q.h for q in upper) if upper else 1.95
    if ww>pitch*.71 and wh>step*.55 and (not era or era>=4):
        style=4
    elif year>=1975 or (not era and (ww>1.9 or wall['top']-wall['base']>44)):
        style=3
    elif year>=1920 or (not era and wh/ww<1.24):
        style=2
    else:
        style=int(step>=3.65 and wh/ww>1.42)
    return era,style


def fit(wall,current,building,shots):
    # shots: pairs of observation, candidate table, coordinate frame, depth.
    views={}
    for year,(png,hits,frame,depth) in shots.items():
        if not png or hits is None:
            continue
        if not len(hits) and (len(shots)==1 or not depth):
            continue
        view=View(frame,current,png,depth)
        views[year]=(view,view.candidates(hits,current,year))
    if not views:
        return
    year,items=select(views,current)
    if not items or (len(items)==1 and items[0].score<.61):
        return
    view=views[year][0]
    width=current['width']
    height=current['top']-current['base']
    if 18 in views and (year==18 or sum(1 for q in items if q.source==18)>0 or
                         len(views[18][1])>=len(views[23][1])*.5):
        original=views[18][0]
        if year==18 or getattr(original,'registered',False):
            items=arcades(original,current,items,18)
    if not any(q.shape for q in items) and year==23:
        items=arcades(view,current,items,year)
    items=gates(views,year,current,items,Bay)
    bands=align(consolidate(photometry(views,items)),width)
    if not bands:
        return
    # A sliver visible above a neighbouring roof cannot stand in for all
    # storeys of an otherwise measured tall building.
    seen=wall.get('record') or {}
    if len(bands)==1 and height>10 and min(q.y for q in bands[0])>height*.58 and seen.get('m',0)>=3:
        return
    flat=[q for row in bands for q in row]
    tint,trim,ground,light=view.finish(flat)
    for q in flat:
        views[q.source][0].detail(q,light)
        ornament(views[q.source][0],q)
        if 23 in views:
            views[23][0].geometry(q)
    for row in bands:
        comparable=[q for q in row if not q.kind]
        if len(comparable)>=3:
            peaks=[q.shape&15 for q in comparable if q.shape&15]
            cornice=64 if sum(bool(q.shape&64) for q in comparable)>.42*len(comparable) else 0
            rise=round(median(peaks)) if len(peaks)>.4*len(comparable) else 0
            for q in comparable:
                q.shape=cornice|rise
    complete(bands,current,view,year)
    era,style=describe(current,building,bands)
    motifs(views,year,bands)
    members=strips(views,year,current,bands,style)
    slabs=balconies(views,year,current,bands,style) if 23 in views else []
    return dict(slabs=slabs,members=members,year=year,era=era,style=style,rows=bands,wall=tint,trim=trim,base=ground)
