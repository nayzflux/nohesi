"""Port ramifié d'un petit troène. Chaque feuille est construite au bout d'un rameau."""
import math
import numpy as np
from geometrie import HAUT, OR, TOUR, axe, couleur, unitaire, interpolation, repere, stade

def ligne(org,dest,ventre,k):
    t=np.linspace(0.,1.,k)[:,None]
    return (1-t)*org+t*dest+4.*t*(1.-t)*ventre

def arbuste(surface):
    n=surface.lod
    r_x=.375
    r_y=.317
    def radial(phi):
        return axe(phi)*np.array([r_x,r_y,1.])
    couronne=np.array([.017,.009,.42])
    for i in range(10):
        rng=np.random.default_rng(5013+i)
        u=rng.uniform
        a=i*OR+u(-.11,.11)
        e=radial(a)
        etage=(i+.3)/10.
        racine=axe(a)*u(.031,.084)-HAUT*.044
        sommet=e*(1.-.85*etage)**.48+HAUT*(.36+.355*etage+u(-.027,.023))
        ventre=-e*u(.03,.31)+axe(a+1.57)*u(-.046,.046)+HAUT*u(.008,.113)
        path=ligne(racine,sommet,ventre,(7,5,3)[n])
        brun=interpolation([79,66,47],[119,101,64],u(.19,.75))
        surface.tige(path,(.0123,.013,.018)[n],(.0027,.0038,.006)[n],brun*.63,brun*1.13,(5,3,1)[n])
        nb=10
        for j in range(nb):
            if n==2 and j not in (0,3,5,7,9):continue
            rg=np.random.default_rng(9153+i*373+j)
            u=rg.uniform
            t=j/(nb-1)
            f=(.21+.76*t)+u(-.027,.022)
            org=stade(path,f)
            phi=a+(-1 if j%2 else 1)*u(.25,.91)*(1.-.46*t)
            if j==nb-1:
                phi=a+u(-.16,.16)
            mid=i/9.
            # Un contour vaguement elliptique et une percée par endroit.
            altitude=.166+.20*mid+(.33+.054*mid)*t+u(-.062,.056)
            if i>=8 and j<3:altitude=.203+.287*t
            env=max(.16,1.-((altitude-.407)/.406)**2)**.44
            longueur=u(.88,1.11)*env
            if (i+j*3)%8==1:longueur*=.72
            cible=radial(phi)*longueur+HAUT*altitude
            if j==nb-1:
                cible=.71*sommet+.29*cible+HAUT*u(.026,.052)
                cible+=radial(a)*.066
            if np.linalg.norm(cible-org)<.075:
                cible+=axe(phi)*.044+HAUT*.047
            pousse=ligne(org,cible,HAUT*u(-.032,.024)+axe(phi+1.57)*u(-.028,.028),(4,3,2)[n])
            surface.tige(pousse,(.0032,.0041,.0065)[n],(.00076,.0017,.0022)[n],
                         brun*.76,interpolation(brun,[114,154,73],.48),(3,1,1)[n])
            nombre=int(u(5.,7.95))
            couleur_branche=interpolation([36,73,42],[95,130,54],u(.08,.81))
            phase=u(0,TOUR)
            directeur=unitaire(cible-org)
            x,y=repere(directeur)
            for k in range(nombre):
                if n==1 and k%3==0 and k!=nombre-1:continue
                if n==2 and k not in (1,nombre//2,nombre-1):continue
                t_feuille=.19+.81*k/(nombre-1)
                centre=stade(pousse,t_feuille)
                for side in (-1,1):
                    rr=np.random.default_rng(4130+i*5003+j*137+2*k+(side>0))
                    rnd=rr.uniform
                    angle=phase+k*math.pi/2+rnd(-.19,.18)
                    direction=(x*math.cos(angle)+y*math.sin(angle))*side
                    port=unitaire(direction*rnd(.72,1.01)+directeur*rnd(.36,.92)+HAUT*rnd(.14,.66))
                    outside=unitaire((centre-couronne)*[1.1,1.1,.71]+HAUT*.125)
                    reference=unitaire(.58*HAUT+.44*outside+direction*.10)
                    # Le débourrement en bout de pousse est plus clair et plus court.
                    ampli=rnd(.89,1.19)*(.84 if k==nombre-1 else 1.)
                    length=.077*ampli*(1.,1.053,1.28)[n]
                    largeur=.035*ampli*(1.,1.39,2.52)[n]
                    tint=couleur_branche*rnd(.81,1.105)
                    tint=interpolation(tint,[134,165,65],(.19+.12*t_feuille) if k>=nombre-2 else .035)
                    tint*=.72+.35*min(1.,np.linalg.norm(centre-couronne)/.386)
                    tint*=.78+.22*min(1.,centre[2]/.62)
                    if rnd(0,1)<.017:tint=interpolation(tint,[175,133,56],.65)
                    if n==0:
                        profil=[(0.,0.,.65),(.33,.86,.92),(.69,1.,1.02),(1.,0.,1.12)]
                    elif n==1:
                        profil=[(0.,.125,.7),(.57,1.,1.),(1.,0.,1.09)]
                    else:
                        profil=[(0.,.62,.76),(1.,.84,1.065)]
                    surface.feuille(centre,port*length,largeur,profil,tint,
                                    arc=length*rnd(.043,.142),pli=.0028*ampli if not n else 0.,
                                    angle=rnd(-.29,.29),courbe=length*rnd(-.057,.059),
                                    reference=reference,lissage=.42+n*.14)

