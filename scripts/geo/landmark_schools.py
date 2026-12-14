"""Architectural orders of Lyon's schools, from the 2018 facades and 2023 survey.

Work in the local axes of each measured CityGML component. Many buildings
sit on terraces, so their bases are deep underground. The roof cornice is
a more reliable reference than the shared ground level. Preserve the survey
texture wherever the architectural module cannot confidently be identified.
"""
import numpy as np
import shapely as sh
from landmark_sacred import Elevation
from landmark_civic import dressed


def lights(F,xs,levels,w=1.34,h=2.24,kind=60,gap=0,d=.24):
    for x in xs:
        for y in levels:
            for a in ((-gap,gap) if gap else (0.,)):
                yield F.feature(kind,x+a,y,w,h,d)


def regular(F,count,levels,w=1.34,h=2.24,kind=60,gap=0,d=.24):
    return lights(F,F.bays(count,min(levels),max(levels)+h),levels,w,h,kind,gap,d)


def cross(F,x,base,w,h,d):
    yield F.feature(62,x,base,w,h,d,depth=.68)


def collegiale(F,ratio):
    # Collégiale Saint-Just, rue des Farges. Free-standing pediment, four
    # engaged fluted pilasters, main portal, moulded oval over the door.
    # Reference https://collegialesaintjust.fr/la-facade-et-son-revers/
    w,h=F.w,F.h
    x=w*.5
    if 14.<w<15.2 and 20.<h<22. and F.n[2]<-.8:
        yield F.feature(39,x,.16,w,2.1,.13)
        for u in (1.67,3.35,w-3.54,w-1.86):
            yield F.feature(39,u,2.22,1.44,4.,.48)
            yield F.feature(31,u,6.08,1.13,12.42,.51)
        yield F.feature(32,x-.1,2.11,3.69,6.12,.62)
        yield F.feature(5,x-.1,8.85,5.64,.42,.84)
        yield F.feature(34,x-.08,9.73,2.03,1.83,.41)
        yield F.feature(65,x-.1,11.8,4.52,6.04,.26)
        yield F.feature(40,x,18.42,w+.27,1.12,.68)
        yield F.feature(63,x,19.56,w+.55,2.98,.83,depth=1.64)
        for a in [1.01,w-1.01]:
            yield F.feature(35,a,19.79,1.14,3.43,.67,depth=1.03)
        yield from cross(F,x,22.17,1.57,2.68,.74)
    elif 4.5<w<6.1 and 9.<h<10. and F.n[2]<-.78:
        # The aisle portals are not coplanar with the nave. The eastern
        # aisle is over seven metres farther back in the 2018 volume.
        left=w<5.2
        outer=.39 if left else w-.39
        yield F.feature(31,outer,.28,.59,7.97,.45)
        u=x+.26 if left else x-.27
        yield F.feature(48,u,2.1,1.96,4.38,.63)
        yield F.feature(34,u,6.83,1.14,1.04,.46)
        yield F.feature(5,x,8.17,w,.34,.51)
        yield F.feature(68 if left else 67,x,8.51,w,3.98,.44,depth=1.48)
        yield F.feature(27,outer,8.51,1.12,2.2,.56)
    elif 23.<w<25. and 8.<h<10:
        for u in np.linspace(6.83,w-2.37,4):
            yield F.feature(1,u,1.29,2.32,5.91,.37)
        for u in np.linspace(4.7,w-.33,5):
            yield F.feature(3,u,.33,1.26,h-1.31,.62)
        yield F.feature(5,x,h-.72,w,.42,.56)
    elif 21.<w<22 and 8<h<9:
        for u in np.linspace(2.72,w-2.67,4):
            yield F.feature(1,u,2.78,1.79,4.63,.34)
        yield F.feature(5,x,h-.42,w,.28,.47)
    elif 38.<w<39 and 11.<h<12.:
        for u in [2.77,7.44,12.34]:yield F.feature(1,u,3.14,1.58,4.1,.42)
        for u in [.46,5.04,9.81,14.4]:yield F.feature(3,u,.34,.82,7.78,.53)
    elif 3.<w<4.4 and 14.<h<14.5 and ratio>.89:
        yield F.feature(1,x,5.92,1.46,6.24,.32)
        yield F.feature(5,x,h-.52,w,.3,.35)


