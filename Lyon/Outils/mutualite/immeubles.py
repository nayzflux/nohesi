"""Détails relevés sur les immeubles de l'angle Jutard et du quai Augagneur."""
from pierre import *
from devantures import porte,seuil
from reperage import ORIGIN,ANG,JETEE
from modenature import bits,palmes
from shapely.geometry import Polygon

def oculus(m,x,y,rx,ry):
    poly=[(x+rx*math.cos(t),y+ry*math.sin(t)) for t in np.linspace(0,math.tau,33)[:-1]]
    shape=Polygon(poly)
    if not m.cut(shape):raise ValueError((x,y))
    m.skirt(poly,.0,-.183,SABLE,'stone','barrier')
    m.panel(shape,-.178,WHITE,'glass','barrier')
    m.scene.counter['vitrages']+=1
    m.scene.counter['oculi_jutard']+=1
    cercle(m,x,y,rx+.092,.098,CALCAIRE,32,.102,'stone',ratio=ry/rx)
    cercle(m,x,y,rx,.011,'3c3d38',32,.047,'metal',ratio=ry/rx)
    for i in range(-2,3):
        h=.151*i;b=rx*math.sqrt(1.-(h/ry)**2)
        m.box(x-b,y+h-.014,-.154,x+b,y+h+.014,-.136,'544f4a','metal')

def rez(m,plan,sol):
    tag=m.w['tag'];h=m.H*(1-plan['rdc']/500)
    xs=np.array(plan['xs'])*m.L/400
    for j,x in enumerate(xs):
        door=tag=='jutard' and j==3
        vert=tag=='jutard_pointe' or (tag=='jutard' and j==6)
        demi=1.006 if door else min(.86,.5*m.L/len(xs)*.76)
        q=max(m.shape.bounds[1]+.027,seuil(x,sol,m.L)-.144)
        l=x-demi;r=x+demi
        y1=h-.41 if not vert else h-2.116
        forme=.925 if door else .0 if vert else .187
        points=contour(l,q,r,y1,forme,n=16)
        if not m.cut(Polygon(points)):raise ValueError((m.w['tag'],j,x))
        m.skirt(points,.002,-.258,tone(CALCAIRE,.82),'stone','barrier')
        monture(m,l,q,r,y1,forme,.107,.0,.108,CALCAIRE,'stone',16)
        if door:
            porte(m,l,q,r,y1,forme,'294050')
            m.relief([(x-.123,y1+.004),(x+.123,y1+.004),(x+.196,y1+.304),(x-.196,y1+.304)],.02,.16,CALCAIRE)
            monture(m,l-.229,q-.031,r+.229,y1+.236,.0,.134,.0,.141,PIERRE)
        else:
            c='63625a' if not vert else '756659'
            base=q+(.336 if vert else .11)
            m.box(l,q,-.26,r,base,-.058,SABLE,'stone','barrier')
            vitre(m,l,base,r,y1,forme,-.193,c,role='barrier',wide=True)
            if vert:
                m.box(l+.016,q+.511,-.127,r-.016,y1-.133,-.082,'a3a99f','paint')
                oculus(m,x,h-1.11,.573,.59)
            else:
                m.box(l+.025,y1-.963,-.127,r-.025,y1-.33,-.073,'5e625f','metal')
                m.box(l-.056,y1-.916,-.092,r+.056,y1-.821,.073,'76736a','metal')
                m.box(l+.075,q+.971,-.105,r-.075,q+1.06,-.074,'afaba1','metal')
                for k in range(5):m.box(l+.048,y1-.895+k*.083,-.093,r-.048,y1-.881+k*.083,-.064,'464a47','metal')
                if tag=='jutard' and j in [4,5]:
                    m.box(l+.043,q+.278,-.107,r-.043,y1-.984,-.06,'afb1a7','paint')
        m.scene.counter['baies_rdc']+=1
    for y in np.arange(.16,h-.18,.335):
        for a,b in bits(m,y,.0,m.L,.138):
            m.box(a,y-.102,-.007,b,y+.209,.037,tone(PIERRE,.978+.012*math.sin(y)))
    for y in [h+.139]:
        m.box(.0,y-.089,.047,m.L,y+.029,.168,PIERRE)
    m.nshops+=3 if tag=='jutard' else 1
    m.scene.counter['groupes_rdc']+=m.nshops

