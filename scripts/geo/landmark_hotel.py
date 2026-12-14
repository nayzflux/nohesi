"""Storeys and symbolic stonework of the survey's monumental Rhône frontage.

All origins, offsets, heights and support polygons are in façade-local metres.
The roof pavilion, wings and door axes are found in the photomesh + CityGML.
Stone mouldings, ironwork and gilded ornaments are stylised reconstructions.
"""
import numpy as np
import cv2 as cv
import shapely as sh
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d
from landmark_heritage import Front


def frontage(v,f,cloud,charts,planes):
    """The public arcade faces the longest collinear sequence of façades."""
    tri=v[f]
    sides=[q for q in charts(v,f) if abs(q[1][1,2])<.025 and q[2]>80.]
    if not sides:return
    def support(group):
        rows,R,_=group
        center=tri[rows].mean((0,1))
        return sum(a for ids,M,a in sides if R[:,2]@M[:,2]>.96
                   and abs((tri[ids].mean((0,1))-center)@R[:,2])<8.)
    rows,R,_=max(sides,key=lambda t:(support(t),t[2]))
    ref=tri[rows].mean((0,1))
    byface={k:w for w in planes for k in w.rows}
    available=[(ids,M,area) for ids,M,area in sides
               if M[:,2]@R[:,2]>.96 and ids[0] in byface
               and (tri[ids].mean((0,1))-ref)@R[:,2]>-8.
               and np.ptp(tri[ids][:,:,1])>16.]
    # A CityGML division may cross a bay diagonally. Join neighbouring
    # faces here only when they share the seam and the projection error
    # on the whole candidate remains below the depth of a stone reveal.
    while available:
        rows,rot,_=max(available,key=lambda t:t[2])
        available=[q for q in available if q[0][0]!=rows[0]]
        keep=[rows[0]]
        anchor=tri[rows[0],0]
        for ids,M,_ in available:
            if rot[:,2]@M[:,2]<.999:continue
            shared=np.intersect1d(f[rows],f[ids])
            if len(shared)<2:continue
            delta=(tri[ids]-anchor)@rot[:,2]
            if delta.max()>.13 or delta.min()<-.29:continue
            rows=np.concatenate([rows,ids])
            keep.append(ids[0])
        available=[q for q in available if q[0][0] not in keep]
        pts=tri[rows]
        try:g=Front(pts,rot,cloud)
        except ValueError:continue
        # A shallow setback is permitted for a joined bay. Place the new
        # arch so that its rear return still intersects both pieces of wall.
        displacement=(pts-g.origin)@g.n
        g.origin+=g.n*max(-.085,min(0.,displacement.min()+.16))
        g.walls=[byface[k] for k in keep]
        uv=((pts-g.origin)@rot)[:,:,:2]
        g.polygon=sh.union_all(sh.polygons(uv),grid_size=.003).buffer(.015)
        g.hits=[]
        # Separate the shadow of each glazing panel from a projecting band
        # shared across many bays. Use relative contrast at each storey.
        p=g.step
        gray=g.gray.clip(25.,245.)
        side=cv.morphologyEx(gray,cv.MORPH_CLOSE,np.ones((1,round(4.5/p)),'u1'))
        tone=np.where(g.valid,1-(gray+5)/(side+5),0.)
        vertical=gaussian_filter1d(tone.mean(1),.29/p)
        peaks,props=find_peaks(vertical,distance=1.5/p,prominence=.04,width=.55/p,rel_height=.6)
        for k,r in enumerate(peaks):
            b,t=props['left_ips'][k]*p,props['right_ips'][k]*p
            strip=tone[round(b/p):round(t/p)]
            c=gaussian_filter1d(strip.mean(0),.21/p)
            x,values=find_peaks(c,distance=2.2/p,prominence=.12,width=.56/p,rel_height=.5)
            if not len(x):continue
            g.hits.append((b,t,x*p,float(np.median(values['widths']*p)),c))
        g.tone=tone
        yield g