def prepa(F,ratio):
    # Chartreux Saint-Just, 8 place de l'Abbé Larue. Paired casements
    # on the plaster wing, taller stepped pavilion and recessed entrance.
    w,h=F.w,F.h
    x=w*.5
    if 22.5<w<23.2 and 18.<h<19.:
        yield F.feature(69,x,0,w,9.56,.067)
        yield F.feature(5,x,9.43,w,.19,.29)
        pairs=np.array([6.56,11.55,16.55,21.46])
        yield from lights(F,pairs,(10.34,13.57,16.33),.75,1.56,60,.71)
        yield from lights(F,pairs[:-1],(6.91,),.91,2.13,64,.78)
        yield F.feature(70,20.69,3.29,3.69,4.03,.63)
        yield F.feature(5,x,h-.28,w,.25,.44)
    elif 8.4<w<8.8 and 20.<h<21. and F.n[2]>.73:
        yield F.feature(69,x,.0,w,9.62,.062)
        yield F.feature(5,x,9.5,w,.2,.29)
        yield from lights(F,[x],(4.44,6.85,10.12,13.52,16.63),.98,1.86,60,.82)
        for u in [x-1.91,x+1.91]:yield F.feature(3,u,9.54,.56,10.72,.35)
        yield F.feature(65,x,18.97,1.43,1.54,.34)
        yield F.feature(63,x,20.39,w+.39,2.18,.52,depth=1.35)
        yield from cross(F,x,22.23,2.03,4.69,.55)
    elif 15.<w<16. and 20.<h<21.:
        yield F.feature(69,x,.0,w,9.58,.057)
        yield F.feature(5,x,9.48,w,.22,.33)
        yield from regular(F,3,(6.93,10.34,13.57,16.33),.78,1.66,60,.72)
        yield F.feature(5,x,h-.34,w,.31,.51)
    elif 20.5<w<21. and 14.8<h<15.2 and ratio>.95:
        xs=F.bays(7,6.7,12.6)
        yield F.feature(39,x,.0,w,2.64,.19)
        yield from lights(F,xs,(6.15,9.55,12.78),1.27,1.87)
        yield from lights(F,np.delete(xs,3),(2.93,),1.33,2.14)
        yield F.feature(48,xs[3],.1,1.91,4.71,.56)
        yield F.feature(34,xs[3],5.03,.86,.81,.41)
        yield F.feature(5,x,h-.24,w,.19,.42)
    elif 17.<w<18. and 10.<h<11.:
        xs=F.bays(5,3.8,9.7)
        yield from lights(F,xs,(3.86,7.41),1.29,2.22)
        yield from lights(F,np.delete(xs,2),(.46,),1.28,2.26)
        yield F.feature(48,xs[2],.01,1.94,3.17,.54)
        yield F.feature(5,x,h-.29,w,.26,.38)
    elif 8.8<w<9.2 and 15.<h<17.:
        yield from lights(F,[x-1.42,x,x+1.42],(4.53,7.85,11.23,14.01),.98,1.73)
        for y in (4.39,7.67,11.1,13.89):yield F.feature(5,x,y,4.59,.18,.37)
    elif 10.5<w<11. and 18.<h<19:
        yield from lights(F,[3.79,8.27],(10.43,13.77,16.56),.88,1.59)
        yield F.feature(5,x,9.79,w,.22,.35)
    elif 20.4<w<20.8 and 14.<h<15:
        yield from lights(F,[8.22,11.84,13.29,19.5],(4.86,8.22,11.61),1.01,1.7)
        yield F.feature(51,12.58,1.13,2.52,2.31,.37)
    elif 17.5<w<18. and 14<h<15:
        xs=w*np.array([.11,.24,.37,.59,.73,.85])
        yield from lights(F,xs,(5.38,8.79,12.14),1.53,1.84,64)
        yield F.feature(6,x,3.7,w,.26,.24,12)


