"""Touffes à géométrie explicite, sans carte de transparence."""
import math
import numpy as np
from geometrie import HAUT, OR, TOUR, axe, couleur, unitaire, interpolation, repere

def graminees(surface,haute=False,bordure=False):
    """Nombre de pieds et port général stables, même graine pour les trois LOD."""
    niveau=surface.lod
    rng=np.random.default_rng(54081 if haute else 61709 if bordure else 31227)
    u=rng.uniform
    n=21 if bordure else 26 if haute else 53
    radius=.145 if bordure else .132 if haute else .177
    for i in range(n):
        angle=i*OR+u(-.16,.16)
        r=radius*math.sqrt((i+.5)/n)
        base=axe(angle)*r*np.array([1.,.876,1.])+axe(u(0,TOUR))*u(.002,.011)
        base-=HAUT*(.018 if haute else .011)
        h=(u(.15,.295) if haute else u(.045,.093))*(1.-.19*(r/radius)**2)
        if bordure:h*=.74
        couleur_site=interpolation([47,91,36],[126,147,59],u(.01,.89))
        if haute:couleur_site=interpolation([51,94,58],[127,149,63],u(.02,.85))
        az=u(0,TOUR)
        n_brins=int(rng.integers(6,10)) if haute else int(rng.integers(4,7))
        for j in range(n_brins):
            maturite=j/n_brins
            a=az+j*OR+u(-.27,.27)
            e=axe(a)
            cote=axe(a+math.pi/2)
            ancrage=base+e*u(.001,.006)
            reach=u(.22,.62)+.48*maturite
            h_final=h*u(.86,1.12)*(1-.24*maturite)
            extension=e*reach*h_final
            courant=axe(.71)*u(.035,.18)*h_final
            courbe=cote*u(-.1,.1)*h_final
            degre=u(-.52,.64)
            sec=rng.random()<(.137 if haute else .039)
            maxw=u(.006,.011) if haute else u(.0039,.0067)
            teinte=couleur_site*u(.88,1.11)
            if sec:teinte=interpolation([114,102,52],[194,166,97],u(.32,.92))
            jeune=rng.random()<.30
            if jeune and not sec:teinte=teinte*[1.10,1.09,.98]
            coupe=not haute and rng.random()<.61
            biais=u(-.43,.56)
            arc=u(.02,.11)+maturite*(.195 if haute else .075)
            # Une poignée de pieds complets au centre et des touffes partielles en périphérie.
            if niveau==1 and j not in (0,n_brins-1) and (i+2*j)%5!=1:continue
            if niveau==2 and not (j==n_brins-1 or (j==0 and i%3==0)):continue
            if niveau==2:
                maxw*=5.08 if haute else (4.72 if not bordure else 5.55)
                ts=(0.,.61,1.)
            elif niveau==1:
                maxw*=2.24 if haute else (2.12 if not bordure else 1.87)
                ts=(0.,.42,.78,1.) if haute else (0.,.54,1.)
            else:
                ts=(0.,.23,.52,.78,1.) if haute else (0.,.41,.7,1.)
            rangs=[]
            for t in ts:
                if niveau==2 and t==1.:
                    pointe=True
                else:
                    pointe=not coupe and t==1.
                trace=ancrage+HAUT*(h_final*t+arc*h_final*4*t*(1-t))
                trace+=extension*(.14*t+.86*t*t)+courant*t*t+courbe*t*(1.-t)*4
                # Les normales des rubans se redressent sans gommer la demi-teinte des plis.
                torsion=degre*(2*t-1)
                tangent=cote*math.cos(torsion)+e*math.sin(torsion)
                lueur=.40+.68*(t**.55)+(.205*t**3 if jeune or sec else .065*t**3)
                color=teinte*lueur
                normal=unitaire(HAUT*(.93+.26*t)-e*(.47-.23*t)+cote*biais*.28)
                if pointe:
                    rangs.append([surface.point(trace,color,.5,normal,.69)])
                    continue
                largeur=maxw*(.74+.28*math.sin(3*t)-t*t*(.14 if coupe else .45))
                biseau=HAUT*(biais*maxw*.5 if t==1 else 0.)
                delta=tangent*largeur*.5+biseau
                g=surface.point(trace-delta,color*.975,0.,normal,.67)
                d=surface.point(trace+delta,color*1.022,1.,normal,.67)
                if haute and not niveau and j<3:
                    m=surface.point(trace-e*largeur*.126,color*1.073,.5,normal,.68)
                    rangs.append([g,m,d])
                else:rangs.append([g,d])
            surface.ruban(rangs)
    if haute:
        for i in range(5):
            if niveau==2 and i%2==1:continue
            epis(surface,i)

