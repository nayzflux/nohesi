"""Architectural orders on the outer façades of Lyon's public buildings.

The façade planes, depths and module positions are in the CityGML frame.
Large groups of bays are fitted together on the 2023 survey so that shadows,
trees, café tents or traffic cannot erase an isolated ground-floor opening.
No aerial photograph or colour sample is shipped in the result.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from landmark_heritage import Front


def bay_grid(F,lo,hi,count,period,tolerance=.13,depth=False):
    """Fit a symmetric grid to the averaged stone/glass contrast of a storey.
    Templates fix the number of arches. The scan fixes spacing and phase.
    Score the whole rhythm, not just the darkest part of a glazed wall."""
    a,b=round(lo/F.step),round(hi/F.step)
    source=F.depth if depth else F.gray
    line=gaussian_filter1d(source[a:b].mean(0),.21/F.step)
    x=np.arange(len(line))*F.step
    centre=F.w*.5
    def support(at):return np.interp(at,x,line)
    def score(pitch,mid):
        bays=mid+pitch*(np.arange(count)-(count-1)*.5)
        if bays[0]<.26*pitch or bays[-1]>F.w-.26*pitch:return -np.inf
        gap=(support(bays-pitch*.46)+support(bays+pitch*.46))*.5
        inside=(support(bays-pitch*.14)+support(bays+pitch*.14)+support(bays))/3
        return float(np.mean(gap-inside))*(1-abs(mid-centre)/pitch*.31)
    options=((score(p,m),p,m) for p in np.linspace(period*(1-tolerance),period*(1+tolerance),41)
             for m in np.arange(centre-.27*period,centre+.28*period,F.step))
    contrast,p,m=max(options)
    if contrast<(.13 if depth else 5.):
        raise ValueError(f'Weak scan rhythm of {count} bays, contrast={contrast:.2f}')
    return m+p*(np.arange(count)-(count-1)*.5),p


def dressed(rows,planes,tone=10):
    for wall in planes:
        if wall.rows[0] in rows:
            wall.framed=True
            wall.paint[:]=tone
            wall.features=[]


def celestins(rows,planes):
    # Three arched entries below a loggia. Dark recesses in the upper
    # gallery are also visible in depth, independently of the cast shade.
    F,s=max((r for r in rows if 21<r[0].w<27 and 21<r[0].h<25),key=lambda r:r[0].w)
    bays,pitch=bay_grid(F,F.h*.54,F.h*.72,3,F.w*.243,.09,True)
    y0,y1=round(.3*F.h/F.step),round(.44*F.h/F.step)
    y=(y0+np.argmax(np.median(F.depth[y0:y1],axis=1)))*F.step
    mid=F.w/2
    dressed(s,planes)
    datum=1.94
    yield F.feature(5,mid,datum-.33,F.w,.36,.53)
    for x in bays:
        yield F.feature(28,x,datum,pitch,y-datum,.94)
        yield F.feature(29,x,y+.05,pitch,F.h*.827-y,.89)
    yield F.feature(17,bays[1],y,pitch*3+.68,1.27,1.8)
    for x in np.r_[bays-pitch*.5,bays[-1]+pitch*.5]:
        yield F.feature(46,x,y+.14,1.04,F.h*.83-y,1.02)
    for x in [F.w*.081,F.w*.919]:
        yield F.feature(0,x,datum+.62,1.35,3.55,.38)
        yield F.feature(46,x,datum+3.99,.92,3.04,.5)
        yield F.feature(46,x,y+.12,1.,F.h*.839-y,.68)
    yield F.feature(5,mid,F.h*.84,F.w+.56,.61,.92)
    yield F.feature(30,mid,F.h*.872,F.w+.22,1.02,.52)
    yield F.feature(47,mid,F.h*.917,pitch*2.18,F.h*.207,.69)
    for x in [F.w*.145,F.w*.855]:
        yield F.feature(35,x,F.h*.91,1.32,2.1,.44)
    for wing,faces in rows:
        if 5.<wing.w<7. and 18.<wing.h<21.:
            dressed(faces,planes)
            x=wing.w*.5
            for y,h in [(datum+.37,2.54),(datum+3.39,4.7),(datum+8.54,4.1)]:
                yield wing.feature(1,x,y,1.86,h,.38)
            yield wing.feature(34,x,wing.h*.765,2.45,3.32,.56)
            for x in [.68,wing.w-.68]:
                yield wing.feature(31,x,datum,.87,wing.h-datum-.3,.48)
            yield wing.feature(5,wing.w*.5,wing.h-.24,wing.w+.58,.42,.78)


def brotteaux(rows,planes):
    # Five fanlights above a common glass-and-iron marquise. Both wings
    # retain their independently measured rhythm and irregular ends.
    F,s=max((r for r in rows if 42<r[0].w<49),key=lambda r:r[0].h)
    dressed(s,planes)
    bays,pitch=bay_grid(F,F.h*.54,F.h*.77,5,F.w*.18,.1)
    mid=F.w/2
    band=np.median(F.depth,axis=1)
    levels=np.flatnonzero(band>2.7)
    line=levels[-1]*F.step if len(levels) else F.h*.46
    line=np.clip(line,F.h*.39,F.h*.51)
    for x in bays:
        yield F.feature(43,x,line+.13,pitch*.78,F.h*.91-line,.69)
        for j in [-1,0,1]:
            yield F.feature(0,x+j*pitch*.249,1.,pitch*.225,line-1.23,.52,18)
    for x in np.r_[bays-pitch*.5,bays[-1]+pitch*.5]:
        yield F.feature(31,x,.88,1.3,F.h-.96,.73)
    yield F.feature(5,mid,line-.38,F.w,.44,.89)
    yield F.feature(44,mid,line-.13,F.w,.83,1.32,18,2.4)
    yield F.feature(5,mid,F.h-.6,F.w+.23,.67,.91)
    yield F.feature(45,mid,F.h-.2,5.32,5.2,.69)
    for x in [bays[0],bays[1],bays[-2],bays[-1]]:
        yield F.feature(36,x,F.h+.66,2.18,2.24,-.09,12,.87)
    for wing,faces in rows:
        if 42.<wing.w and 10.<wing.h<13.9:
            p=wing.step
            # Canopy and doorways below the arcade. Average the upper
            # glass where mature trees hide the ground floor in the scan.
            levels=np.flatnonzero(np.median(wing.depth,axis=1)>2.6)
            height=levels[-1]*p if len(levels) else wing.h*.48
            height=np.clip(height,wing.h*.36,wing.h*.5)
            n=round(wing.w/5.38)
            width=wing.w/n
            for j in range(n):
                x=(j+.5)*width
                yield wing.feature(51,x,1.05,width*.83,height-1.11,.36,18)
                yield wing.feature(3,x-width*.46,1.05,width*.13,height-1.07,.42,6)
            yield wing.feature(44,wing.w/2,height-.25,wing.w,.67,1.,18,2.38)
            yield wing.feature(5,wing.w/2,wing.h-.19,wing.w,.38,.52)


def halle(rows,planes,cloud):
    F,s=max(rows,key=lambda r:r[0].w)
    if F.w<70:raise ValueError('Missing industrial gable')
    top=F.h*1.865
    corners=np.array([[F.origin,F.at(F.w,0),F.at(0,top)]])
    F=Front(corners,F.rot,cloud)
    # Nine stepped iron vaults. Determine each head from measured wall
    # recesses. The independently modelled side pavilions cover the sill.
    bays,pitch=bay_grid(F,5.3,8.4,9,F.w*.093,.08,True)
    for r,idx in rows:
        if abs((r.origin-F.origin)@F.n)<.63:dressed(idx,planes,9)
    step=F.step
    for j,x in enumerate(bays):
        centre=abs(j-4)
        l,r=round((x-1.33)/step),round((x+1.33)/step)
        mean=np.median(F.depth[:,l:r],axis=1)
        expected=F.h*(.721-.12*centre+.0025*centre**2)
        lo,hi=int((expected-1.36)/step),int((expected+1.36)/step)
        rise=np.gradient(gaussian_filter1d(mean,.22/step))
        top=(np.argmax(rise[lo:hi])+lo)*step
        sill=4.97 if centre>=2 else .41
        yield F.feature(50,x,sill,pitch*.88,top-sill,.57,18)
        if centre<2:
            yield F.feature(51,x,.20,pitch*.93,4.66,.86,18)
        yield F.feature(5,x,top+.68,pitch+.04,.29,.55,18)
        for sign in (-1,1):
            yield F.feature(6,x+sign*pitch*.42,sill,.18,top+.97-sill,.69,18)
    yield F.feature(6,F.w/2,4.74,F.w*.89,.41,.88,18)
    for side,faces in rows:
        if 21.<side.w<24 and 5.<side.h<7.:
            dressed(faces,planes,9)
            for u in range(3):
                x=(u+.5)*side.w/3
                yield side.feature(51,x,.31,side.w*.294,4.06,.35,18)
            yield side.feature(5,side.w/2,side.h-.16,side.w+.26,.25,.58,18)


def ainay(rows,planes,cloud,tri):
    # The projecting bell tower is broken into three almost coplanar
    # returns. Fit a shared plane across its central pair of buttresses.
    frame,s=max((r for r in rows if r[0].w<6 and r[0].h>23),key=lambda r:r[0].w)
    F=Front(tri[s],frame.rot,cloud,width=20.1)
    reference=frame.origin
    for wall,idx in rows:
        delta=wall.origin-reference
        if abs(delta@frame.n)<1.9 and abs(delta@frame.u)<12.:dressed(idx,planes)
    mid=F.w*.5
    portals,pitch=bay_grid(F,3.8,6.,3,6.12,.13)
    for i,x in enumerate(portals):
        centre=i==1
        yield F.feature(48,x,2.4,4.59 if centre else 3.26,6.1 if centre else 4.49,
                        .71 if centre else .51,6,1.96)
    lower=9.83
    for x in np.linspace(mid-.5*pitch,mid+.5*pitch,3):
        yield F.feature(1,x,lower,1.16,3.23,.39,6,1.11)
    for x in [mid-pitch,mid+pitch]:
        yield F.feature(1,x,lower,1.27,2.71,.32,6,1.16)
    yield F.feature(5,mid,lower-.74,F.w-.52,.46,.54,6,1.7)
    for x in [mid-4,mid+4]:
        yield F.feature(3,x,2.15,.54,23.36,.42,6,1.11)
    for y,count in [(16.08,3),(22.58,4)]:
        yield F.feature(5,mid,y-.65,8.35,.4,.49,6,1.22)
        p=7.5/count
        for j in range(count):
            x=mid+((j+.5)/count-.5)*7.5
            yield F.feature(1,x,y,p*.63,2.57,.34,6,1.02)
            yield F.feature(4,x,y-.06,p*.89,1.92,.52,6,1.14)
    yield F.feature(5,mid,F.h-.24,8.15,.40,.31,6,1.18)


def outer(facets,planes,cloud,tri,nominal):
    # The stone front on the place des Terreaux is not always one chart:
    # buttresses and recessed doorways may split it into dozens of islands.
    # Register a common plane to the largest vertical public-facing patches,
    # retaining the outer depth of each island for column and sill offsets.
    direction=np.median([r.n for r,_ in facets if r.h>=19.],axis=0)
    direction[1]=0
    direction/=np.linalg.norm(direction)
    axis=np.cross([0.,1.,0.],direction)
    R=np.column_stack([axis,[0.,1.,0.],direction])
    data=tri@R
    patch=[s for r,s in facets if r.h>=19.]
    envelope=data[np.concatenate(patch)].reshape(-1,3)
    front=envelope[:,2].max()
    edge=envelope[envelope[:,2]>front-3.35]
    lo,hi=edge.min(0),edge.max(0)
    # Guard against survey identity drift and non-front courtyards.
    span=hi[0]-lo[0]
    if abs(span-nominal)>nominal*.06:raise ValueError(f'Facade span {span:.2f} expected {nominal}')
    y=lo[1]
    left=lo[0]
    origin=R@np.array([left,y,front])
    box=np.array([[origin,origin+axis*span,origin+[0.,33.,0.]]])
    F=Front(box,R,cloud,step=.115)
    pts=(tri-origin)@R
    line=(pts[:,:,1].min(1)<16.3)&(pts[:,:,1].max(1)>16.3)
    X=pts[line]
    # Uniform level through the upper windows (less occluded in photogrammetry).
    a=X;b=np.roll(X,1,axis=1)
    j=(a[:,:,1]<16.3)!=(b[:,:,1]<16.3)
    aa=a[j];bb=b[j]
    hits=(aa+(bb-aa)*((16.3-aa[:,1])/(bb[:,1]-aa[:,1]))[:,None]).reshape(-1,2,3)
    def depth(x,w):
        t=hits[:,:,0]
        overlap=(np.min(t,1)<x+w*.49)&(np.max(t,1)>x-w*.49)
        return float(np.max(hits[overlap,:,2]))
    for r,s in facets:
        start=(r.origin-origin)@direction
        if start>-3.28:
            dressed(s,planes)
    return F,depth


def centres(F,expected,reach=1.5):
    # Submetre adjustment of uneven window sequences using the upper-storey
    # gray valleys. Keep coupled tiers on the same axis.
    p=F.step
    g=F.gray
    strip=g[round(12/p):round(16/p)].mean(0)*.62+g[round(18.5/p):round(21.3/p)].mean(0)*.38
    signal=gaussian_filter1d(strip,.42/p)
    x=np.arange(len(signal))*p
    for target in expected:
        local=np.where(abs(x-target)<reach)[0]
        if len(local)<2:continue
        centre=x[local[np.argmin(signal[local]+7*((x[local]-target)/reach)**2)]]
        yield float(centre)


def museum(rows,planes,cloud,tri):
    F,deck=outer(rows,planes,cloud,tri,101.)
    pitch=F.w/102.
    # Uneven flanking arcades, paired side towers and a five-bay central
    # pavilion. Use the measured spacing priors, then refit to the scan.
    seed=[2.5,6.6,9.5,14.8,20.8,26.8,33.2,38.8,42.4,46.6,51.4,55.8,60.,64.,69.5,75.2,81.4,87.6,92.9,96.2,99.5]
    bays=list(centres(F,np.array(seed)*pitch,1.08))
    edges=[.34,*[(x+y)*.5 for x,y in zip(bays,bays[1:])],F.w-.34]
    for j,x in enumerate(bays):
        primary=j==len(bays)//2
        span=min(x-edges[j],edges[j+1]-x)*2
        width=np.clip(.52*span,1.18,2.1)
        if primary:
            d=deck(x,4.31)
            yield F.feature(32,x,1.8,3.54,7.03,d+1.12,6,2.4)
            for u in [x-2.63,x+2.63]:
                yield F.feature(46,u,1.76,1.15,8.42,d+.96,6,2.16)
            yield F.feature(47,x,10.06,7.18,2.03,d+.81,6,1.88)
            yield F.feature(17,x,10.26,6.6,1.03,d+1.53,6,2.43)
        else:
            d=deck(x,width)
            yield F.feature(48 if j in (3,17) else 0,x,1.97,width*1.12,4.43,d+.46,6,.98)
            yield F.feature(33,x,6.87,width*1.06,1.66,d+.42,6,.89)
        d=deck(x,width)
        yield F.feature(0,x,12.02,width,4.01,d+.32,6,1.)
        yield F.feature(0,x,18.42,width*.93,3.35,d+.32,6,1.)
        yield F.feature(52,x,16.18,width*1.34,.96,d+.65,6,1.22)
        yield F.feature(5,x,11.86,width*1.31,.24,d+.53,6,1.13)
        yield F.feature(5,x,18.21,width*1.31,.2,d+.51,6,1.13)
    for x in edges:
        d=deck(x,.87)
        yield F.feature(31,x,10.4,.74,12.41,d+.45,6,1.12)
        yield F.feature(3,x,1.71,.82,8.08,d+.33,6,.99)
    for j,(a,b) in enumerate(zip(edges[:-1],edges[1:])):
        x=(a+b)*.5
        d=deck(x,b-a)
        for y,h in [(1.52,.23),(9.82,.54),(22.91,.73)]:
            yield F.feature(5,x,y,b-a,h,d+.59,6,1.33)
    mid=F.w*.5
    d=deck(mid,8.2)
    for delta in [-4.6,0.,4.6]:
        x=mid+delta
        yield F.feature(1,x,25.62,1.76,3.69,d-.25,6,1.03)
        yield F.feature(4,x,25.41,2.27,2.97,d+.04,6,1.22)
    yield F.feature(5,mid,30.54,13.87,.56,d+.26,6,1.6)
    yield F.feature(17,mid,23.84,16.35,1.13,d+.31,6,1.38)
    for x in [mid-7.64,mid+7.64]:yield F.feature(35,x,24.9,1.47,2.1,d-.14,6,1.34)


def townhall(rows,planes,cloud,tri):
    F,deck=outer(rows,planes,cloud,tri,48.5)
    # Four paired openings either side of the grand vestibule.
    line=F.gray[round(3./F.step):round(8./F.step)].mean(0)
    j0=round(F.w*.41/F.step)
    j1=round(F.w*.59/F.step)
    mid=np.clip((j0+np.argmin(gaussian_filter1d(line,.87/F.step)[j0:j1]))*F.step,F.w*.48,F.w*.52)
    seed=mid+F.w*np.array([-.422,-.327,-.216,-.125,0.,.125,.216,.327,.422])
    bays=list(centres(F,seed,1.04))
    bays[4]=mid
    ends=[.47,*[(x+y)*.5 for x,y in zip(bays,bays[1:])],F.w-.47]
    for j,x in enumerate(bays):
        d=deck(x,2.)
        if j==4:
            yield F.feature(32,mid,2.03,4.28,6.78,d+.44,6,2.41)
            yield F.feature(17,mid,9.65,7.28,1.51,d+1.79,6,2.44)
            yield F.feature(34,mid,22.72,5.84,6.08,d+.54,6,1.73)
        else:
            yield F.feature(0,x,3.12,1.82,4.32,d+.42,6,.93)
            yield F.feature(52,x,7.56,2.49,.97,d+.56,6,1.2)
            yield F.feature(1,x,20.45,1.6,2.79,d+.41,6,.91)
        yield F.feature(0,x,11.19,2.16,4.96,d+.45,6,1.22)
        yield F.feature(52,x,16.29,3.09,1.34,d+.77,6,1.46)
        yield F.feature(17,x,11.09,2.39,1.06,d+.82,6,1.67)
    for x in ends:
        d=deck(x,.82)
        yield F.feature(46,x,10.,.98,8.92,d+.66,6,1.57)
        yield F.feature(31,x,1.85,1.1,7.66,d+.49,6,1.28)
    for a,b in zip(ends[:-1],ends[1:]):
        x=(a+b)*.5
        d=deck(x,b-a)
        for y,h in [(1.52,.31),(9.44,.58),(18.94,.72),(24.05,.48)]:
            yield F.feature(5,x,y,b-a,h,d+.49,6,1.63)
    for x in [F.w*.116,F.w*.884]:
        d=deck(x,7.34)
        yield F.feature(47,x,24.28,10.68,3.42,d+.38,6,1.48)
        for j in [-1,1]:yield F.feature(36,x+j*2.35,26.16,2.3,2.69,d+.05,6,1.28)
    d=deck(mid,6.28)
    yield F.feature(47,mid,25.13,10.,5.72,d+.24,6,1.29)
    for x in [mid-5.73,mid+5.73]:
        yield F.feature(35,x,24.7,1.36,2.53,d+.35,6,1.31)
    # Orientation of the campanile is independent of the palace wall.
    # Dress each of its four real vertical faces, including the rear dial.
    # Select only the square high shaft above the central gable.
    for r,s in rows:
        if r.origin[1]-F.origin[1]<24. or not 6.<r.w<9. or not 12.<r.h<16.:continue
        dressed(s,planes)
        x=r.w*.5
        yield r.feature(45,x,r.h*.70,5.21,5.16,1.36)
        yield r.feature(1,x,r.h*.14,2.11,r.h*.52,1.26)
        yield r.feature(5,x,r.h*.65,r.w+1.72,.41,1.39)
        yield r.feature(5,x,r.h-.07,r.w+1.82,.48,1.44)
        for px in [.54,r.w-.54]:
            yield r.feature(31,px,.18,.79,r.h-.17,1.27)


def civic(ident,v,f,cloud,charts,planes):
    # Select the public side in the monument catalogue, then register
    # against the measured CityGML basis and the scanned façade.
    target={10:[.87,0,.50],1018:[-1.,0,.03],1061:[.04,0,-1.],
            1003:[-.89,0,-.45],25:[-.99,0,.14],43:[-.15,0,-.99]}
    if ident not in target:return
    tri=v[f]
    n=np.asarray(target[ident])
    n/=np.linalg.norm(n)
    rows=[]
    for s,R,area in sorted(charts(v,f),key=lambda c:-c[2]):
        if area<37:continue
        tower=ident==25 and tri[s,:,1].min()-v[:,1].min()>23
        if not tower and R[:,2]@n<.992:continue
        local=tri[s]@R
        if np.ptp(local[:,:,1])<5.2:continue
        try:
            F=Front(tri[s],R,cloud)
        except ValueError:
            continue
        rows.append((F,s))
    if ident==10:yield from celestins(rows,planes)
    elif ident==1018:yield from brotteaux(rows,planes)
    elif ident==1061:yield from halle(rows,planes,cloud)
    elif ident==1003:yield from ainay(rows,planes,cloud,tri)
    elif ident==25:yield from townhall(rows,planes,cloud,tri)
    elif ident==43:yield from museum(rows,planes,cloud,tri)
