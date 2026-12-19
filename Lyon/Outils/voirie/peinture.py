"""Signalisation horizontale : profils lus sur les vues de la Métropole, puis drapés."""
from passages import *
from projection import Support,PAINT,STAGE,MESH
from shapely import affinity

def bande(axe,l=.11):
    return axe.buffer(l*.5,cap_style='flat',join_style='mitre')

def serie(r,debut,fin,numero,t1,t2,larg,long=3.,releves=None):
    """Série de tirets parallèles avec recalage sur les centres observés."""
    s0=np.linspace(debut,fin,numero)
    t0=np.linspace(t1,t2,numero)
    direction=np.array([1.,(t2-t1)/(fin-debut)]) if fin!=debut else np.array([1.,0])
    direction/=np.linalg.norm(direction)
    result=[]
    if releves is not None:
        st=r.st(releves[:,:2])
        ang=np.degrees(np.arctan2(r.u[1],r.u[0]))
        ok=(np.abs(np.cos(np.deg2rad(ang-releves[:,4])))>.99)&(releves[:,2]>long-.6)&(releves[:,2]<long+.5)&(releves[:,3]<larg+.135)
        st=st[ok]
        lengths=releves[ok,2]
    for s,t in zip(s0,t0):
        pos=np.array([s,t])
        d=long
        if releves is not None and len(st):
            dif=(st-pos)/np.array([.88,.18])
            cost=np.sum(dif*dif,axis=1)
            idx=np.argmin(cost)
            if cost[idx]<1.:
                pos=st[idx]
                d=np.clip(lengths[idx]-.05,long-.2,long+.23)
        result.append(bande(r.ligne(pos-direction*d*.5,pos+direction*d*.5),larg))
    return result

def longitudinal():
    """Décalages t et pas calibrés par les bandes dont la peinture reste visible."""
    c=np.load(CACHE/'candidats.npy') if (CACHE/'candidats.npy').exists() else None
    specs=[
        (BARRE,-226,-154.8,18,-12.97,-11.6,.27),
        (BARRE,-217.8,-163.3,14,-9.53,-8.51,.27),
        (BARRE,-221.9,-154.7,17,-6.61,-5.33,.27),
        (BARRE,-135.8,-81.4,14,-11.14,-10.10,.27),
        (BARRE,-131.6,-77.1,14,-7.79,-6.77,.27),
        (BARRE,-135.8,-77.1,15,-4.87,-3.79,.27),
        (BARRE,-39.95,-31.28,3,6.66,6.68,.27),
        (JUTARD,5.7,28.7,7,-8.28,-8.76,.29),
        (JUTARD,5.9,40.2,10,-6.35,-7.48,.26),
        (JUTARD,4.1,40.0,10,-3.10,-4.30,.11),
        (JUTARD,3.7,41.4,11,3.16,3.60,.26,2.77),
        (JUTARD,2.5,36.8,9,5.94,6.47,.11),
        (JUTARD,5.8,42,10,8.90,9.50,.27),
        (GAMB,-207.5,-181.2,7,2.97,3.02,.11),
        (GAMB,-207.2,-181.5,7,5.95,6.02,.26),
        (GAMB,-209,-183.45,7,-5.01,-4.96,.11),
        (GAMB,-209,-187.4,6,-8.25,-8.26,.27),
        (GAMB,-168.8,-103.35,16,3.06,3.09,.11),
        (GAMB,-168.7,-103.3,16,6.04,6.18,.26),
        (GAMB,-172.2,-103.25,17,-4.95,-4.96,.27),
        (GAMB,-99.3,-29.4,17,-4.96,-4.94,.27),
        (GAMB,-92.5,-30.2,15,3.32,3.27,.11),
        (GAMB,-89.7,-31.8,15,6.12,6.10,.26),
        (GAMB,-9.4,-5.1,2,-4.85,-4.80,.27),
        (GAMB,-9.4,-5.1,2,-.30,-.53,.11),
        (GAMB,8.1,17.3,3,-4.69,-4.55,.27),
        (GAMB,295.4,324.25,8,2.5,2.73,.27),
        (GAMB,360.6,368.9,3,4.12,4.11,.26),
        (GAMB,360.6,369.,3,5.60,5.60,.26),
        (GAMB,377.5,411.6,9,1.05,1.07,.11),
        (GAMB,381.1,402.6,6,4.13,4.12,.27),
        (GAMB,381.3,402.2,6,5.62,5.61,.27),
    ]
    geo=[]
    for spec in specs:geo.extend(serie(*spec,releves=c))
    for rep,segments in [
        (BARRE,[(-70.7,-12.67,-70.7,-1.,.24),(-242.85,-15.75,-242.65,-7.,.24),
                (-134.5,-13.02,-134.5,-8.3,.22),(-151.95,-10.,-151.95,-3.,.20),
                (-10.75,-10.4,-10.75,-1.7,.25),(-10.5,-2.62,0,-2.85,.30),
                (-4.2,.56,0,.54,.27),(-4.05,3.25,0,3.20,.12),(-3.87,6.23,0,6.17,.27)]),
        (JUTARD,[(0,-8.25,2.34,-8.31,.26),(0,-6.05,2.31,-6.18,.27),
                  (0,-.28,22.5,-.4,.28),(0,3.08,.96,3.10,.27),
                  (0,8.81,2.05,8.84,.27),(43.62,-11.54,43.62,-.91,.24)]),
        (GAMB,[(-182.75,-10,-182.75,-2.37,.25),(-210.3,.36,-210.3,7.4,.25),
               (-169.85,.2,-169.85,7.45,.23),(-18.35,.61,-18.35,7,.25),
               (9.5,-10.2,9.5,7.5,.20),(377.55,-4.,377.55,7.3,.25)])
    ]:
        geo.extend(bande(rep.ligne((a,b),(c,d)),l) for a,b,c,d,l in segments)
    # Approche du boulevard, triangle peint avant l'îlot central.
    geo.append(Polygon(JUTARD.xy([(0,-.1),(22.5,.51),(22.5,-.62),(0,-.38)])))
    # Petits chevrons sur l'extrémité du couloir cyclable.
    for s in [-9.3,-7.4,-5.5,-3.6]:
        geo.append(bande(BARRE.ligne((s,6.47),(s+1.6,8.45)),.36))
    return geo