def lycee_just(F,ratio):
    # Former Saint-Irénée seminary. The galleries have coupled arches,
    # different on the city side and the enclosed courtyard.
    # https://patrimoine.auvergnerhonealpes.fr/dossier/IA69004617
    w,h=F.w,F.h
    x=w*.5
    if 39<w<41 and 38<h<39 or 25.<w<30 and 35.<h<37 and ratio>.98:
        n=6 if w>36 else 4
        pitch=w/n
        for u in (np.arange(n)+.5)*pitch:
            yield F.feature(61,u,h-20.24,pitch,5.71,.46)
            yield from lights(F,[u],(h-12.89,h-8.55,h-4.19),1.51,2.97,60,pitch*.23)
        for y in (h-14.33,h-9.16,h-4.71,h-.47):
            yield F.feature(5,x,y,w,.29,.43)
        for a in [0.51,w-.51]:yield F.feature(31,a,h-14.15,.84,13.64,.33)
    elif 24<w<25 and 35<h<39 and F.n[0]<-.7 and ratio>.96:
        for u in np.arange(4)*w*.25+w*.125:
            yield F.feature(43,u,h-20.43,3.63,5.49,.62)
        yield from regular(F,8,(h-12.9,h-8.63,h-4.23),1.57,2.91)
        for y in (h-14.31,h-4.77,h-.52):yield F.feature(5,x,y,w,.38,.48)
    elif 37<w<39 and 26<h<28:
        yield from regular(F,11,(h-9.79,h-6.46,h-3.17),2.41,2.35,64)
        for y in (h-10.23,h-.39):yield F.feature(6,x,y,w,.32,.39,12)