def epis(surface,i):
    """Épillets groupés sur des rameaux courts, inclinés dans la direction du chaume."""
    rng=np.random.default_rng(6501+i)
    u=rng.uniform
    n=surface.lod
    a=i*OR
    h=(.373,.335,.402,.278,.353)[i]
    e=axe(a+.61)
    o=axe(a)*u(.027,.106)-HAUT*.016
    pts=[o+HAUT*(h*t)+e*(h*(.17*t+.12*t*t))+axe(1.2)*.026*t*t
         for t in np.linspace(0,1,(5,3,2)[n])]
    p=pts[-1]
    d=unitaire(pts[-1]-pts[-2])
    c=interpolation([136,147,69],[205,186,118],u(.15,.79))
    surface.tige(pts,(.00165,.0022,.0038)[n],(.0009,.0014,.0029)[n],
                 couleur(54,73,34),c*.77,(3,1,1)[n])
    long=unitaire(HAUT*.93+d*.25)
    if n==2:
        surface.feuille(p,long*.055,.021,[(0,.15,.68),(.4,1.,.96),(1.,0.,1.22)],c,reference=e+HAUT*.2)
        return
    for j in range(6):
        rng_j=np.random.default_rng(1168+i*7+j)
        v=rng_j.uniform
        if n==1 and j in [1,3]:continue
        pos=p+long*(.0095*j)
        dir_j=axe(a+j*OR)
        pousse=dir_j*(v(.007,.017)*(1-j*.125))+long*v(.016,.023)
        if j==5:pousse=long*.021
        brins=3 if not n else 1
        for k in range(brins):
            biais=axe(j+k*OR)*.004*(k>0)
            amber=c*v(.84,1.15)
            surface.feuille(pos,pousse+biais,(.0049,.0108)[n],
                            [(0,.18,.61),(.67,1.,1.),(1.,0.,1.21)],amber,
                            arc=.0008,reference=dir_j+HAUT*.22)
    surface.tige([p,p+long*.052],.00091,.0006,c*.74,c*.9,1)

def fleurs(surface):
    """Trèfle rampant et marguerites basses. Contraste resserré à mesure que le LOD décroît."""
    graminees(surface,bordure=True)
    niv=surface.lod
    for i in range(12):
        if niv==2 and i%4==3:continue
        rng=np.random.default_rng(4171+i)
        u=rng.uniform
        a=i*OR+.162
        origine=axe(a)*math.sqrt((i+.5)/12.)*.124-HAUT*.013
        longueur=u(.055,.108)
        az=a+u(-1.3,1.3)
        haut=origine+HAUT*longueur+axe(az)*u(.012,.049)
        vert=interpolation([48,85,41],[89,133,61],u(.08,.98))
        surface.tige([origine,haut],(.0012,.0018,.0025)[niv],.001,
                     vert*.50,vert*.79,1)
        for k in range(3):
            phi=k*TOUR/3+az+u(-.21,.21)
            longueur=u(.018,.026)
            spread=axe(phi)*longueur+HAUT*u(.001,.013)
            tint=vert*u(.91,1.12)
            if niv==0:
                profil=[(0.,.13,.66),(.35,.76,.88),(.53,.95,1.26),(.64,1,.95),(.88,.81,.97),(1.,.25,.98)]
            elif niv==1:
                profil=[(0.,.1,.71),(.59,1.,1.07),(1.,.56,.91)]
            else:profil=[(0.,.24,.72),(.65,1.,1.04),(1.,0.,.92)]
            surface.feuille(haut,spread,.019*(1.+niv*.25),profil,tint,arc=.0023,pli=-.0013 if not niv else 0.,
                            reference=unitaire(HAUT+axe(az+1.5)*.24),angle=u(-.18,.18))
    for j in range(5):
        if niv==2 and j==4:continue
        paquerette(surface,j)

