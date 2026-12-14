"""Surveyed façades of Lyon's sporting and industrial heritage.
Use the real masonry planes for every profile, including the facets of
the circular Palais des Sports and the two courts of the Manufacture.
"""
import numpy as np
from landmark_schools import Elevation, lights, regular, dressed, supported


def bourse(F,ratio):
    w,h=F.w,F.h
    x=w/2
    if 43<w<45 and 25<h<26:
        # The 26.5 × 6.5 m frieze faces rue de Créqui, while the
        # corresponding blind wall faces rue Voltaire.
        # https://patrimoine.auvergnerhonealpes.fr/dossier/IA69001766
        if F.n[0]<0:
            yield F.feature(73,x,2.96,26.5,6.5,.34)
            yield F.feature(5,x,2.74,26.8,.26,.43)
        yield from lights(F,np.linspace(9.63,w-9.63,10),(11.3,15.2,19.1,22.69),1.38,1.98,64)
        for u in [4.96,w-4.96]:
            yield from lights(F,u+np.arange(-1,2)*1.44,np.arange(7)*3.49+1.36,.77,2.68)
            for s in [-1,1]:yield F.feature(3,u+s*2.35,.41,.38,h-.67,.54)
        yield F.feature(5,x,h-.47,w,.43,.79)
    elif 12.<w<13 and 18.<h<19:
        yield from lights(F,np.linspace(1.37,w-1.37,4),(4.33,10.64),2.02,4.36,51,d=.34)
        for u in [1.01,3.8,6.36,8.86,w-1.01]:yield F.feature(66,u,.94,1.97,1.24,.23)
        yield F.feature(5,x,3.17,w,.29,.44)
        yield F.feature(5,x,15.59,w,.31,.51)
    elif 12.<w<13 and 7<h<8:
        for u in np.linspace(1.83,w-1.83,4):yield F.feature(51,u,.18,2.19,5.01,.36)
        for u in np.linspace(.28,w-.28,5):yield F.feature(3,u,.17,.56,6.83,.56)
        yield F.feature(2,x,6.81,w+.38,.37,1.93)
    elif 16.<w<17. and 25<h<26:
        for u in [w*.21,w*.79]:
            yield from lights(F,[u-.68,u+.68],np.arange(6)*3.46+4.9,.84,2.38)
            for a in [u-1.72,u+1.72]:yield F.feature(3,a,2.41,.48,22.35,.36)
    elif 29.<w<31. and h>25:
        yield from regular(F,9,(2.43,5.95,9.41,12.86,16.3,19.76,23.22),1.43,1.89)
        yield F.feature(5,x,5.12,w,.25,.47)


def mairie(F,ratio):
    w,h=F.w,F.h
    x=w/2
    if 13.5<h<14 and ratio>.9 and w>10.:
        n=10 if w>41 else round(w/3.75)
        xs=F.bays(n,3.,12.5)
        yield F.feature(39,x,.32,w,7.14,.2)
        yield from lights(F,xs,(2.72,),1.53,3.2,60,d=.38)
        yield from lights(F,xs,(8.48,),1.71,3.52)
        for u in xs:
            yield F.feature(5,u,6.04,1.92,.17,.44)
            yield F.feature(17,u,8.24,1.92,.81,.41)
        for y in [2.28,7.58,h-.41]:yield F.feature(5,x,y,w,.29,.46)


