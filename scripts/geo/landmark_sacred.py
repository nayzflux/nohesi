"""Additional survey templates for churches, the mosque and Villa Lumière.

An opening is located in its architectural component's local axes. The
number of bays and storeys describes the monument; where visible, their
phase and spacing are inferred from the 2023 survey. Do not lose the
original recessed geometry or apply a frame across an unrelated annexe.
"""
import numpy as np
from landmark_civic import bay_grid, dressed
from landmark_heritage import Front,UnobservedFront
from landmark_crowns import slices


class Elevation(Front):
    # Some entrances in street shadow have no usable aerial returns.
    # Retain the frame of the actual wall, including the door reveals.
    def __init__(self,tri,R,cloud):
        try:
            super().__init__(tri,R,cloud)
            self.observed=True
        except UnobservedFront:
            # The geometric frame is available without a reflectance grid.
            self.observed=False

    def bays(self,count,bottom,top):
        pitch=self.w/count
        if self.observed:
            try:return bay_grid(self,bottom,top,count,pitch,.065)[0]
            except ValueError:pass
        return pitch*(np.arange(count)+.5)


def blandine(F,base,ratio):
    # The GML of Sainte-Blandine has real holes in the stone planes for
    # paired lancets. Keep them paired at the measured springing height.
    w,h=F.w,F.h
    x=.5*w
    if 14.<base<17 and 6<h<7 and w>11:
        count=round(w/5.3)
        for u in F.bays(count,.22,4.35):
            yield F.feature(15,u,.23,2.38,3.54,.48)
        yield F.feature(5,x,h-.55,w,.34,.47)
    elif base>32 and 2.5<w<3.3 and 7<h<9:
        yield F.feature(1,x,.16,1.31,5.77,.35)
        for u in [.31,w-.31]:yield F.feature(16,u,.02,.36,5.16,.41)
    elif 21<base<24 and w>7.5 and 7.8<h<11.2:
        # Four clock-stage elevations, each with a double louvred arch.
        for u in [x-1.42,x+1.42]:
            yield F.feature(1,u,.69,1.79,7.53,.39)
        for u in [1.12,x,w-1.12]:yield F.feature(16,u,.0,.61,7.15,.42)
        yield F.feature(5,x,.07,w,.35,.68)
        if h>10:yield F.feature(13,x,8.,1.62,1.62,.6)
    elif 13<base<15 and 7.5<w<8.2 and 7.5<h<8.2:
        yield F.feature(15,x,.29,3.66,5.71,.76)
        yield F.feature(5,x,h-.2,w,.34,.46)
    elif base<1.6:
        if 8<w<9 and 13<h<14 and ratio<.55:
            # Crest of the carved entry is lower than the next storey.
            yield F.feature(14,x,.16,5.98,7.65,.42)
            for u in [.45,w-.45]:yield F.feature(16,u,.15,.69,11.67,.46)
            yield F.feature(17,x,11.88,w,1.1,.69)
        elif 3.<w<3.3 and 14.<h<14.7:
            yield F.feature(14,x,.07,2.64,4.57,.35)
            yield F.feature(1,x,7.26,1.35,4.35,.31)
        elif 3.8<w<4.4 and h>15. and ratio>.89:
            yield F.feature(1,x,4.06,1.88,6.53,.37)
            if h>19:
                yield F.feature(15,x,14.18,2.13,5.33,.44)
                yield F.feature(5,x,12.65,w,.33,.32)
        elif 4.65<w<7.2 and 12<h<13 and (ratio>.54 or F.n[0]<-.8 and ratio>.42):
            for u in [x-.94,x+.94]:yield F.feature(1,u,3.7,1.67,5.71,.37)
            yield F.feature(13,x,9.24,1.35,1.35,.48)
            yield F.feature(5,x,3.43,w-.8,.25,.46)