def storeys(fronts):
    """Combine the independently visible levels using robust height votes.
    A single ground-storey arcade may span both rows of another wing."""
    levels=[]
    for g in fronts:
        for b,t,xs,w,c in g.hits:
            if len(xs)<5 or t-b<1.1:continue
            levels.append([b,t,w])
    if len(levels)<8:return
    values=np.asarray(levels)
    h=np.arange(0.,max(g.h for g in fronts),.08)
    center=values[:,:2].mean(1)
    votes=np.exp(-((h[:,None]-center)/.6)**2)
    heights=find_peaks(votes.sum(1),height=2.41,distance=2.3/.08)[0]
    if len(heights)!=4:return
    rows=np.array([np.median(values[np.abs(center-h[k])<.86],axis=0) for k in heights])
    if np.min(rows[1:,0]-rows[:-1,1])<.12:return
    return rows


def centres(g,rows):
    """Vote over the upper openings. The ground-storey rhythm may be
    occluded by awnings, shopfronts and the public space between arcades."""
    p=g.step
    central=g.h-rows[-1,1]>6.
    principal=np.stack([g.tone[round(b/p):round(t/p)].mean(0) for b,t,w in rows[2:]])
    projection=gaussian_filter1d(principal.mean(0),.19/p)
    x,peak=find_peaks(projection,distance=(2.84 if central else 3.8)/p,prominence=.082,width=.56/p)
    xs=x*p
    if len(xs)<3:return xs
    if central:
        return xs
    intervals=np.diff(xs)
    pitch=np.median(intervals)
    if 4.7<pitch<6.45:
        # Keep the expanded end bays. Regularise only the interior rows
        # which have the same rhythm on both sides.
        regular=np.r_[False,(np.abs(intervals[:-1]-pitch)<.72)&(np.abs(intervals[1:]-pitch)<.72),False]
        smoothed=gaussian_filter1d(xs,1.)
        xs[regular&((xs-smoothed)**2<.15)]=smoothed[regular&((xs-smoothed)**2<.15)]
    return xs


def course(g,left,right,y,h,d):
    """Clip the cornice against the sloping edges of the original wall."""
    section=sh.LineString([[left,y],[right,y]])
    for p in sh.get_parts(section.intersection(g.polygon)):
        if p.length<1.85:continue
        a,_,b,_=p.bounds
        yield g.feature(5,(a+b)*.5,y,b-a,h,d)


def window(g,kind,x,y,w,h,d=.22):
    if not g.polygon.covers(sh.box(x-w*.5-.19,y,x+w*.5+.19,y+h)):return
    yield g.feature(kind,x,y,w,h,d)


def wing(g,rows,xs):
    """Map real rows onto the colonnade. Reject seams and occluded backs."""
    ground,mezzanine,main,attic=rows
    b,t,w=ground
    full=any(B<mezzanine[0]-.5 and T>mezzanine[0]+1. for B,T,*_ in g.hits)
    top=mezzanine[1] if full else t
    # Sills relate to slab height, not the artificial underground foundation
    # of the CityGML shell. The base is deliberately just inside that slab.
    sill=max(.27,b-1.28)
    for x in xs:
        W=min(3.1,w,2*min(x-.21,g.w-x-.21))
        if W<2.1:continue
        yield from window(g,12,x,sill,W,top-sill,.235)
        if not full:
            B,T,W=mezzanine
            yield from window(g,1,x,B,W,T-B)
        B,T,W=main
        yield from window(g,0,x,B,W,T-B)
        B,T,W=attic
        yield from window(g,0,x,B,W,T-B)
    yield from course(g,0,g.w,mezzanine[1]+.51,.34,.34)
    yield from course(g,0,g.w,main[0]-.35,.28,.29)
    yield from course(g,0,g.w,attic[0]-.33,.25,.28)
    yield from course(g,0,g.w,g.h-.58,.38,.42)
    if g.h>attic[1]+2.5:
        yield g.feature(17,g.w*.5,g.h-.25,g.w-.17,1.26,.24)
    if len(xs)<6:return
    pitch=np.median(np.diff(xs))
    # End pavilions project slightly and interrupt the perfectly regular
    # rhythm. Bracket them with real pilasters between adjacent windows.
    for i,interval in enumerate(np.diff(xs)):
        if not (interval>pitch*1.11 or i in (0,len(xs)-2)):continue
        x=(xs[i]+xs[i+1])*.5
        a=mezzanine[1]+.89
        h=g.h-a-.66
        if g.polygon.covers(sh.box(x-.45,a,x+.45,a+h)):
            yield g.feature(31,x,a,.79,h,.46)