def motif(g,r,s,t,sens=1):
    """Le motif se lit de l'amont. x vers la droite, y dans le sens de circulation."""
    return sh.transform(g,lambda p:r.xy(np.c_[s+sens*p[:,1],t-sens*p[:,0]]))

def pictogrammes():
    def trait(points,w):
        return LineString(points).buffer(w/2,quad_segs=3,join_style='round',cap_style='round')
    B=trait([(-.27,-1),(-.27,1),(.1,1),(.25,.85),(.25,.23),(.10,.05),(-.27,.05),
             (.11,.05),(.27,-.13),(.27,-.83),(.12,-1),(-.27,-1)],.108)
    U=trait([(-.26,1),(-.26,-.77),(-.14,-1),(.14,-1),(.26,-.77),(.26,1)],.108)
    S=trait([(.25,.75),(.16,.99),(-.12,.99),(-.25,.78),(-.25,.30),(.25,-.30),
             (.25,-.76),(.16,-.99),(-.13,-.99),(-.26,-.78)],.108)
    bus=sh.union_all([affinity.translate(B,-.80,0),U,affinity.translate(S,.8,0)])
    fleche=Polygon([(-.085,-1.98),(.085,-1.98),(.085,.44),(.45,.2),
                    (.0,1.98),(-.45,.2),(-.085,.44)])
    tourne=sh.union_all([trait([(0,-2.14),(0,-.52),(.75,.35)],.17),
        Polygon([(.46,.51),(1.34,.74),(.89,-.29),(.74,.32)])])
    velo=sh.union_all([Point(x,-.34).buffer(.198,quad_segs=10).difference(Point(x,-.34).buffer(.145,quad_segs=10)) for x in [-.35,.35]]+
         [trait([(-.35,-.34),(-.15,-.08),(.20,-.08),(.35,-.34)],.05),
          trait([(-.35,-.34),(0,-.34),(.20,-.08),(.14,.02),(.26,.02)],.05),
          trait([(-.15,-.08),(-.05,.17),(.11,.04),(.22,.04)],.082),
          trait([(-.07,.20),(-.23,-.03),(-.02,-.16),(-.11,-.39)],.11),
          Point(.05,.313).buffer(.089,quad_segs=8)])
    velo=affinity.scale(velo,1.17,1.69,origin=(0,0))
    return bus,fleche,tourne,velo

