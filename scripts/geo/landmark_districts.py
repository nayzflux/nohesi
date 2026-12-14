"""Compile the old districts' architectural profiles in measured wall frames.

Sites come from landmark_address.py and the Montchat BATI record. Shapes,
storey levels, repeated bays and proportions are read from the 2018 CityGML
elevations and cross-checked against the 2023 survey. Recessed/occluded
opening infill is a stylised reconstruction. No image enters the packet.

Official site references:
https://www.lyon.fr/lieu/moderne-17eme-18eme/eglise-catholique-saint-irenee
https://www.gadagne-lyon.fr/sites/gadagne/files/medias/documents/2020-12/Gadagne_EnsembleRenaissance_FicheRepere.pdf
https://www.lyon.fr/lieu/eglises-catholiques/eglise-catholique-notre-dame-de-bon-secours
"""
import numpy as np
from landmark_sacred import Elevation
from landmark_civic import dressed
from landmark_schools import supported


def irenee(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    if 11<w<12 and 18<h<19 and F.n[0]<-.8:
        # The highest side of the crypt sits several metres below the
        # forecourt. The datum for the entrance is the upper street.
        yield g(63,x,h-1.85,w+.27,2.01,.31)
        # The 2018 oblique stretches the podium. Heights here are the
        # 2023 median section through the middle of the actual staircase.
        yield g(83,x,1.88,7.83,2.44,7.36,depth=2.49)
        yield g(5,x,10.81,w+.31,.42,.49)
        yield g(5,x,4.03,w,.29,.28)
        yield g(65,x,11.69,2.88,2.88,.48)
        yield g(81,x,4.29,3.01,5.86,.56)
        for u in [x-1.77,x+1.77]:yield g(31,u,4.18,.47,5.81,.6)
        for u in [.31,w-.31]:yield g(3,u,4.31,.52,6.51,.23)
    elif 4<w<7 and 11.6<h<12.5 and F.n[0]<-.8:
        yield g(1,x,7.41,1.63,3.51,.37)
        yield from cornices(F,[4.49,h-.33])
    elif 10<w<19 and 8.7<h<9.3 and ratio>.96:
        # The presbytery and church are separate volumes in one record.
        count=round(w/4.44)
        for j,u in enumerate(F.bays(count,5.46,7.99)):
            yield g(79,u,5.89,1.45,1.94,.26)
            if j==0 and 14<w<15:yield g(32,u,1.35,1.29,2.52,.47)
            else:yield g(79,u,2.14,1.51,1.88,.27)
        yield from cornices(F,[h-.37])
    elif 18<w<20 and 11<h<12.5 and ratio>.64:
        for u in F.bays(5,7.46,10.86):yield g(1,u,7.51,1.58,3.8,.33)
        yield g(5,x,11.38,w,.41,.42)
    elif 8<w<9.3 and 17<h<18 and b<.5:
        for u in [x-1.57,x,x+1.57]:yield g(1,u,11.19,1.32,3.23,.33)
        yield g(5,x,16.18,w,.33,.38)


def change(F,b,ratio):
    # The five gates are centred on the upper windows. Two stone
    # timepieces flank the shallow tympanum on place du Change.
    w,h,x=F.w,F.h,F.w*.5
    g=F.feature
    if not (19<w<20 and F.n[0]>.96 and h>17):return
    p=w/5
    for u in np.linspace(p*.5,w-p*.5,5):
        yield g(43,u,.28,2.72,5.65,.57)
        yield g(60,u,10.04,1.64,3.65,.39)
        yield g(5,u,9.78,2.48,.29,.49)
        yield g(5,u,13.86,2.41,.33,.56)
        yield g(34,u,5.48,.74,.92,.6)
    for u in np.linspace(.22,w-.22,6):
        yield g(31,u,8.78,.74,5.83,.56)
        yield g(3,u,.32,.61,6.87,.32)
    for y,thickness in [(0,.25),(6.92,.34),(7.91,.54),(8.64,.26),(14.59,.49),(15.29,.35)]:
        yield g(5,x,y,w+.41,thickness,.65)
    yield g(63,x,15.77,12.46,2.32,.42)
    # Left calendar and right clock.
    # https://patrimoine-lyon.org/secteur_unesco/vieux-lyon/Saint-Jean-2/loge-du-change
    for u in [2.11,w-2.11]:
        yield g(2,u,15.45,3.83,2.35,.27)
        yield g(82 if u<x else 45,u,15.58,2.2,2.2,.53)
        yield g(5,u,17.78,3.99,.28,.47)


def cornices(F,levels,d=.42):
    for y in levels:yield F.feature(5,F.w/2,y,F.w+.18,.29,d)


def montchat(F,b,ratio):
    # The west and east nave elevations have six clerestory bays.
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    if 14<w<15.2 and 9<h<10:
        for u in F.bays(4,4.7,7.91):
            for y in [2.4,6.18]:yield g(64,u,y,1.26,1.94,.27)
        yield from cornices(F,[1.55,8.85])
    elif 31<w<34 and 12<h<13:
        for j,u in enumerate(np.linspace(2.9,w-2.9,6)):
            yield g(1,u,5.51,1.47,4.92,.36)
            if j==4 and F.n[0]<0:
                yield g(48,u,.28,1.59,3.84,.56)
                yield g(63,u,4.15,2.38,.83,.49)
        for u in np.linspace(.42,w-.42,7):
            yield g(3,u,.22,.85,10.36,.71)
            yield g(5,u,9.3,1.16,.22,.79)
        yield from cornices(F,[.73,2.54,10.96,11.86])
    elif 5.<w<6.4 and 27<h+b<28.1:
        for u in [.33,w-.33]:yield g(16,u,h-12.61,.51,12.21,.42)
        for u in [x-.69,x+.69]:yield g(1,u,h-7.33,1.12,4.83,.41)
        yield g(38,x,h-2.61,.83,.83,.58)
        yield g(45,x,h-10.74,1.91,1.91,.54)
        yield from cornices(F,[h-8.32,h-1.22,h-.44],.61)
        if b<1 and F.n[2]<-.88:
            # The right-hand stair turret projects 1.4 m and leaves
            # only the first 70 percent of this plane at the entrance.
            portal=.35*w
            yield g(81,portal,.35,3.54,7.77,.57)
            yield g(27,portal,10.56,1.19,2.72,.59)
            yield g(63,portal,13.71,2.23,1.62,.46)
            for u in [.25,.7*w-.25]:yield g(16,u,.29,.41,14.88,.59)
            yield g(5,portal,8.38,.71*w,.34,.62)
            yield from cornices(F,[15.25],.62)
    elif 3<w<3.3 and 15<h<15.2 and F.n[2]<-.88:
        yield g(1,x,5.91,.73,2.38,.32)
        yield g(1,x,10.47,.72,2.37,.32)
        for u in [.22,w-.22]:yield g(16,u,.53,.42,14.09,.39)
        yield from cornices(F,[.67,4.01,8.42,14.63])
    elif 5<w<6.3 and 14.5<h<16 and F.n[2]<-.83:
        yield g(48,x,.42,2.42,4.55,.47)
        yield g(13,x,6.37,2.94,2.94,.39)


def bon_pasteur(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    if 11<w<12 and 22<h<24 and F.n[2]>.93:
        # The church has no street staircase. Its high doors really do
        # overlook a blank lower storey above rue Neyret.
        yield g(81,x,5.15,7.36,7.74,.61)
        yield g(48,x,.21,2.76,3.19,.47)
        for u in [x-2.48,x+2.48]:yield g(31,u,.22,.85,4.41,.4)
        yield g(18,x,4.41,4.31,.26,.81,depth=.99)
        for u in [x-2.08,x,x+2.08]:
            yield g(1,u,16.79,1.54,4.11,.41)
        for u in [.56,w-.56]:yield g(16,u,4.82,.91,9.17,.54)
        for u in np.linspace(.61,w-.61,13):yield g(3,u,13.59,.41,1.26,.59)
        yield from cornices(F,[4.96,5.43,13.29,14.81,15.44,21.08],.64)
        yield g(63,x,21.46,w+.41,3.01,.26)
    elif 3.8<w<4.2 and 19<h<20 and F.n[2]>.93:
        yield g(81,x,5.17,3.35,6.29,.49)
        for u in [x-.78,x+.78]:yield g(1,u,13.96,1.21,2.88,.44)
        yield from cornices(F,[4.98,12.33,16.96],.55)
        yield g(63,x,17.1,w+.09,1.15,.18)
    elif 2.5<w<3.6 and 22<b<24 and 13<h<14:
        for y in (1.45,7.75):
            yield g(1,x,y,w*.5,4.69,.39)
        for u in [.12,w-.12]:yield g(16,u,.33,.31,h-.41,.27)
        yield from cornices(F,[.17,6.85,h-.63])
    elif 38<w<42 and 16<h<17:
        for u in F.bays(7,10.1,14.4):
            for d in [-.76,.76]:yield g(1,u+d,10.11,1.2,3.37,.35)
        for u in np.linspace(.39,w-.39,8):
            yield g(3,u,.61,.8,14.76,.73)
            yield g(5,u,10.18,1.16,.21,.76)
        yield from cornices(F,[4.71,9.65,14.73,15.74])
    elif 35<w<37 and 18<b<19:
        for u in F.bays(6,.5,3.):yield g(1,u,.24,1.52,2.91,.31)
        yield from cornices(F,[3.32])


def conception(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    Y=12.19-b
    if 25<w<26 and 19<h<21:
        for u in F.bays(4,11.5,15.28):
            for d in [-1.12,0,1.12]:yield g(1,u+d,Y-.89,.91,4.62,.33)
        for u in np.linspace(.65,w-.65,5):
            yield g(3,u,.44,1.11,13.74,1.23)
            yield g(5,u,13.27,1.49,.42,1.26)
        yield from cornices(F,[1.34,6.12,16.96,18.42,19.35])
    elif 5.4<w<7.4 and 19<h+b<25 and ratio>.93:
        for u in [x-1.16,x,x+1.16]:yield g(1,u,Y-.91,.89,4.67,.37)
        yield from cornices(F,[Y-1.21,Y+4.57],.45)
    elif 3.2<w<4.2 and 21<h<24 and F.n[0]<-.96 and ratio>.89:
        for u in [x-.69,x+.69]:yield g(1,u,15.36,.98,2.63,.32)
        if w>3.7 or h>23.4:
            yield g(81,x,.61,2.04,4.83,.51)
        else:
            yield g(27,x,5.78,.95,2.52,.52)
            yield g(5,x,5.53,1.45,.31,.49)
        for u in [.17,w-.17]:yield g(16,u,.41,.33,19.36,.46)
        yield from cornices(F,[14.22,18.43,20.36])
    elif 5.<w<6.6 and 33.5<h+b<34.5:
        for u in [x-.65,x+.65]:yield g(1,u,h-10.56,1.12,6.19,.47)
        for u in [.38,w-.38]:yield g(16,u,h-11.98,.49,10.84,.59)
        yield from cornices(F,[h-11.91,h-2.11,h-.65],.56)
        if F.n[0]<-.95 and b<.6:
            yield g(81,x,.43,5.53,9.12,.64)
            yield g(63,x,11.24,w+.55,2.72,.49)
            yield g(13,x,15.51,3.58,3.58,.42)
            for u in [.34,w-.34]:yield g(3,u,.24,.64,20.06,.59)
            yield from cornices(F,[2.61,8.94,14.73,20.49],.56)


def temple(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    if 3.9<w<4.6 and 15<h<17 and F.n[0]<-.96:
        yield F.feature(1,x,4.33,1.44,4.22,.42)
        yield F.feature(65,x,10.14,1.61,1.61,.31)
        yield from cornices(F,[1.09,h-.63])
    if not (14<w<15 and F.n[0]<-.95 and h>23):return
    g=F.feature
    yield g(48,x,.47,4.17,6.86,.57)
    yield g(63,x,7.45,7.58,2.26,.53)
    for u in [.61,2.73,w-2.73,w-.61]:yield g(31,u,.22,.67,10.04,.62)
    for u in [2.8,w-2.8]:yield g(1,u,11.26,1.64,4.58,.41)
    yield g(1,x,11.36,3.95,6.11,.37)
    for u in [1.31,4.46,w-4.46,w-1.31]:yield g(46,u,11.03,.59,3.69,.55)
    yield from cornices(F,[.33,10.21,10.86,18.47],.58)
    yield g(63,x,19.55,w+.31,4.66,.35)


def pothin(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    if 22<w<23 and 1<b<2 and 12<h<13:
        # Deep shadow behind the portico.
        for u in [x-7.31,x+7.31]:
            yield g(32,u,.04,2.38,4.76,.46)
            yield g(60,u,7.36,2.35,3.54,.41)
        yield g(32,x,.04,4.31,7.39,.51)
        yield g(63,x,7.59,5.63,1.58,.44)
        for u in [.64,6.53,w-6.53,w-.64]:yield g(31,u,.04,.94,h-.18,.35)
        yield from cornices(F,[.06,5.89,11.86])
    elif 22<w<23 and b>14:
        yield g(84,x,.44-b,w-.17,1.07,1.48,depth=.53)
        yield g(63,x,h-3.99,w+.54,4.03,.31)
        yield from cornices(F,[.08,.67,1.77],.54)
    elif 39<w<43 and 16<h<17 and ratio<.9:
        gap=8.35
        # The first two bays are open on both sides of the portico.
        side=1 if F.n[2]>0 else -1
        z=lambda u:u if side>0 else w-u
        for u in np.linspace(gap+3.99,w-3.97,5):
            yield g(1,z(u),5.41,1.59,3.96,.29)
        for u in [gap+.82,w-.69]:yield g(31,z(u),1.53,1.02,12.41,.4)
        yield g(5,z(x+gap/2),1.35,w-gap,.26,.29)
        yield from cornices(F,[14.32,15.77])
    elif 12.9<w<14 and 18<h<19:
        yield g(63,x,15.97,w+.49,h-15.91,.37)
        for u in [.78,w-.78]:yield g(31,u,1.36,.98,13.09,.32)
        yield from cornices(F,[1.26,14.68,15.61])
    elif 12<w<12.5 and 16<h<17:
        yield g(1,x,5.48,1.66,4.31,.33)
        yield g(38,x,12.34,1.84,1.84,.39)
        for u in [.61,w-.61]:yield g(31,u,1.3,1.03,13.07,.42)
        yield from cornices(F,[1.27,14.57,15.76])
    elif 6<w<9 and 33<h<34:
        for u in [x-.24*w,x,x+.24*w]:yield g(1,u,h-6.18,w*.19,4.91,.37)
        yield g(1,x,h-16.56,1.61,4.19,.41)
        for u in [.45,w-.45]:yield g(31,u,h-17.08,.81,15.99,.43)
        yield from cornices(F,[h-17.41,h-8.76,h-7.24,h-.7],.52)


def sales(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    if 22<w<24 and 19<h<21:
        for u in [.89,6.11,w-6.11,w-.89]:yield g(31,u,.81,1.21,15.34,.69)
        for u in [3.51,w-3.51]:yield g(1,u,6.31,1.63,5.03,.39)
        yield g(32,x,.42,4.47,7.08,.69)
        yield g(63,x,8.16,7.13,1.94,.61)
        yield g(63,x,17.92,14.,2.46,.42)
        yield from cornices(F,[1.22,12.71,15.71,17.08],.61)
    elif 26<w<28 and 17<h<18:
        for u in F.bays(7,11.19,14.78):
            yield g(1,u,10.91,1.62,3.14,.36)
        for u in [.57,w-.57]:yield g(31,u,.39,.87,15.75,.41)
        yield from cornices(F,[10.43,15.96,17.23])
    elif 14<w<15 and 16<h<17 and F.n[0]<-.87:
        for u in F.bays(5,9.,15.4):
            for y in [8.36,12.41]:yield g(60,u,y,1.41,2.39,.25)
        for u in F.bays(4,2.,5.34):yield g(1,u,2.44,1.53,3.54,.36)
        yield from cornices(F,[6.68,11.44,h-.51])
    elif 4.3<w<8.5 and 28<h<29:
        for u in np.linspace(.21*w,.79*w,3):yield g(1,u,h-4.52,w*.21,3.41,.34)
        yield g(1,x,h-9.17,1.36,2.62,.39)
        yield from cornices(F,[h-10.32,h-5.31,h-.29])


def augustin(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    if 10.9<w<11.4 and 20<h<21 and F.n[0]>.93:
        yield g(48,x,.93,2.58,4.76,.62)
        yield g(63,x,5.92,4.33,1.53,.61)
        for u in [x-1.66,x,x+1.66]:yield g(1,u,10.93,1.19,3.14,.38)
        for u in [.53,2.26,w-2.26,w-.53]:yield g(31,u,.63,.66,10.19,.51)
        yield g(4,x,4.02,6.4,8.33,.56)
        yield from cornices(F,[.24,10.41,16.91])
        yield g(63,x,17.17,w+.48,3.52,.32)
    elif (28<w<31 and 8<h<10 or 9.2<w<12 and 15<h<17 and ratio>.63):
        for u in F.bays(round(w/4.15),h-4.55,h-1.55):yield g(1,u,h-4.47,.9,2.96,.33)
        yield g(80,x,h-1.17,w,.72,.15)
        yield from cornices(F,[h-.54])
    elif 10<w<12 and 25<b+h<26.2 and ratio>.78:
        yield g(80,x,h-2.06,w,1.37,.13)
        for u in np.linspace(x-2.17,x+2.17,4):yield g(1,u,h-4.12,.91,2.96,.34)
        yield from cornices(F,[h-5.08,h-.46])
    elif 4<w<5 and 10<h<12 and F.n[0]>.93:
        yield g(1,x,5.01,1.01,2.86,.34)
        yield from cornices(F,[1.,9.26])


def polycarpe(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    if 20<w<21 and 24<h<25 and F.n[2]>.93:
        # The face is split between three near-coplanar polygon fans.
        for u in [2.41,4.89,w-4.89,w-2.41]:
            yield g(31,u,.85,1.42,19.74,.81)
        yield g(32,x,.91,4.47,7.58,.81)
        for u in [x-2.62,x+2.62]:yield g(31,u,.8,.73,7.83,.74)
        yield g(63,x,8.93,7.67,1.94,.64)
        yield g(1,x,15.41,3.13,4.76,.52)
        yield g(45,x,15.88,2.56,2.56,.84)
        for u in [x-6.62,x+6.62]:
            yield g(27,u,10.82,1.13,3.16,.69)
            yield g(5,u,10.45,1.82,.38,.76)
        yield g(5,x,14.4,5.46,.48,.73)
        yield g(34,x,11.45,2.43,2.74,.74)
        yield from cornices(F,[1.29,20.56,21.08],.91)
        yield g(63,x,21.69,w+.58,3.21,.86)
    elif 12<w<13 and 33<h<35 and F.n[2]<-.95:
        for u in F.bays(4,17.8,29.3):
            for y in [13.9,18.42,23.38,28.27]:yield g(1,u,y,1.38,2.83,.34)
        yield from cornices(F,[17.57,27.54,32.79])


def vincent(F,b,ratio):
    w,h,x=F.w,F.h,F.w/2
    g=F.feature
    if 8<w<9 and 14<h<15 and F.n[0]<-.66 and F.n[2]>.64:
        # Projecting, slightly angled front onto quai Saint-Vincent.
        yield g(81,x,.52,4.23,7.44,.68)
        yield g(4,x,1.08,5.51,4.76,.81)
        for u in [.62,w-.62]:
            yield g(31,u,.43,.98,9.61,.71)
            yield g(27,u,10.36,1.05,2.52,.62)
        yield g(65,x,10.1,2.23,2.23,.56)
        yield from cornices(F,[.42,9.08,9.98,13.23],.78)
        yield g(63,x,13.63,w+.46,2.06,.36)
    elif 11<w<12 and 22<h<23 and F.n[0]<-.82:
        yield g(65,x,16.3,3.15,3.15,.42)
        yield g(63,x,h-1.68,w+.62,2.06,.36)
        yield from cornices(F,[15.51,20.36])
    elif 10<w<10.5 and 22<h<23 and F.n[2]>.85:
        for u in F.bays(3,14.61,21.2):
            for dx in [-.48,.48]:
                yield g(60,u+dx,19.65,.72,1.23,.31)
                yield g(60,u+dx,14.88,.72,2.71,.31)
        yield from cornices(F,[18.48,21.43])
    elif 6.3<w<7.6 and 37<h:
        yield g(1,x,h-7.99,2.74,5.89,.43)
        for u in [.54,w-.54]:yield g(31,u,h-8.91,.73,7.91,.51)
        yield from cornices(F,[h-9.38,h-8.97,h-1.65,h-.59])
    elif 17<w<19 and 15<b<16:
        for u in F.bays(4,.21,h-.75):yield g(1,u,.62,1.85,h-2.27,.41)
        yield from cornices(F,[h-.56])


def courtyard(F,count,levels,door=None):
    """Tall stone-cross windows and short attic openings."""
    w=F.w
    g=F.feature
    span=min(1.69,w/count*.66)
    centers=F.bays(count,levels[0],levels[-1])
    for j,u in enumerate(centers):
        must_fit=min(2.29,w/count*.73)*.5+.32 if door==j else span*.5+.14
        u=np.clip(u,must_fit,w-must_fit)
        for k,y in enumerate(levels):
            if y+1.26>F.h or y>16.5 and u<6.8 and w>16:continue
            yield g(79,u,y,span,min(F.h-y-.57,1.36 if k==len(levels)-1 else 2.45),.23)
        if door==j:
            yield g(48,u,.28,min(2.29,w/count*.73),3.62,.39)
        elif door is not None:
            yield g(79,u,1.26,span,1.91,.25)
    yield from cornices(F,[y-.27 for y in levels if y+1.26<F.h and y<=16.5],.19)


def gadagne(F,b,ratio):
    w,h=F.w,F.h
    if ratio<.88 or F.n[0]<.95 or h<16:return
    if 13<w<15 and h<18:
        yield from courtyard(F,5,[4.71,8.48,12.41,15.46],1)
    elif 5<w<6.9 and 16<h<19:
        yield from courtyard(F,2,[4.88,8.74,12.61,15.57],0)
    elif 3.5<w<4.2 and h>23:
        yield from courtyard(F,1,[4.69,8.82,12.82,16.87,20.41],0)
    elif 9<w<11.1 and h>21.:
        for u in F.bays(3,5.,14.1):
            for y in [.42,4.73,9.32]:yield F.feature(77 if y<1 else 78,u,y,2.93,3.58,.57)
        for y in (14.33,18.3):
            for u in F.bays(3,14.4,19.1):yield F.feature(79,u,y,1.7,2.47,.24)


def avocats(F,b,ratio):
    # Three levels and four bays, including the outermost one partly
    # occluded by the perpendicular house in the aerial photography.
    w,h=F.w,F.h
    g=F.feature
    if 13.4<w<14.2 and 18<h<18.6 and F.n[2]>.84:
        pitch=w/4
        for u in (.5+np.arange(4))*pitch:
            for y,height in [(.21,3.91),(4.33,3.73),(8.64,3.61)]:
                yield g(77 if y<1 else 78,u,y,pitch-.31,height,.59)
            yield g(79,u,14.36,1.18,1.39,.24)
        yield from cornices(F,[4.22,8.44,12.69,17.58],.29)
    elif 3.8<w<7. and 16<h<18.4 and ratio>.94 and (F.n[0]>.82 or F.n[0]<-.83):
        # Narrow returns framing the projecting galleries.
        for u in F.bays(2 if w>4.49 else 1,4.83,13.4):
            for y in [4.67,8.36,12.44,15.88]:
                if y+1.79<h:yield g(79,u,y,1.34,1.64,.24)
    elif 7<w<8.5 and 15<h<17 and F.n[0]>.92:
        yield from courtyard(F,3,[4.51,8.87,12.88],1)
    elif 12.5<w<13.2 and 18<h<19 and F.n[2]>.85:
        yield from courtyard(F,4,[4.38,8.84,12.67,15.11],2)


def imprimerie(F,b,ratio):
    # Two distinct elevations toward rue de la Poulaillerie and
    # the courtyard. The turret has its own staggered stair lighting.
    w,h=F.w,F.h
    if 15.8<w<17 and h>19 and F.n[0]>.91:
        yield from courtyard(F,5,[4.56,8.67,12.77,16.98],2)
    elif 20.5<w<22 and F.n[2]>.94:
        yield from courtyard(F,7,[4.55,8.65,12.92],1)
    elif 4<w<5 and 26<h<27 and ratio>.89:
        for y in np.arange(3.43,24.,3.75):yield F.feature(79,w/2,y,1.38,1.89,.25)
    elif 8<w<9 and ratio>.92:
        yield from courtyard(F,3,[4.32,8.15,12.22],0)


def irenee_tower(v,f,cloud,charts,planes,shades):
    # The near-square tower is split among nine coplanar and nearly
    # coplanar charts. Use its eave ring to span the cuts with one arcade
    # on each side. Each reveal must reach both ends of a skewed panel.
    apex=v[np.argmax(v[:,1])]
    eave=v[v[:,1]<apex[1]-.1,1].max()
    ring=v[np.abs(v[:,1]-eave)<.02]
    edge=ring[:,[0,2]]-apex[[0,2]]
    angle=np.angle(np.mean((edge[:,0]+1j*edge[:,1])**4))/4+np.pi/4
    up=np.array([0.,1.,0.])
    for yaw in angle+np.arange(4)*np.pi/2:
        n=np.array([np.cos(yaw),0.,np.sin(yaw)])
        u=np.cross(up,n)
        depth=(ring-apex)@n
        wall=ring[depth>depth.max()-1.09]
        span=(wall-apex)@u
        left,right=span.min(),span.max()
        if right-left<6.:raise ValueError('Saint-Irénée eave not recovered')
        width=right-left
        origin=apex+n*np.max(depth)+u*left+up*(eave-apex[1])
        def model(kind,x,y,w,h,d):
            return origin+u*(x-w*.5)+up*y+n*d,u*w,up*h,d+.83,kind,6
        for y in [-15.89,-8.33,-1.13,-.51]:
            yield model(5,width*.5,y,width+.23,.38,.32)
        for x in [.65,width-.65]:yield model(31,x,-15.47,.71,14.24,.32)
        for x in np.linspace(.29*width,.71*width,3):
            yield model(1,x,-7.36,1.52,4.35,.31)
        yield model(1,width*.5,-14.03,1.81,3.8,.29)
    selected=np.flatnonzero(v[f][:,:,1].max(1)>eave-.07)
    dressed(selected,planes)
    shades[selected]=10


def finial(v,cloud):
    # Use the height and azimuth of the actual high returns. The iron
    # lattice and the arms of the stone cross are deliberately simplified.
    apex=v[np.argmax(v[:,1])]
    q=cloud.xyz-apex
    keep=(q[:,1]>.11)&(np.hypot(q[:,0],q[:,2])<2.74)
    if keep.sum()<6:return
    rise=np.percentile(q[keep,1],99.7)
    if rise<.78:return
    points=q[keep][:,[0,2]]
    axis=np.linalg.svd(points-points.mean(0),full_matrices=False)[2][0]
    width=np.clip(np.ptp(points@axis),.42*rise,.72*rise)
    u=width*np.array([axis[0],0.,axis[1]])
    yield apex-.5*u-[0.,.39,0.],u,np.array([0.,rise+.36,0.]),.39,62,6


def cupola(ident,v,f,cloud):
    # The octagonal drum appears almost circular in aerial data. Align
    # its windows with the old facets, then dress the outside of the
    # fitted 2023 contour. Retain the surveyed lower roof connection.
    from landmark_crowns import detect,intercept
    for cap in detect(cloud):
        box,_,levels=intercept(cap,cloud,v[f])
        if box or len(levels)<3:continue
        y,r,_=levels[0]
        if ident==1416:
            bottom,height,width,pitch=y+1.15,4.76,1.9,8
        else:
            bottom,height,width,pitch=y+.45,4.68,1.97,8
        if not (4.8<r<8.5):continue
        vectors=v[:,[0,2]]-cap.center
        dist=np.linalg.norm(vectors,axis=1)
        nearby=(v[:,1]>y-1.6)&(dist>.71*r)&(dist<1.17*r)
        if nearby.sum()<6:continue
        dirs=np.angle(vectors[nearby,0]+vectors[nearby,1]*1j)
        phase=np.angle(np.exp(1j*dirs*pitch).mean())/pitch+np.pi/pitch
        for a in phase+np.arange(pitch)*(np.pi*2/pitch):
            u=np.array([np.sin(a),0.,-np.cos(a)])
            n=np.array([np.cos(a),0.,np.sin(a)])
            o=np.array([cap.center[0],bottom,cap.center[1]])+n*(r+.18)
            yield o-u*width*.5,u*width,np.array([0.,height,0.]),1.24,1,6
            for sign in (-1,1):
                yield o+u*(sign*width*.73-.21),u*.42,np.array([0.,height+.51,0.]),1.36,16,6


def districts(ident,v,f,cloud,charts,planes,shades):
    recipe={1411:irenee,1412:gadagne,1413:montchat,1414:vincent,1415:bon_pasteur,
            1416:sales,1417:change,1418:pothin,1419:conception,1420:temple,
            1421:augustin,1422:avocats,1423:imprimerie,1424:polycarpe}.get(ident)
    if not recipe:return
    if ident in (1414,1416):yield from cupola(ident,v,f,cloud)
    if ident==1411:yield from irenee_tower(v,f,cloud,charts,planes,shades)
    if ident in (1411,1413,1415):yield from finial(v,cloud)
    if ident==1418:
        # Source rings built by open_portico, including the two returns.
        for bottom,top in v[-128:].reshape(8,2,8,3):
            a,c=bottom.mean(0),top.mean(0)
            r=np.mean(np.linalg.norm(bottom-a,axis=1))
            yield a,np.array([r,0.,0.]),c-a,.13,7,6
    tri=v[f]
    for ids,R,area in charts(v,f):
        if abs(R[1,2])>.015 or area<9:continue
        piece=tri[ids]
        w,h,_=np.ptp(piece@R,axis=(0,1))
        if w<2.2 or h<2.54:continue
        F=Elevation(piece,R,cloud)
        b=F.origin[1]-v[:,1].min()
        detail=list(recipe(F,b,area/(w*h)))
        if ident in (1412,1421,1422) or (ident==1411 and h<10):
            detail=list(supported(detail,piece,F))
        if not detail:continue
        shade=10
        if ident in (1412,1423):shade=3
        if ident==1422:shade=34
        if ident==1411 and 8.7<h<9.3 and 10<w<19:shade=4
        if ident==1418 and 22<w<23 and 1<b<2:shade=2
        dressed(ids,planes,shade)
        shades[ids]=shade
        yield from detail


def check_openings(ident,v,f,profiles):
    """Reject windows and portals which overhang the actual masonry.

    Check *packed* centimetre coordinates against projected triangle
    unions. Sampling corners would miss a cut in the middle. Allow 8.5 cm
    for the decimetre source and exclude only the 12 cm stone surround.
    Belfry clocks and the separately generated cupola drum have their own
    supports outside the inherited CityGML shell.
    """
    import shapely as sh
    checked=0
    for packet in profiles:
        depth,kind=packet[18]/100,packet[19]
        if kind not in (0,1,13,14,32,38,43,48,60,65,77,78,79,81):continue
        if kind==1 and depth>1 and ident in (1414,1416):continue
        origin,u,y=np.frombuffer(packet,'<i2',9).reshape(3,3)/100
        origin+=v[0]
        w,h=np.linalg.norm(u),np.linalg.norm(y)
        if min(w,h)<.25:raise ValueError(f'Undersized aperture {ident}/{kind}')
        n=np.cross(u,y)
        frame=np.array([u/w,y/h,n/np.linalg.norm(n)]).T
        local=((v-origin)@frame)[f]
        lo,hi=local.min(1),local.max(1)
        # Exclude returns that reach far behind the wall plane.
        near=np.all(lo<=(w,h,.09),axis=1)&np.all(hi>=(0.,0.,-depth-.15),axis=1)
        near&=(hi[:,2]<.22)&(lo[:,2]>-depth-.28)
        facets=sh.polygons(local[near,:,:2])
        shell=sh.union_all(facets,grid_size=.003).buffer(.085)
        panel=sh.box(.12,.12,w-.12,h-.12)
        if not shell.covers(panel):
            raise ValueError(f'Unsupported aperture {ident}/{kind} at {origin}')
        checked+=1
    return checked