def lazaristes(F,ratio):
    # Fourvière site. The elevated chapel sits one full terrace above
    # the classroom block. The yard is level with the lower arcade.
    w,h=F.w,F.h
    x=w*.5
    if 32.<w<33. and 40.<h<41.:
        pitch=w/7
        for u in (np.arange(7)+.5)*pitch:
            yield F.feature(43,u,h-13.88,2.52,6.9,.54)
            yield F.feature(43,u,h-20.74,3.54,4.76,.59)
            yield F.feature(60,u,h-4.34,1.93,2.48,.29)
        for u in [pitch*i for i in range(1,7)]:
            yield F.feature(3,u,h-17.16,.52,11.44,.68)
        for y in [h-16.05,h-5.67,h-.82]:yield F.feature(5,x,y,w,.35,.48)
    elif 44.<w<47. and 24.<h<26.:
        yield from regular(F,15,(h-13.44,h-9.17,h-4.97),1.46,2.31)
        yield F.feature(5,x,h-.79,w,.47,.48)
    elif 49.<w<51 and 24<h<26 and ratio<.88:
        # The western third is hidden by the staircase tower. Do not
        # project its openings into the set-back street passage below.
        xs=np.linspace(14.31,w-1.84,12)
        yield from lights(F,xs,(h-9.42,h-5.66),1.37,2.27)
        yield from lights(F,xs,(h-2.27,),1.18,1.27)
        yield from lights(F,xs[1:-1],(h-14.65,),2.23,3.53,64)
        yield F.feature(5,xs.mean(),h-10.55,np.ptp(xs)+2.53,.39,.39)
    elif 24.<w<34. and 32.<h<34:
        us=np.linspace(2.18,min(w,29.3)-2.34,8)
        yield from lights(F,us,(h-13.96,h-9.83,h-5.64),1.26,2.16)
        yield F.feature(5,us.mean(),h-10.61,np.ptp(us)+3.62,.24,.35)
    elif 14.8<w<16. and 43.<h<44.:
        yield from regular(F,5,(h-13.39,h-10.15),1.64,1.5)
    elif 11.8<w<12.5 and 21<h<22:
        yield F.feature(32,x,6.53,2.63,5.16,.62)
        yield F.feature(1,x,16.37,1.79,3.54,.34)
        for y in (6.28,14.78,20.93):yield F.feature(5,x,y,w,.29,.45)
        for u in [.47,w-.47]:yield F.feature(31,u,6.43,.88,14.43,.48)
    elif 16.<w<17. and 13.<h<14.5 and F.n[0]>.95:
        xs=np.linspace(2.95,w-2.95,4)
        yield from lights(F,xs,(6.85,10.43),1.38,2.37)
        yield from lights(F,xs[::2],(2.78,),1.33,2.41)
        for u in xs[1::2]:yield F.feature(51,u,1.05,1.38,4.19,.3)
        for y in (5.91,9.87):yield F.feature(5,x,y,w,.21,.35)
    elif 6.3<w<6.7 and 31.<h<32:
        yield from lights(F,[x-1.79,x,x+1.79],(12.02,16.5,20.89,25.9),1.22,2.71)
        yield F.feature(43,x,7.63,2.12,3.88,.56)
    elif 13.<h<13.45 and F.n[0]>.96:
        # The east retaining wall is genuinely blank along the montée.
        # The wall has a stepped crest. Its coping must follow each
        # continuous run rather than the top of its bounding rectangle.
        if w>40:runs=[(0.,39.2,9.52),(39.35,w,h)]
        elif w>13:runs=[(0.,6.38,h),(6.56,w,10.58)]
        else:runs=[(.02,w-.02,h)]
        for a,b,top in runs:
            yield F.feature(75,(a+b)*.5,5.31,b-a,top-5.48,.11)
            yield F.feature(5,(a+b)*.5,top-.18,b-a,.18,.29)
    elif 41.9<w<43. and 21.<h<22.:
        a=np.linspace(5.56,w-1.97,12)
        yield from lights(F,a,(h-12.31,h-8.77),1.34,2.1)
        yield from lights(F,a,(h-6.48,),1.07,1.21)
        yield from lights(F,a,(h-16.61,),2.44,2.27,64)
        for y in [h-13.83,h-6.81]:yield F.feature(5,a.mean(),y,np.ptp(a)+2.81,.26,.4)


def saint_jean(F,ratio):
    # Three-part façade facing the cathedral. Stepped pilaster framing
    # around a piano nobile window above the glazed door, not a church.
    w,h=F.w,F.h
    x=w*.5
    if (22<w<23 or 10.<w<10.5) and 19.<h<21. and F.n[2]<-.9:
        centre=w>20
        xs=F.bays(7 if centre else 3,h-12.9,h-7.9)
        yield F.feature(39,x,.0,w,5.08,.14)
        yield F.feature(5,x,h-1.17,w,.39,.49)
        yield from lights(F,xs,(h-14.16,h-9.66,h-5.13),1.28,2.79)
        for u in xs:
            if centre and u==xs[3]:continue
            yield F.feature(64,u,1.25,1.17,2.69,.32)
        if centre:
            u=xs[3]
            yield F.feature(51,u,.12,2.19,3.88,.41)
            yield F.feature(6,u,4.23,3.56,.52,.71,18)
            for a in [u-1.17,u+1.17]:
                yield F.feature(31,a,5.19,.47,4.58,.44)
            yield F.feature(63,u,9.78,4.14,.91,.59)
            yield F.feature(5,u,9.58,4.3,.24,.68)
            yield F.feature(17,u,5.19,2.77,.84,.62)
            yield F.feature(5,u,5.05,3.48,.26,.79)
    elif 18<w<20 and 19<h<21 and ratio>.95:
        xs=np.linspace(3.21,w-1.86,5)
        yield from lights(F,xs,(h-13.79,h-9.16,h-4.59),1.36,2.59)
        yield from lights(F,xs[1:],(2.12,),1.33,2.36)
        yield F.feature(48,xs[0],.07,3.17,4.46,.56)
        for a in [5.35,h-.49]:yield F.feature(5,x,a,w,.39,.43)
    elif 39.<w<42 and 19<h<21 and ratio>.95:
        xs=F.bays(12,5.9,17.42)
        yield from lights(F,xs,(5.64,10.05,14.61),1.37,2.66)
        yield from lights(F,xs,(1.86,),1.36,1.21,64)
        for y in (4.11,9.26,13.87,h-.65):yield F.feature(5,x,y,w,.21,.33)


