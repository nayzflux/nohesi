"""Interwar concrete, civic campuses and contemporary architectural screens.

Only the purpose of each CityGML landmark is specified in the catalogue.
Coordinates and faces are derived from measured façade planes and survey
tones. Exposed stair towers, adjacent roofs and secondary blocks are kept.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from landmark_civic import dressed, bay_grid
from landmark_heritage import Front


def concrete(F,s,planes):
    # The garage's east elevation exposes two inclined parking ramps,
    # between rows of horizontal strip windows. The loading front has just
    # three tall interwar concrete bays, with returns on both short sides.
    dressed(s,planes)
    mid=F.w*.5
    rear=F.w>112.
    main=F.w>67. and not rear
    base=.93
    if rear:
        left=F.w*.148
        right=F.w*.99
        bays=4
    elif main:
        left=F.w*.02
        right=F.w*.99
        bays=3
    else:
        left=F.w*.022
        right=F.w*.978
        bays=max(1,round(F.w/16))
    axes=np.linspace(left,right,bays+1)
    if main or rear:
        for i in range(1,len(axes)-1):
            # Align piers to the brightest continuous members of the slab,
            # ignoring diagonal shadows and survey holes near the soffit.
            x=axes[i]
            line=F.gray[round(3./F.step):round(F.h*.82/F.step)].mean(0)
            p=np.arange(len(line))*F.step
            q=np.flatnonzero(abs(p-x)<2.06)
            if len(q):axes[i]=p[q[np.argmax(gaussian_filter1d(line,.46/F.step)[q])]]
    for i,(l,r) in enumerate(zip(axes[:-1],axes[1:])):
        span=r-l
        width=span*(.88 if rear else .93)
        height=min(19.72,F.h-.68)
        x=(l+r)/2
        yield F.feature(53,x,base,width,height,.42,18)
        if rear:
            yield F.feature(54,x,base+2.18+i*2.35,span,2.38,.73)
            yield F.feature(54,x,base+7.13+i*2.35,span,2.38,.73)
    if rear:yield F.feature(53,left*.5,base,left*.87,19.5,.45,18)
    for x in axes:yield F.feature(55,x,base,1.98 if rear else 1.36,19.68,.64)
    yield F.feature(5,mid,20.05,F.w,.52,.67)
    if rear:
        yield F.feature(53,mid,21.14,F.w*.95,3.54,.46)
        yield F.feature(5,mid,25.,F.w,.49,.77)


def posts(F,s,planes):
    # A three-storey rhythm repeated on the three street fronts. The
    # lower level is less visible because of mature plane trees. Continue
    # the measured mullions through the parts where canopies hide the wall.
    if F.w<56. or not 22.<F.h<24.:return
    estimate=max(4,round((F.w-12)/3.6))
    candidates=[]
    for n in range(estimate-2,estimate+4):
        try:
            grid,period=bay_grid(F,F.h*.625,F.h*.97,n,3.62,.06)
        except ValueError:continue
        line=F.gray[round(F.h*.63/F.step):round(F.h*.97/F.step)].mean(0)
        x=np.arange(len(line))*F.step
        values=np.interp(grid,x,line)
        score=np.sum(np.mean(line)-values)
        candidates.append((score,grid,period))
    if not candidates or candidates[0][0]<5:return
    score,bays,pitch=max(candidates,key=lambda row:row[0])
    dressed(s,planes)
    for j,x in enumerate(bays):
        for y in [10.86,14.74,18.75]:
            yield F.feature(0,x,y,1.73,2.72,.23,6,.46)
        yield F.feature(51,x,1.95,pitch*.78,5.25,.36,18)
    for x in np.r_[bays-pitch*.5,bays[-1]+pitch*.5]:
        yield F.feature(3,x,1.62,.56,6.17,.54,6)
    yield F.feature(5,F.w/2,1.46,F.w,.21,.36)
    yield F.feature(5,F.w/2,7.77,F.w,.31,.52)
    yield F.feature(5,F.w/2,9.52,F.w,.27,.68)
    yield F.feature(5,F.w/2,F.h-.42,F.w,.52,.58)


def campus(F,s,planes):
    # Estimate the screen cadence from the upper luminance trace. Individual
    # returns are sparse on glazed walls, hence fit the phase over their width.
    if F.h<14. or F.w<19. or F.w>45.:return
    a,b=round(F.h*.57/F.step),round(F.h*.91/F.step)
    line=F.gray[a:b].mean(0)
    x=np.arange(len(line))*F.step
    low=gaussian_filter1d(line,1.12/F.step)
    signal=line-low
    pitches=np.linspace(.96,1.87,90)
    power=np.abs(np.exp(2j*np.pi*x/pitches[:,None])@signal)/len(x)
    best=int(np.argmax(power))
    if power[best]<1.36:return
    dressed(s,planes)
    p=pitches[best]
    frame=F.w*.20 if abs(F.w-26.5)<.42 else .88
    w=F.w-frame*2
    y=max(2.24,F.h-20.)
    count=round(w/p)
    pitch=w/count
    # Repeating glass slots and projecting mineral fins below a cornice.
    yield F.feature(56,F.w/2,y,w,F.h-y-.44,.37,18)
    for j in range(count+1):
        yield F.feature(6,frame+j*pitch,y,pitch*.41,F.h-y-.3,.64,6)
    yield F.feature(5,F.w/2,y-.29,F.w,.36,.78)
    yield F.feature(5,F.w/2,F.h-.41,F.w,.41,.81)
    if y>3.32:
        yield F.feature(51,F.w/2,.67,F.w*.86,min(4.5,y-.96),.37,18)


def university(F,s,planes):
    # On the Rhône the two parallel ranges have a pavilion at either
    # end. Fit their high and low openings on one axis. Their roofs are
    # processed separately by the contour-based dome detector.
    h,w=F.h,F.w
    if h<14. or w<9.:return
    main=w>28 and h>21
    wing=w>31 and h<17.
    count=9 if main else 9 if wing else 3
    if main:count=round(w/3.82)
    if not main and not wing and w>16:count=5
    try:
        bays,p=bay_grid(F,h*.54,h*.72,count,w/count,.075)
    except ValueError:
        # A low-contrast ashlar façade can be entirely shaded. A repeated
        # courtyard return remains generic unless it shares the roofline.
        if not (main or wing or 10.<w<14.):return
        p=w/count
        bays=(np.arange(count)+.5)*p
    dressed(s,planes)
    roof=h-.67
    if main:roof=19.47
    line=8.05 if main else 7.47 if wing else h*.45
    for j,x in enumerate(bays):
        window=p*.49
        window=np.clip(window,1.24,2.27)
        if j==count//2 and not wing:
            yield F.feature(32,x,.39,p*.69,line-1.11,.66)
        else:
            yield F.feature(1,x,1.41,window,line-2.33,.47)
        yield F.feature(1,x,line+.94,window*1.03,roof-line-2.1 if not main else 4.65,.41)
        if main:yield F.feature(0,x,15.91,window*.91,2.14,.36)
        if not main:yield F.feature(52,x,roof-1.09,window*1.42,.85,.58)
    for x in np.r_[bays-p*.5,bays[-1]+p*.5]:
        x=np.clip(x,.39,w-.39)
        yield F.feature(31,x,line+.26,.71,roof-line,.62)
    for y in [.91,line,roof]:
        yield F.feature(5,w/2,y-.26,w+.27,.35,.76)
    if main:
        for x in [w*.12,w*.88]:
            yield F.feature(46,x,.26,1.07,roof-.19,.9)
        yield F.feature(47,w*.25,19.8,w*.48,3.8,.74)
    elif not wing:
        yield F.feature(17,w/2,roof+.05,w,.92,.6)


def modern(ident,v,f,cloud,charts,planes):
    if ident not in (1017,1030,1068,1310):return
    tri=v[f]
    campus_axis=np.array([-.88,0,-.47])
    offset=v@campus_axis
    for s,R,area in sorted(charts(v,f),key=lambda c:-c[2]):
        if area<123. or abs(R[1,2])>.012:continue
        points=tri[s]
        dims=np.ptp(points.reshape(-1,3)@R,axis=0)
        w,h=dims[:2]
        if h<14.:continue
        if ident==1068 and (R[:,2]@campus_axis<.98 or
                            np.mean(points@campus_axis)<offset.max()-6.5):continue
        if ident==1017 and (w<22. or area/(w*h)<.68):continue
        if ident==1030 and (w<56. or area/(w*h)<.89):continue
        if ident==1310 and (w<19. or area/(w*h)<.84):continue
        try:F=Front(points,R,cloud,step=.12)
        except ValueError:continue
        fn={1017:concrete,1030:posts,1068:university,1310:campus}[ident]
        yield from fn(F,s,planes)