def pavilion(g,rows,xs):
    cap=[entry for entry in g.hits if entry[0]>rows[-1,1]+3.]
    if not cap:return
    B,T,entrances,W,_=cap[-1]
    entrances=[x for x in entrances if g.polygon.covers(sh.box(x-W*.6,B,x+W*.6,T))]
    if len(entrances)!=3 or np.ptp(np.diff(entrances))>.9:return
    centre=entrances[1]
    pitch=np.mean(np.diff(entrances))
    if pitch<5.4:return
    lo,hi=centre-1.5*pitch,centre+1.5*pitch
    ground,mezzanine,main,attic=rows
    lobby=max(.27,ground[0]-1.28)
    cornice=mezzanine[1]+.54
    beam=attic[1]+1.71
    for i,x in enumerate(entrances):
        central=i==1
        # The central bay rises through the mezzanine. Side entrances have
        # the same sill but a deeply recessed rounded head.
        if central:
            yield g.feature(32,x,lobby,pitch*.54,cornice-lobby-.16,.86)
        else:
            yield g.feature(1,x,lobby,pitch*.32,cornice-lobby-.54,.46)
        w=pitch*(.45 if central else .316)
        h=main[1]-main[0]+(1.81 if central else .23)
        yield g.feature(0,x,main[0]-.23,w,h,.44)
        if central:
            yield g.feature(34,x,main[0]+h+.14,w*1.37,2.4,.69)
        else:
            yield g.feature(0,x,attic[0],w,attic[1]-attic[0],.37)
        yield g.feature(0,x,B,max(W,w),T-B,.38)
    for x in xs:
        if lo-1.<x<hi+1.:continue
        yield from window(g,12,x,lobby,ground[2],ground[1]-lobby)
        yield from window(g,1,x,mezzanine[0],mezzanine[2],mezzanine[1]-mezzanine[0])
        yield from window(g,0,x,main[0],main[2],main[1]-main[0])
        yield from window(g,33,x,attic[0],2.42,2.42,.49)
    for x in np.linspace(lo,hi,4):
        yield g.feature(31,x,cornice+.4,1.48,beam-cornice-.64,1.17)
        yield g.feature(31,x,beam+.55,1.02,g.h-beam-.72,.7)
        yield g.feature(35,x,g.h+.29,1.34,2.41,.7)
        if x not in (lo,hi):yield g.feature(31,x,lobby,1.25,cornice-lobby-.29,.85)
    yield from course(g,0.,g.w,cornice,.42,.88)
    yield from course(g,0.,g.w,beam-.35,.79,1.14)
    yield from course(g,lo-.37,hi+.37,g.h-.17,.48,1.18)
    yield g.feature(34,centre,g.h-.23,pitch*.87,pitch*.52,1.28)


def grand_hotel(v,f,cloud,charts,planes):
    fronts=list(frontage(v,f,cloud,charts,planes))
    rows=storeys(fronts)
    if rows is None:return
    for g in fronts:
        xs=centres(g,rows)
        if not len(xs):continue
        central=g.h-rows[-1,1]>6.
        objects=list((pavilion if central else wing)(g,rows,xs))
        if not objects or not any(p[4] in (0,1,12) for p in objects):continue
        for wall in g.walls:
            wall.paint[:]=10
            wall.features=[]
            wall.framed=True
        yield from objects