def manufacture(F,ratio):
    w,h=F.w,F.h
    x=w/2
    if 205<w<206:
        # The eastern wing is a continuous glazed addition on a concrete
        # plinth. The grade climbs by 1.7 m from one end to the other.
        for u in (np.arange(18)+.5)*w/18:
            yield F.feature(71,u,2.26,w/18-.06,9.67,.43)
        yield F.feature(6,x,h-1.84,w,1.44,.43,18)
    elif 36.<w<37 and h>21.:
        for u in np.linspace(3.12,w-3.12,6):
            yield F.feature(71,u,2.17,w/6-.13,h-2.67,.47)
        for y in np.arange(2.6,h,2.43):yield F.feature(6,x,y,w,.23,.69,18)
    elif 43<w<50 and 14.<h<22. and ratio>.88:
        n=12 if w>47 else 11
        top=h-3.26 if h>20 else h
        yield F.feature(76,x,max(1.12,top-13.72),w,min(top-1.12,13.59),.078)
        xs=F.bays(n,top-9.16,top-1.25)
        levels=(top-13.44,top-8.51,top-3.96)
        yield from lights(F,xs,levels,1.95,2.68,72)
        for y in [top-9.81,top-5.12,top-.59]:
            yield F.feature(5,x,y,w,.25,.4)
        yield F.feature(39,x,.01,w,max(1.12,top-13.69),.18)
    elif 18<w<19 and 14.<h<16 and F.n[0]<-.95:
        # Projecting pavilions on cours Albert-Thomas, three larger
        # openings beneath a double row of wide industrial sashes.
        yield F.feature(76,x,1.14,w,h-1.19,.08)
        xs=np.array([.194,.5,.806])*w
        yield from lights(F,xs,(h-7.57,h-3.13),2.87,2.77,72,d=.34)
        yield from lights(F,xs[::2],(h-12.14,),1.94,2.69,72,d=.34)
        yield F.feature(70,x,h-14.11,2.53,4.32,.52)
        yield F.feature(5,x,h-9.14,w,.33,.41)
        for u in [.35,w-.35]:yield F.feature(3,u,1.04,.63,h-1.46,.44)
    elif 5.<w<6 and 14.<h<15. and F.n[0]<-.95:
        for y in [h-7.51,h-2.81]:
            yield F.feature(71,x,y,w-.21,2.61,.3)
        yield F.feature(51,x,.19,w-.29,5.86,.34)
    elif 7.8<w<8.6 and 6.<h<6.4 and F.n[0]<-.95:
        yield from lights(F,[x-1.91,x,x+1.91],(1.43,),1.68,1.94,64)
    elif 48<w<49 and 17<h<18:
        yield from regular(F,12,(h-7.86,h-4.07),1.84,2.53,72)


def sports(F,ratio):
    w,h=F.w,F.h
    x=w/2
    if 3.1<w<8.5 and 14.45<h<16 and ratio>.94:
        yield F.feature(71,x,2.83,w-.08,h-3.12,.35)
        yield F.feature(6,x,h-.29,w,.25,.44,12)
        yield F.feature(51,x,.32,w-.26,2.45,.36)
    elif 3.1<w<9 and 11.<h<12 and ratio>.94:
        yield F.feature(71,x,2.96,w-.12,h-3.47,.36)
        yield F.feature(51,x,.19,w-.58,2.56,.39)
    elif 19<w<35 and 13.<h<14 and ratio>.73:
        for u in np.linspace(5.,w-5.,3):
            yield F.feature(6,u,4.9,min(w/5,4.16),.95,.19,12)
            yield F.feature(6,u-.65,5.84,.93,2.67,.17,12)


def rink(F,ratio):
    # The long low façade has genuine openings for a screened upper
    # gallery. Fit the panes between the measured concrete posts.
    w,h=F.w,F.h
    x=w/2
    if 8.53<h<8.86 and 11<w<26 and F.n[0]<-.8:
        for u in np.arange(3.22,w-2.55,5.96):
            yield F.feature(71,u,6.36,5.63,2.26,.27)
            yield F.feature(51,u,.13,5.41,2.95,.28)
        yield F.feature(66,x,3.46,w-.23,2.38,.22)
    elif 61<w<62 and 9<h<10:
        yield F.feature(71,28.46,4.02,27.28,2.36,.36)
        yield F.feature(74,28.47,6.08,27.31,.53,.42)
        for u in [7.6,15.86,24.13,32.4,40.68]:
            yield F.feature(51,u,.37,7.09,3.27,.39)
        yield F.feature(51,48.38,.28,8.54,5.91,.37)
        yield F.feature(6,48.38,7.45,8.62,.49,.43,12)
    elif 5.3<w<5.8 and 5.6<h<6.2 and F.n[0]>.84:
        yield F.feature(71,x,.05,w-.18,h-.28,.4)
    elif 40.<w<45. and 3.1<h<3.31 and ratio>.91:
        yield F.feature(71,x,.17,w-.12,h-.31,.31)
    elif 3.<w<3.4 and 20.<h<21.:
        yield F.feature(66,x,h-4.49,w-.49,3.91,.32)


def venues(ident,v,f,cloud,charts,planes,shades):
    recipe={1008:bourse,1036:mairie,1041:manufacture,1088:sports,1047:rink}.get(ident)
    if not recipe:return
    tri=v[f]
    for ids,R,area in charts(v,f):
        if abs(R[1,2])>.015 or area<25.:continue
        piece=tri[ids]
        w,h,_=np.ptp(piece@R,axis=(0,1))
        if min(w,h)<3:continue
        if ident==1041 and w<35 and not (R[0,2]<-.95 and w>5. and 6<h<16):continue
        F=Elevation(piece,R,cloud)
        ratio=area/(w*h)
        profiles=recipe(F,ratio)
        if ident!=1047:profiles=supported(profiles,piece,F)
        detail=list(profiles)
        if not detail:continue
        tone=3 if ident==1041 else 9 if ident in (1047,1088) else 10
        dressed(ids,planes,tone)
        shades[ids]=tone
        yield from detail