def balcon_pierre(m,p):
    x=m.L*.5
    y=m.H*(1.-p['rows'][3]['b']/500)-.07
    a=x-1.75;b=x+1.75
    m.box(a-.11,y-.284,.0,b+.11,y,.995,CALCAIRE)
    m.box(a-.147,y-.174,.0,b+.147,y+.036,1.039,PIERRE)
    for side in (-1,1):
        cx=x+side*1.521
        m.box(cx-.161,y-.041,.0,cx+.161,y+.836,.985,PIERRE,back=True)
        for k in range(3):m.box(cx-.14,y-.87+.197*k,.0,cx+.14,y-.221,.37+.174*k,CALCAIRE)
    balustres(m,a+.298,b-.298,y+.061,.744,.891,PIERRE)
    m.box(a-.057,y+.746,.746,b+.057,y+.857,1.031,PIERRE,back=True)
    m.scene.counter['balcons']+=1

def detail_superieur(m,p):
    tag=m.w['tag']
    if tag=='jutard':balcon_pierre(m,p)
    for j,q in enumerate(p['xs']):
        x=m.L*q/400
        for i in (2,3):
            y=m.H*(1-p['rows'][i]['t']/500)+.356
            if i==3 and tag=='jutard' and j==3:continue
            palmes(m,x,y,PIERRE,1.21)
    # La salle mansardée est rythmée de consoles sous l'égout.
    y=m.H*(1.-.196)
    for dx in p['xs']:
        x=m.L*dx/400
        for side in (-1,1):
            xx=x+.866*side
            if xx<.05 or xx>m.L-.05:continue
            m.box(xx-.093,y,-.008,xx+.093,y+.27,.221,CALCAIRE)
            m.box(xx-.11,y+.156,-.007,xx+.11,y+.292,.276,PIERRE)

def cheminees(scene,data):
    # Positions estimées à la lecture des ombres de l'orthophotographie 2023.
    stone=Soup(False);tiles=Soup(False)
    def bloc(g,x,y,h,sx,sy,sz,col,theta):
        mat=np.array([[math.cos(theta),math.sin(theta)],[-math.sin(theta),math.cos(theta)]])
        def p(a,b,c):return [*(ORIGIN+[x,y]+np.array([a*sx/2,b*sy/2])@mat),h+c*sz]
        points=[p(a,b,c) for a,b,c in [(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
        g.add(np.array(points).ravel(),BOX_INDICES,col)
    for x,y,z0,z,n,theta in [(92.30,121.55,195.54,199.03,4,-.491),(100.45,121.96,195.45,198.24,3,-.03),
                            (85.69,130.23,195.04,198.19,3,-.05),(85.46,136.39,195.01,198.43,4,-.05),
                            (86.05,143.84,193.52,196.88,3,-.039),(100.1,144.3,193.42,196.99,3,-.08)]:
        w=.27*n+.10
        bloc(stone,x,y,z0,w,.474,z-z0,SABLE,theta)
        bloc(stone,x,y,z-.19,w+.126,.523,.145,PIERRE,theta)
        bloc(stone,x,y,z-.05,w+.11,.532,.091,'807669',theta)
        for j in range(n):
            pos=(j-(n-1)/2)*.27
            xy=ORIGIN+[x+pos*math.cos(theta),y+pos*math.sin(theta)]
            h=z+.34+.097*((n+j)%3)
            tige(tiles,(*xy,z),(*xy,h),.098,'996047',9)
            tige(tiles,(*xy,h-.062),(*xy,h+.017),.112,'b27350',9)
            tige(tiles,(*xy,h+.017),(*xy,h+.023),.082,'483733',9)
        scene.counter['souches']+=1
    for id_ in (ANG,JETEE):
        seen=set()
        for rings in data[id_]['Roof']:
            for a,b in zip(rings[0],rings[0][1:]):
                key=tuple(sorted((tuple(a),tuple(b))))
                if key in seen:continue
                seen.add(key)
                if min(a[2],b[2])<196.95 or max(a[2],b[2])>197.8:continue
                tige(tiles,np.array(a)+[.0,.0,.04],np.array(b)+[.0,.0,.04],.114,'b3785b',7)
    scene.extend(('stone','decor',''),*stone.arrays())
    scene.extend(('roof','decor',''),*tiles.arrays())