def chartreux(F,ratio):
    w,h=F.w,F.h
    x=w*.5
    if 32.<w<34 and 26.<h<28:
        # The paired centre bays are slightly closer than the rest.
        xs=w*np.array([.066,.165,.265,.361,.474,.526,.634,.73,.828,.93])
        front=F.n[0]>0
        if not front:xs=(np.arange(10)+.5)*w/10
        yield from lights(F,xs,(h-11.21,h-7.13,h-3.24),1.24,2.44,1,d=.28)
        for y in [h-12.25,h-8.16,h-4.15,h-.37]:
            yield F.feature(5,x,y,w,.19,.3)
        if front:
            for a in [x-2.66,x+2.66]:
                yield F.feature(31,a,h-17.48,.64,5.27,.56)
                yield F.feature(35,a,h-11.95,.77,1.15,.42)
            yield F.feature(48,x,h-17.63,2.76,4.96,.68)
            yield from lights(F,np.delete(xs,[4,5]),(h-15.58,),1.53,2.97,1,d=.43)
        else:
            yield from lights(F,xs,(h-15.28,),1.32,2.18,1)
    elif 24<h<25 and (41.<w<42. or 27.<w<28) and ratio>.96:
        xs=F.bays(round(w/3.37),h-10.22,h-.69)
        yield from lights(F,xs,(h-6.63,h-2.91),1.27,2.13)
        door=xs[len(xs)//2]
        yield from lights(F,xs[xs!=door],(h-10.64,),1.26,2.14)
        yield F.feature(48,door,h-12.17,2.08,3.69,.58)
        yield F.feature(5,x,h-11.97,w,.32,.43)
    elif 27.<w<27.6 and 15.<h<16 and F.n[0]>.93:
        yield F.feature(75,x,4.8,w,9.27,.1)
        yield F.feature(5,x,13.95,w,.21,.37)
    elif 22.<w<22.5 and 14.<h<15. and F.n[2]<-.9:
        yield F.feature(75,x,3.54,w,10.93,.11)
        yield F.feature(5,x,h-.39,w,.27,.39)
    elif 13.5<w<14.6 and 26.<h<28.:
        yield from regular(F,4,(15.69,19.63,23.57),1.31,2.63,1)
    elif 18.5<w<19.2 and 11.7<h<12.2:
        yield from lights(F,[1.51,5.96,x,12.54,16.74],(.68,4.17,8.06),1.2,1.89)
        for y in [2.83,6.39]:yield F.feature(63,x,y,2.31,.58,.47)
        yield F.feature(5,x,9.84,w,.32,.49)
    elif 15.<w<17 and 14.2<h<15 and F.n[0]>.94:
        xs=np.linspace(3.21,w-3.23,4)
        yield from lights(F,xs,(6.86,11.53),1.34,2.21,1)
        yield from lights(F,xs,(.86,),2.15,3.86,1)
        for y in [5.06,10.23]:yield F.feature(5,x,y,w,.27,.39)
    elif 3.42<w<4.2 and 18.6<h<19.3:
        # The little chapel at the eastern end of the school, behind the
        # courtyard. Twin lancets and a quatrefoil, above a lower pair.
        for u in [x-.62,x+.62]:
            yield F.feature(1,u,1.54,.94,2.56,.31)
            yield F.feature(1,u,8.38,.83,6.72,.31)
        yield F.feature(13,x,15.46,1.44,1.44,.43)
        yield F.feature(5,x,5.16,w,.2,.39)
    elif 22<w<23 and 17.<h<18. and F.n[0]>.97:
        for i in range(4):
            for y in [2.81,10.53]:yield F.feature(66,w*(i+.5)/4,y,w*.23,5.54,.28)
    elif 39.<w<41. and 17.<h<20 and ratio>.96:
        for i in range(10):
            yield F.feature(66,w*(i+.5)/10,h-3.23,w*.091,2.66,.25)
            if 1<i<9:yield F.feature(66,w*(i+.5)/10,h-12.18,w*.091,2.24,.25)


def neyret(F,ratio):
    w,h=F.w,F.h
    x=w*.5
    if 49.<w<51 and 25.<h<26:
        # The forecourt slopes strongly from the outer to the inner wing.
        # All lower bounds measured from the continuous façade cornice.
        yield from lights(F,[4.96,8.52,12.01,15.46],(h-9.48,h-4.82),1.51,2.57)
        xs=np.linspace(19.22,w-1.67,11)
        yield from lights(F,xs,(h-14.71,h-11.04,h-7.31),1.34,2.21)
        yield from lights(F,np.delete(xs,[6,7]),(h-18.67,),1.42,1.92,64)
        yield from lights(F,np.linspace(21.86,w-1.77,25),(h-3.24,),.59,2.11,64)
        yield F.feature(51,xs[6:8].mean(),h-20.27,4.19,4.53,.44)
        yield F.feature(2,xs[6:8].mean(),h-15.58,5.21,.34,1.43)
    elif 69.<w<71 and 19.<h<20:
        yield from regular(F,18,(h-8.64,h-3.27),.69,1.89,60,.59)
        yield F.feature(5,x,h-.34,w,.3,.43)
    elif 66.<w<67 and 18.<h<19:
        for u in np.linspace(3.3,w-3.3,11):
            for y in (h-7.69,h-3.43):yield F.feature(51,u,y,5.63,2.06,.37)
        yield F.feature(6,x,h-8.61,w,.44,.49,12)
    elif 25<w<26 and 27<h<28:
        yield from regular(F,6,(h-10.82,h-7.53,h-4.11),2.14,1.61,64)


def supported(features,piece,F):
    """Test the complete panel against the actual wall boundary.
    Sloping ground lines and half-height returns would
    otherwise put individual panes beyond the silhouette of the shell."""
    local=(piece-F.origin)@F.rot[:,:2]
    region=sh.union_all(sh.polygons(local),grid_size=.003).buffer(.085)
    sh.prepare(region)
    for record in features:
        base,u,v,depth,kind,tint=record
        if kind in (0,1,3,43,48,51,60,61,64,66,70,71,72,75,77,78,79):
            points=np.array([base,base+u,base+u+v,base+v])
            panel=sh.Polygon((points-F.origin)@F.rot[:,:2])
            if not sh.covers(region,panel):continue
        yield record


def schools(ident,v,f,cloud,charts,planes,shades):
    recipes={1401:collegiale,1402:prepa,1278:lycee_just,1403:lazaristes,
             1404:saint_jean,1405:chartreux,1406:neyret}
    recipe=recipes.get(ident)
    if not recipe:return
    tri=v[f]
    for ids,R,area in charts(v,f):
        if abs(R[1,2])>.015 or area<32.:continue
        piece=tri[ids]
        w,h,_=np.ptp(piece@R,axis=(0,1))
        if w<3.42 or h<5.:continue
        ratio=area/(w*h)
        if ratio<.65 and not (ident==1405 and 13.5<w<14.6 and h>26):continue
        F=Elevation(piece,R,cloud)
        detail=list(supported(recipe(F,ratio),piece,F))
        if not detail:continue
        tone=11 if ident==1402 else 10 if ident in (1401,1403,1404) or (ident==1405 and F.h>25.) else 4
        dressed(ids,planes,tone)
        shades[ids]=tone
        yield from detail