def antoine(F,base,ratio):
    w,h=F.w,F.h
    x=w/2
    if w>30 and 8.5<base<10.:
        for u in F.bays(7,1.6,5.6):
            yield F.feature(15,u,1.29,1.88,3.88,.5)
        yield F.feature(5,x,6.79,w,.41,.42)
    elif w>30 and 1.<base<2. and h<8:
        # The lower side aisles lie between the small projecting chapels.
        for u in np.linspace(.22*w,.86*w,7):yield F.feature(1,u,2.81,1.41,3.34,.38)
        yield F.feature(5,x,5.96,w*.91,.26,.45)
    elif 5.<w<6 and 15.<h<16.2 and ratio>.91:
        for u in [x-.92,x+.92]:yield F.feature(1,u,1.22,1.45,8.29,.43)
        yield F.feature(13,x,11.04,2.89,2.89,.63)
        for u in [.25,w-.25]:yield F.feature(16,u,.18,.51,h-.38,.45)
        yield F.feature(5,x,h-.37,w+.3,.48,.51)
    elif 5.<w<6 and base>21 and 2.<h<3.6:
        for u in [x-1.18,x,x+1.18]:yield F.feature(1,u,.2,.79,h-.57,.35)
    elif 7<w<8 and 13<h<14 and ratio<.62:
        # The sloping flanks have opposite half-height cut-outs.
        u=.74*w if w>7.5 else .26*w
        yield F.feature(15,u,4.02,2.13,6.74,.47)
    elif 3.<w<3.6 and 2.<base<3. and 3.3<h<4.:
        yield F.feature(32,x,.05,w*.93,h,.53)
    elif base<.3 and 10<w<22 and h>15 and ratio>.92:
        # The separate presbytery follows its own floor heights.
        for u in F.bays(round(w/3.38),5.4,13.8):
            for y in [2.28,6.45,10.48]:yield F.feature(0,u,y,1.44,2.59,.36)
        for y in [5.52,13.94]:yield F.feature(5,x,y,w,.29,.45)


def elisabeth(F,base,ratio):
    # The long sides are blank concrete panels, interrupted only by the
    # vertical window at the first sawtooth and the low glazed gallery.
    w,h=F.w,F.h
    if w>36 and 9<h<11:
        pitch=w/14
        for u in np.arange(1,14)*pitch:yield F.feature(6,u,3.8,.047,4.46,.06,18)
        for u in [.65*pitch,13.35*pitch]:
            if F.observed:
                y=round(.53*h/F.step)
                j=round(u/F.step)
                if np.mean(F.gray[y:y+18,j-7:j+7])>103:continue
            yield F.feature(51,u,3.81,1.93,4.33,.24)
        yield F.feature(5,w/2,3.45,w,.28,.43)
    elif 15<w<17 and h>8. and F.n[2]<-.9:
        yield F.feature(51,w/2,.27,w-.32,h-.57,.29)
        for u in (.88,w-.88):yield F.feature(3,u,.15,.4,h-.15,.42)
    elif 7<w<9 and base>2.6 and h>7 and F.n[2]>.93:
        # Projecting cross on the two angled end panels.
        if F.n[0]<0:
            yield F.feature(6,w*.34,.97,.22,4.91,.37,18)
            yield F.feature(6,w*.34,4.17,2.52,.23,.39,18)


def alban(F,base,ratio):
    w,h=F.w,F.h
    if 13<w<15 and 11<h<13 and F.n[0]<-.87:
        yield F.feature(32,w/2,.78,2.94,3.35,.67)
        yield F.feature(13,w/2,5.74,2.73,2.73,.46)
        for u in [w*.2,w*.8]:yield F.feature(1,u,2.24,1.3,3.68,.37)
        yield F.feature(5,w/2,.51,w-.97,.29,.45)
    elif 16<w<19 and 7<h<9:
        for u in F.bays(4,4.,6.1):yield F.feature(1,u,3.73,1.16,2.95,.31)
        yield F.feature(5,w/2,6.97,w,.23,.27)


def chapelle(F,base,ratio):
    w,h=F.w,F.h
    if 4.9<w<7.4 and h+base>18:
        yield F.feature(5,w/2,h-4.3,w+.28,.37,.31)
        for u in [w/2-.62,w/2+.62]:yield F.feature(1,u,h-3.85,.88,2.45,.29)
        for u in [.34,w-.34]:yield F.feature(3,u,max(0.,8.34-base),.42,9.43,.26)
        if base<.1:
            yield F.feature(13,w/2,4.3,2.15,2.15,.42)
            if F.n[2]>.8:yield F.feature(32,w/2,.19,1.92,2.83,.56)
    elif 14<w<23 and 5<h<9:
        for u in F.bays(round(w/2.98),1.6,4.4):
            yield F.feature(1,u,1.52,1.24,3.36,.42)
        yield F.feature(5,w/2,5.36,w,.26,.45)