def paquerette(surface,j):
    rng=np.random.default_rng(8252+j)
    u=rng.uniform
    niv=surface.lod
    a=j*OR+.28
    r=[.07,.056,.104,.112,.088][j]
    p=axe(a)*r-HAUT*.014
    ht=[.139,.122,.163,.096,.115][j]
    tige=axe(a+.51)*u(.011,.045)+HAUT*ht
    tete=p+tige
    direction=unitaire(HAUT+axe(a+.79)*u(.245,.69))
    x,y=repere(direction)
    pt=[p,p+tige*.46+axe(a+1.5)*.011,tete] if niv<2 else [p,tete]
    surface.tige(pt,(.00118,.00145,.00225)[niv],(.00086,.00123,.0016)[niv],couleur(51,66,34),couleur(108,134,53),3 if not niv else 1)
    for k in range((8,5,4)[niv]):
        phi=a+k*OR
        if niv==2:phi=a+k*1.72
        spread=axe(phi)*u(.037,.062)+HAUT*u(.021,.055)
        vert=interpolation([49,86,35],[96,135,47],u(.26,.82))
        profil=[(0.,.13,.58),(.46,.51,.73),(.77,1.,1.05),(1.,0.,1.)] if not niv else [(0.,.17,.54),(.71,1.,1.),(1.,0.,1.09)]
        surface.feuille(p,spread,(.016,.021,.033)[niv],profil,vert,arc=.012,pli=.0014 if not niv else 0.,angle=.19)
    teinte=couleur(241,236,221)
    if j==4:
        # Bouton à peine ouvert.
        for k in range(6 if niv==0 else 3):
            e=axe(k*2.4)
            surface.feuille(tete,e*.0038+direction*.011,.006,[(0.,.3,.51),(.5,1.,.69),(1.,0.,1.)],
                            couleur(173,162,100),reference=unitaire(e*.84+HAUT*.41),arc=.0027)
        return
    # Ligules décalées en deux rangs. Les sommets de disque suivent l'inclinaison de la tête.
    rng=np.random.default_rng(724+j)
    u=rng.uniform
    rad=u(.0122,.0182)
    per=(19,12,7)[niv]
    for k in range(per):
        phi=a+k*TOUR/per+u(-.035,.035)
        e=x*math.cos(phi)+y*math.sin(phi)
        bout=tete+e*.0022-direction*.00056
        largeur=rad*(.193,.352,.684)[niv]*u(.78,1.1)
        offset=u(-.0021,.00325)-.00084*(k%2)
        taille=e*rad*u(.68,.95)+direction*offset
        tint=interpolation(teinte,couleur(239,185,185),u(0,.35))
        if niv==0:profil=[(0.,.33,.68),(.42,.89,.97),(.85,1.,1.02),(1.,.49,.98)]
        elif niv==1:profil=[(0.,.32,.82),(.78,1.,1.),(1.,0.,1.)]
        else:profil=[(0.,.09,.74),(.99,1.,1.)]
        surface.feuille(bout,taille,largeur,profil,tint,
                        arc=.00144,angle=u(-.38,.38),reference=direction,lissage=.44)
    M=(14,9,6)[niv]
    centre=surface.point(tete+direction*.0036,couleur(243,175,29),.5,direction)
    rings=[]
    for r,z,mul in ([(.66,.00263,1.12),(1.,0.,.79)] if not niv else [(1.,0.,.8)]):
        row=[]
        for k in range(M):
            e=x*math.cos(TOUR*k/M)+y*math.sin(TOUR*k/M)
            p=tete+direction*z+e*.0049*r
            row.append(surface.point(p,couleur(255,172,26)*mul*u(.92,1.07),k/M,direction+e*.27))
        row.append(row[0])
        rings.append(row)
    surface.ruban([[centre],*rings])