def symboles():
    bus,droit,tourne,velo=pictogrammes()
    ids=[
        (BARRE,-228.1,-11.44,-1,bus),(BARRE,-137.1,-9.60,-1,bus),(BARRE,-76.9,-8.25,-1,bus),
        (BARRE,-73.72,-2.33,-1,droit),(BARRE,-74.26,-5.15,-1,droit),
        (BARRE,-1.95,-1.01,-1,bus),(BARRE,-2.91,7.20,-1,velo),
        (JUTARD,11.44,4.69,-1,bus),(JUTARD,33.09,4.97,-1,bus),
        (JUTARD,25.09,9.96,-1,velo),(JUTARD,14.23,-9.74,1,velo),
        (JUTARD,16.10,-5.24,1,bus),
        (JUTARD,37.85,-2.26,1,droit),(JUTARD,37.58,-5.82,1,droit),
        (JUTARD,32.78,1.45,-1,droit),(JUTARD,17.4,1.40,-1,droit),
        (JUTARD,34.2,7.86,-1,droit),(JUTARD,14.78,7.78,-1,droit),
        (GAMB,-205.1,-3.3,1,droit),(GAMB,-205.1,-6.48,1,droit),
        (GAMB,-188.9,-3.3,1,droit),(GAMB,-188.9,-6.48,1,droit),
        (GAMB,-195.4,1.47,-1,droit),(GAMB,-195.4,4.59,-1,droit),
        (GAMB,-187.15,7.32,-1,bus),(GAMB,-43.05,7.53,-1,bus),
        (GAMB,-35.3,1.66,-1,droit),(GAMB,-35.3,4.63,-1,droit),
        (GAMB,-33.5,-3.28,1,droit),(GAMB,-33.5,-6.79,1,droit),
        (GAMB,-8.3,-7.00,-1,bus),(GAMB,-7.28,-2.74,-1,tourne),
        (GAMB,-7.15,.88,-1,droit),(GAMB,-7.0,4.05,-1,droit),
        (GAMB,365.5,-.51,-1,droit),(GAMB,365.6,2.52,-1,droit),
        (GAMB,364.0,6.70,-1,tourne),(GAMB,381.74,-.47,-1,droit),
        (GAMB,381.74,2.50,-1,droit),(GAMB,402.59,2.50,-1,droit),
        (GAMB,402.59,-.41,-1,droit),
    ]
    geo=[motif(g,r,s,t,sens) for r,s,t,sens,g in ids]
    for x,y,angle in [(-209.3,198.8,73),(-199.8,235.0,73),(-239.9,220.4,-108),
                      (-224.,146.2,66),(-231.,131.,66),(-265.2,141.,-111)]:
        r=local(x,y,angle)
        geo.extend([motif(bus,r,0.,0.),motif(velo,r,2.46,0.)])
    for s,t in [(23.,7.53),(23.,1.45)]:geo.append(motif(velo,JUTARD,s,t,-1))
    # Damier de réinsertion du couloir d'autobus.
    for i in range(6):
        for j in range(5):
            if (i+j)%2==0:
                geo.append(rectangle(GAMB,-189.+i*.65,-9.05+j*.64,.64,.64))
    return geo

def lignes_quais():
    rep=[
        # Chaussées hautes, bandes de séparation du couloir réservé.
        ((-242.25,201.15),(-225.14,256.75),14,.27),
        ((-225.14,256.75),(-214.2,296.5),11,.27),
        ((-211.58,194.44),(-199.36,235.31),11,.27),
        ((-266.68,134.37),(-256.23,160.41),8,.25),
        ((-269.53,125.23),(-280.53,99.55),8,.25),
        ((-224.57,152.),(-244.59,104.),14,.26),
        ((-227.74,152.93),(-246.35,109.54),13,.11),
        ((56.31,87.79),(65.20,108.65),6,.11),
        ((53.63,88.82),(62.46,109.99),6,.10),
        ((70.45,135.88),(75.01,174.),10,.11),
        ((67.18,136.23),(71.75,174.),10,.11),
        ((41.2,48.6),(10.41,-15.99),17,.12),
        ((37.95,49.94),(7.81,-14.55),17,.12)
    ]
    geo=[]
    for a,b,n,width in rep:
        r=Repere(a,b)
        geo.extend(serie(r,0.,np.linalg.norm(np.subtract(a,b)),n,0.,0.,width))
    return geo

def peinture(support,road):
    bandes,zones=passages()
    bord=road.buffer(-.20,quad_segs=2)
    p=sh.intersection(bandes,bord)
    p=sh.union_all(p)
    symboles_poses=symboles()
    reservations=sh.union_all([g.convex_hull.buffer(.09,quad_segs=3) for g in symboles_poses])
    lignes=sh.union_all(longitudinal()+lignes_quais()).difference(reservations)
    lignes=lignes.union(sh.union_all(symboles_poses))
    lignes=lignes.difference(zones.buffer(-.50)).intersection(road.buffer(-.08,quad_segs=2))
    blanc=clean(sh.union_all([p,lignes]),.002,.005)
    support.draper('marquages',polygones(blanc),variation=4.5)
    # Piste transversale observée en juin 2026 sur les vues Panoramax IGN.
    velo=Polygon(JUTARD.xy([(51.13,-13.),(54.35,-13.),(55.16,13.),(51.94,13.)]))
    support.draper('piste-ocre',polygones(velo.intersection(road)),[169,136,102],.006,'asphalt')
    export('marquages.geojson',[(blanc,{'role':'paint'}),(velo.intersection(road),{'role':'cycle'})])
    print('Marquages',len(polygones(blanc)),round(blanc.area,1),'m² hors revêtements colorés')
    return blanc

if __name__=='__main__':
    a=wc('chaussees')
    g=peinture(Support.lire(),a)