def lumiere(F,base,ratio):
    # Villa Lumière. Register the series of two-part windows as a group
    # so the ornamental surrounds, sills and balconies stay aligned.
    w,h=F.w,F.h
    if ratio>.89 and w>4. and 4.<h<9. and base<9.:
        # Projecting loggia and the side pavilions have independent
        # storey heights. Their sills continue across the short returns.
        for u in F.bays(round(w/2.5),1.1,h-.8):
            yield F.feature(1,u,h*.24,1.34,h*.6,.42)
        yield F.feature(5,w/2,h-.37,w+.25,.32,.53)
        if base>5:yield F.feature(17,w/2,.27,w,.92,.78)
        return
    if .59<ratio<.71 and w>15 and h>14.:
        # The central return occupies the lower opening. Only the upper
        # window row really belongs to this plane.
        for u in F.bays(5,11.44,14.18):
            yield F.feature(0,u,11.1,1.72,2.52,.47)
            yield F.feature(52,u,13.63,2.13,.77,.44)
        yield F.feature(5,w/2,10.76,w,.32,.56)
        return
    if base>.4 or ratio<.72 or w<5. or h<9.:return
    count=round(w/3.38)
    bays=F.bays(count,3.,min(h-1.,10.))
    for y in [1.32,6.1,10.36,15.92]:
        if y+.37<h:yield F.feature(5,w/2,y,w,.29,.39)
    for u in bays:
        for level,(y,height) in enumerate([(2.05,3.28),(6.83,2.95),(11.17,3.05),(16.52,1.67)]):
            if y+height+.38>h:break
            width=min(1.81,w/count*.54)
            yield F.feature(1 if level in (0,3) else 0,u,y,width,height,.44)
            yield F.feature(5,u,y-.22,width+.74,.27,.54)
            if level==1:yield F.feature(52,u,y+height,width+.55,.84,.42)
            if level==2:yield F.feature(17,u,y-.14,width+.41,.94,.71)
    for u in [.34,w-.34]:yield F.feature(31,u,1.76,.62,h-2.03,.58)
    yield F.feature(5,w/2,h-.37,w+.32,.42,.71)
    if h>16 and w>8:
        for u in [w*.12,w*.88]:yield F.feature(35,u,h-.04,.82,1.43,.46)
    if 11<h<13 and w>8:
        # Paired attic-daylights below the actual roof.
        yield F.feature(17,w/2,h-.15,w,.96,.34)


def mosque(F,base,ratio):
    w,h=F.w,F.h
    if h+base>18:
        # One face continues into a lower wing. Restrict its mouldings
        # and tile inlay to the measured extent of the upper shaft.
        width=min(w,3.83)
        u=width/2 if w>9 else w-width/2
        for y in [h-2.34,h-.67]:yield F.feature(5,u,y,width,.38,.42)
        for x in [u-width*.4,u+width*.4]:yield F.feature(3,x,h-10.87,.28,10.77,.32)
        yield F.feature(1,u,h-9.83,.8,6.46,.29)
    elif 2.45<w<3. and 12.<h<14:
        yield F.feature(1,w/2,2.4,.91,8.35,.28)
        yield F.feature(5,w/2,.88,w,.24,.31)
    elif w>16 and h>8 and ratio>.7:
        for u in F.bays(round(w/4.2),3.7,6.7):
            yield F.feature(1,u,3.94,1.58,2.87,.3)
        yield F.feature(5,w/2,7.23,w,.33,.41)


def dome(v,f,cloud,shifts,shades,planes):
    # A shallow dome was registered as a metal roof, two metres too low.
    # Fit the 2023 concentric contours directly on the old drum vertices.
    bands=np.array([[y,*c,(a+b)*.5] for c,y,a,b,r,e in slices(cloud)
                    if 3.4<a<9 and a/b>.75 and 0<e<.07])
    if len(bands)<7:return
    y0,x,z,r=bands[-1]
    center=np.median(bands[-5:,1:3],axis=0)
    radial=np.linalg.norm(v[:,[0,2]]-center,axis=1)
    target=(radial<r+.43)&(v[:,1]>y0-.23)
    if target[0] or target.sum()<20:return
    inner=cloud.xyz[np.linalg.norm(cloud.xyz[:,[0,2]]-center,axis=1)<2.33,1]
    apex=np.clip(np.percentile(inner,64),bands[0,0]+.31,bands[0,0]+1.7)
    for j in np.flatnonzero(target):
        y=np.interp(radial[j],np.r_[0,bands[:,3]],np.r_[apex,bands[:,0]])
        shifts[j]=np.array([0.,max(y-v[j,1],0.),0.])
    ids=np.flatnonzero(target[f].any(1))
    shades[ids]=11
    dressed(ids,planes,11)


def sacred(ident,v,f,cloud,charts,planes,shades,shifts):
    recipe={1054:blandine,1304:elisabeth,1305:antoine,1298:alban,
            1307:chapelle,1029:lumiere,1236:mosque}.get(ident)
    if recipe is None:return
    if ident==1236:dome(v,f,cloud,shifts,shades,planes)
    tri=v[f]
    for ids,R,area in charts(v,f):
        if abs(R[1,2])>.015 or area<9:continue
        piece=tri[ids]
        w,h,_=np.ptp(piece@R,axis=(0,1))
        if w<2.2 or h<2.54:continue
        F=Elevation(piece,R,cloud)
        detail=list(recipe(F,F.origin[1]-v[:,1].min(),area/(w*h)))
        if not detail:continue
        dressed(ids,planes)
        shades[ids]=10
        yield from detail
