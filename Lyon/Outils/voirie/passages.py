"""Passages piétons d'après les bandes décelées dans l'orthophoto 2023.

Les occultations par les véhicules, arbres et ombres sont complétées d'après le
pas constaté de la série. Coordonnées locales en mètres. Relevés bruts produits
par releve_marquages.py dans le cache, circulations comprises.
"""
from inspection import *
BELLECOUR=Repere((-439.32,248.98),(-650,325))

def local(x,y,angle):
    a=np.deg2rad(angle)
    return Repere([x,y],[x+np.cos(a),y+np.sin(a)])

def rectangle(rep,s,t,long,larg):
    return Polygon(rep.xy([(s+u*long/2,t+v*larg/2) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]))

def passages():
    # Repère, abscisse et décalage de la première bande, nombre, longueur, entraxe, biais en s par m.
    tables=[
        (BELLECOUR,73.56,3.8,9,4.,-1.,-.32),
        (local(-573.84,296.63,159.55),0,-5.2,8,3.10,1.30,0.),
        (BARRE,-236.35,-14.9,10,7.6,1.025,.018),
        (BARRE,-150.2,-13.30,8,3.12,1.30,-.015),
        (BARRE,-141.03,-13.10,9,4.05,1.30,.003),
        (BARRE,-65.5,-11.9,9,4.0,1.30,-.006),
        (local(-243.42,197.13,71.19),0,-2.5,6,4.93,1.,0.),
        (local(-218.20,188.04,69.44),0,-3.5,8,4.09,1.,0.),
        (local(-227.64,157.41,66.48),0,-5.2,9,4.93,1.30,-.033),
        (local(-253.09,167.01,68.20),0,-3.9,6,3.95,1.30,.0),
        (local(-299.38,49.55,68.20),0,-2.20,7,2.50,1.10,0.),
        (local(1.29,-29.81,63.43),0,-2.,8,4.07,1.,0.),
        (JUTARD,48.65,-11.27,22,4.06,1.,.034),
        (local(53.61,82.58,64.44),0,-3.5,8,4.05,1.,0.),
        (local(76.38,116.79,150.98),0,-1.5,4,4.08,1.0,0.),
        (local(69.49,128.92,73.75),0,-4.,9,4.02,1.,0.),
        (local(75.75,195.76,86.82),0,-4.,9,3.95,1.,0.),
        (local(84.75,188.08,159.08),0,-2.,7,4.1,1.,-.32),
        (local(74.98,180.95,86.45),0,-4.,9,4.,1.,0.),
        (GAMB,-217.2,-8.82,17,4.,.97,0.),
        (GAMB,-176.76,-8.79,17,4.,.98,0.),
        (GAMB,-25.6,.77,8,3.8,1.,.02),
        (local(250.92,-12.64,71.10),0,-2.,5,4.05,1.,0.),
        (local(251.02,28.13,97.15),0,-2.,4,4.25,1.,0.),
        (GAMB,1.16,-10.28,19,8.05,1.,-.008),
        (GAMB,334.83,-5.71,13,4.04,.97,-.42),
        (local(566.71,-185.23,68.52),0,-5.,11,4.10,1.,0.),
        (local(565.74,-151.76,99.16),0,-4.,9,2.80,1.,0.),
        (GAMB,372.76,-2.4,9,4.06,1.,0.),
        (GAMB,416.45,-5.13,10,4.29,1.32,0.),
        (local(640.55,-197.21,99.81),0,-2.,5,4.4,1.,0.),
    ]
    bandes=[]
    zones=[]
    for r,s0,t0,n,L,d,biais in tables:
        groupe=[rectangle(r,s0+biais*i*d,t0+d*i,L,.50) for i in range(n)]
        bandes.extend(groupe)
        zones.append(sh.union_all(groupe).convex_hull.buffer(1.0,quad_segs=2))
    return bandes,sh.union_all(zones)

