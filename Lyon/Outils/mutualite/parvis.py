"""Massifs bas de la place Antonin-Jutard, dans l'axe du débouché du pont.

Le manège et le mobilier courant sont fournis par le lot mobilier.
Les arbres à tige relèvent du lot arbres. Pas de doublon.
"""
from pierre import *
from reperage import ORIGIN

# Axe et extension des terres végétales estimés à l'orthophoto 2023.
ILES=( # x, y, longueur, largeur, azimut vers l'est depuis le nord, position de l'assise
    (69.12,88.10,7.36,1.81,22.0,1.54),
    (76.86,87.82,5.86,1.90,22.0,-.8),
    (77.90,100.32,5.2,2.25,22.0,1.64),
)
PIERRE_ROSE='beab94'; BETON='cbbbaa'
CHAIR='73604d'; ACIER='5a5d58'

def ilot(scene,sol,centrex,centrey,l,w,angle,cote,rng):
    # x suit la largeur. y suit l'axe nord. z monte.
    a=math.radians(angle)
    u=np.array([math.cos(a),-math.sin(a)])
    v=np.array([math.sin(a),math.cos(a)])
    centre=ORIGIN+[centrex,centrey]
    z=float(sol(centre))+.125
    matériaux={}
    def soup(mat,role='decor'):
        key=(mat,role,'')
        if key not in matériaux:matériaux[key]=Soup(False)
        return matériaux[key]
    def p(x,y,h):return np.array([*(centre+u*x+v*y),z+h])
    def bloc(g,x,y,h,b,t,haut,c):
        pts=[p(x+i*b/2,y+j*t/2,h+k*haut) for i,j,k in [(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0),
                                                         (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
        g.add(np.array(pts).ravel(),BOX_INDICES,c)
    bed=soup('earth');stone=soup('concrete','barrier')
    métal=soup('metal');bois=soup('wood')
    forets=soup('leaf')
    def edge(t):return p(w*.5*math.copysign(abs(math.cos(t))**.45,math.cos(t)),l*.5*math.copysign(abs(math.sin(t))**.45,math.sin(t)),.047)
    for i in range(28):
        a,b=edge(i*math.tau/28),edge((i+1)*math.tau/28)
        bed.add((*p(0,0,.062),*a,*b),(0,1,2),['736140','806c48','655238'][i%3])
        down=np.array([0,0,-.26])
        stone.quad(a+down,b+down,b,a,PIERRE_ROSE)
    for sign in (-1,1):
        # Joues hautes tournées vers les arbustes, puis rampe jusqu'au sol extérieur.
        y0=l/2-.117;y1=y0+1.79
        o=.45
        vertices=[p(x*sign,y*sign,h) for x,y,h in [(-o,y0,-.24),(o,y0,-.24),(o*.7,y1,-.24),(-o*.7,y1,-.24),
                                                   (-o,y0,.957),(o,y0,.957),(o*.7,y1,.344),(-o*.7,y1,.344)]]
        stone.add(np.array(vertices).ravel(),BOX_INDICES,PIERRE_ROSE)
        for i,j in [(0,1),(1,2),(2,3),(3,0)]:
            s=np.array([0,0,.046])
            stone.quad(vertices[i+4],vertices[j+4],vertices[j+4]+s,vertices[i+4]+s,BETON)
        stone.quad(*[q+[0,0,.046] for q in vertices[4:]],BETON)
    # Banc à lattes de deux mètres environ, traverses et deux pieds.
    side=1 if cote>0 else -1
    xx=side*(w*.5+.37);yy=cote*.67
    for i in range(5):bloc(bois,xx+(i-2)*.097,yy,.407,.084,1.97,.049,tone(CHAIR,1.+.037*(i%3)))
    for i in range(3):bloc(bois,xx-side*(.25+i*.017),yy,.524+i*.107,.048,1.97,.09,tone(CHAIR,1.+.037*(i%3)))
    for j in (-1,1):
        y=yy+.711*j
        bloc(métal,xx,y,.328,.553,.053,.081,ACIER)
        bloc(métal,xx,y,-.217,.088,.078,.561,ACIER)
        bloc(métal,xx,y,.008,.412,.101,.023,ACIER)
        tige(métal,p(xx-side*.242,y,.274),p(xx-side*.317,y,.846),.031,ACIER,6)
    # Feuillage bas irrégulier entre les cinq arbres issus du PCRS et du LiDAR.
    n=round(l*1.6)
    for i in range(n):
        xx=rng.uniform(-w*.26,w*.26);yy=-l*.405+(i+.5)*l*.81/n
        h=rng.uniform(.36,1.24);largeur=rng.uniform(.26,.45)
        if centrey<90 and centrex<70:h*=.54
        tige(bois,p(xx,yy,.012),p(xx+.02,yy-.075,h*.86),.022,'4f4130',5)
        for j in range(5):
            phi=math.tau*j/5
            top=p(xx+.23*math.cos(phi),yy+.26*math.sin(phi),h*rng.uniform(.5,1.06))
            tige(bois,p(xx,yy,h*.31),top,.011,'5c4733',4)
            couleur=rng.choice(['576536','354b2a','526031','455533','5e713b','536239'])
            ellipsoide(forets,*top,largeur*.83,largeur*.79,largeur*.931,couleur,8,5,phi)
            for k in range(18):
                r=largeur*rng.uniform(.62,1.16)
                az=rng.uniform(0,math.tau);z1=rng.uniform(-.6,.96)
                l1=math.sqrt(1-z1*z1)
                outward=np.array([math.cos(az)*l1,math.sin(az)*l1,z1])
                across=np.array([-math.sin(az),math.cos(az),.0])*.055
                raised=outward*.096+[.0,.0,.064]
                centre_feuille=top+outward*r
                c=tone(couleur,rng.uniform(.75,1.28))
                pts=[centre_feuille-raised,centre_feuille+across,centre_feuille+raised,centre_feuille-across]
                forets.quad(*pts,c);forets.quad(*pts[::-1],tone(c,.81))
    for key,s in matériaux.items():scene.extend(key,*s.arrays())
    scene.counter['massifs_jutard']+=1
    scene.counter['bancs_jutard']+=1

def parvis(scene,sol):
    rng=np.random.default_rng(69383084)
    for args in ILES:ilot(scene,sol,*args,rng)
