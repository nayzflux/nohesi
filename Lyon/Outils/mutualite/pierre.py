"""Appareils, menuiseries extérieures et ornements du Palais de la Mutualité."""
import math
import numpy as np
from shapely.geometry import Polygon
from menuiseries import contour,profil as monture,vitre,cercle,rambarde
from maillage import WHITE,tone,Soup,BOX_INDICES

CALCAIRE='d8ccb8'; PIERRE='e5dbc9'; CREUX='b8ab99'; SABLE='cbbda7'
LAITON='ac8450'; FER='393b39'; GRIS='90989a'; ARDOISE='515f65'
ZINC='6c807e'; BLANC='ebe2d5'; FEN='a39076'; VERT='376264'
MARBRE='f0e2c7'; BRONZE='685131'

def tige(s,a,b,r,c,facettes=7):
    """Tronçon cylindrique plein entre deux points de l'espace de travail."""
    a=np.asarray(a,dtype='d');b=np.asarray(b,dtype='d')
    u=b-a
    if np.linalg.norm(u)<1e-5:return
    u/=np.linalg.norm(u)
    v=np.cross(u,(0,1,0) if abs(u[1])<.9 else (0,0,1))
    v/=np.linalg.norm(v);w=np.cross(u,v)
    points=[]
    for j in range(facettes):
        q=j*math.tau/facettes
        points.append(r*(v*math.cos(q)+w*math.sin(q)))
    for i,p in enumerate(points):
        q=points[(i+1)%facettes]
        s.quad(a+p,a+q,b+q,b+p,c)
    pts=np.array(points)
    indices=[k for i in range(1,facettes-1) for k in (0,i,i+1)]
    s.add((a+pts).ravel(),indices[::-1],c)
    s.add((b+pts).ravel(),indices,c)

def ellipsoide(s,x,y,d,a,b,z,c,n=12,lat=7,angle=0.):
    """Fuseau de pierre taillée dans le repère du relief."""
    ca=math.cos(angle);sa=math.sin(angle)
    pts=[x+b*sa,y-b*ca,d]
    ids=[]
    for i in range(1,lat):
        h=-.5*math.pi+math.pi*i/lat
        r=math.cos(h);v=b*math.sin(h)
        for j in range(n):
            t=math.tau*j/n
            u=a*r*math.cos(t);p=z*r*math.sin(t)
            pts.extend((x+u*ca-v*sa,y+u*sa+v*ca,d+p))
            k=1+(i-1)*n+j;l=1+(i-1)*n+(j+1)%n
            if i==1:ids.extend((0,k,l))
            else:ids.extend((k-n,k,l,l,l-n,k-n))
    pts.extend((x-b*sa,y+b*ca,d))
    idx=len(pts)//3-1
    for j in range(n):ids.extend((idx,idx-n+(j+1)%n,idx-n+j))
    s.add(pts,ids,c)

def assises(m,x0,x1,y0,y1,d=.18,c=CALCAIRE,pas=.335,base=0.,seed=0):
    """Refends continus, ébauche de chanfrein et variation d'un bloc à l'autre."""
    col=np.random.default_rng(seed)
    n=round((y1-y0)/pas)
    for i in range(max(1,n)):
        h0=y0+(y1-y0)*i/n;h1=y0+(y1-y0)*(i+1)/n
        t=tone(c,col.uniform(.963,1.023))
        m.box(x0,h0+.013,base,x1,h1-.013,d,t)
        m.box(x0,h0+.007,base,x1,h1-.007,d-.028,tone(t,.96))

def corniche(m,a,b,y,proj=.31,c=PIERRE,base=.0):
    for y0,y1,ratio,adj in [(-.26,-.175,.54,.91),(-.173,-.101,.68,.94),(-.10,.01,.8,.99),(.013,.083,.9,.98),(.088,.185,1.,1.02)]:
        m.box(a,y+y0,base,b,y+y1,base+proj*ratio,tone(c,adj))

def crans(m,a,b,y,d=.265,c=PIERRE):
    n=max(1,round((b-a)/.33))
    for j in range(n):
        x=a+(j+.5)*(b-a)/n
        m.box(x-.078,y-.15,.0,x+.078,y+.045,d,c)

def baie(m,x,y0,y1,w,store=0.,d=-.28,arc=.0,grille=False,bois=BLANC,detail=True):
    x0=x-w/2;x1=x+w/2
    pts=contour(x0,y0,x1,y1,arc,12 if arc else 8)
    if not m.cut(Polygon(pts)):raise ValueError((m.w['key'],x,y0,y1,w))
    m.skirt(pts,.0,d-.02,SABLE,'stone','barrier')
    vitre(m,x0,y0,x1,y1,arc,d,bois,role='barrier')
    m.nwindows+=1
    if w>1.45:
        for xx in (x-w/4,x+w/4):
            m.box(xx-.021,y0+.042,d-.015,xx+.021,y1-.08-arc*.4,d+.061,bois,'wood')
    if detail:
        monture(m,x0,y0,x1,y1,arc,.076,-.02,.08,PIERRE,steps=12 if arc else 8)
        m.box(x0-.15,y0-.13,.0,x1+.15,y0+.04,.185,PIERRE)
        m.box(x0-.11,y0-.23,.0,x1+.11,y0-.14,.13,SABLE)
    if store>0:
        a=max(y0+.014,y1-(y1-y0)*store)
        col=['829299','778f99','6d8794','91a3a6','9a958b'][m.nwindows%5]
        m.box(x0+.022,a,-.165,x1-.022,y1-.015-arc,-.102,col,'metal',back=True)
        for i in range(1,int((y1-a-arc)/.15)):
            h=a+.148*i
            m.box(x0+.025,h-.007,-.105,x1-.025,h+.007,-.093,tone(col,.85),'metal')
        m.box(x0+.022,a-.025,-.143,x1-.022,a+.012,-.083,GRIS,'metal')
    if grille:rambarde(m,x0+.032,x1-.032,y0+.03,y0+.59,.136,FER,pattern=1)
    return x0,x1

def balustres(m,a,b,y,h=.64,d=.20,c=PIERRE):
    n=max(3,round((b-a)/.225));w=(b-a)/n
    m.box(a-.07,y-.06,d-.111,b+.07,y+.069,d+.111,c,back=True)
    m.box(a-.067,y+h-.07,d-.11,b+.067,y+h+.044,d+.11,c,back=True)
    p=[(.0,.049),(.14,.059),(.2,.042),(.35,.069),(.5,.054),(.69,.032),(.8,.046),(1.,.049)]
    for i in range(n):
        x=a+(i+.5)*w
        for j in range(6):
            def vtx(t,hh,r):return (x+r*math.cos(t),y+.052+hh*(h-.109),d+r*math.sin(t))
            t0=math.tau*j/6;t1=math.tau*(j+1)/6
            for q,v in zip(p,p[1:]):
                m.soup('stone').quad(vtx(t0,*q),vtx(t0,*v),vtx(t1,*v),vtx(t1,*q),c)

def chainage(m,x,y0,y1,w=.47,d=.23):
    m.box(x-w*.5,y0,.0,x+w*.5,y1,d,CALCAIRE)
    m.box(x-w*.32,y0+.28,d-.001,x+w*.32,y1-.27,d+.04,PIERRE)
    for h,v in [(.0,.19),(.17,.14),(.24,.1)]:
        m.box(x-w*(.62-h*.47),y1-h-v,.0,x+w*(.62-h*.47),y1-h,d+.14-h*.3,PIERRE)
    m.box(x-w*.64,y0-.12,.0,x+w*.64,y0+.19,d+.086,SABLE)

def aile(m,revision=False):
    """Façades rue Larrivé, rue Montebello et retour place Jutard."""
    tag=m.w['tag'];h=m.H
    if tag=='larrive':
        xs=[19.9,24.2,28.5,32.7,36.8,41.2]
        a,b=16.95,m.L
        assises(m,0.,a,-.06,5.92,.095,SABLE)
        m.box(.0,5.92,-.03,a,11.67,.045,CALCAIRE)
        for q in range(4):
            x0=.25+q*4.12
            monture(m,x0+.27,6.34,x0+3.89,10.66,0,.139,.04,.176,PIERRE)
            chainage(m,x0,6.35,11.07,.42,.20)
            m.box(x0+.57,6.66,.044,x0+3.6,10.38,.118,'cfc2ae')
        for z in [6.03,11.27]:corniche(m,.0,a,z,.36)
        crans(m,0,a,11.02)
    elif tag=='pavillon':xs=[m.L*.51 if revision else 4.3];a,b=0.,m.L
    else:
        xs=[4.36,16.,20.,24.,28.,32.,36.]
        if revision:xs=[m.L*q/39.412 for q in xs]
        a,b=0.,m.L
    for j,x in enumerate(xs):
        if tag=='larrive' and j==0:w=1.81
        else:w=1.68
        for i,(y0,y1) in enumerate([(6.75,8.94),(10.28,12.95),(14.43,16.98)]):
            stores=(.0,.07,.85,.39,.61,.12,.32,.96,.78,.08,.42)
            store=stores[(j*3+i*5+int(x))%len(stores)]
            baie(m,x,h+y0-17.86,h+y1-17.86,w,store=store,grille=i==1)
            if i==1:
                h0=h+y0-17.86
                m.box(x-.675,h0-.67,.03,x+.675,h0-.33,.094,CREUX)
                m.box(x-.58,h0-.62,.092,x+.58,h0-.36,.127,PIERRE)
        for s in (-1,1):
            o=x+s*(w/2+.198)
            m.box(o-.105,h-11.64,.0,o+.105,h-.75,.119,PIERRE)
        m.box(x-1.11,h-11.94,.0,x+1.11,h-11.6,.216,SABLE)
        m.box(x-1.21,h-11.69,.0,x+1.21,h-11.58,.27,PIERRE)
        # Porte ou haute fenêtre à grille en rez-de-chaussée.
        if tag=='pavillon' or j==0:
            baie(m,x,.085,4.87,1.84,bois='554839',arc=.15)
            m.box(x-.9,.015,-.27,x+.90,1.07,-.19,'655541','wood',role='barrier')
        else:
            baie(m,x,1.05,4.96,1.65,grille=False)
            for xx in np.linspace(x-.77,x+.77,10):
                m.box(xx-.015,1.06,-.061,xx+.015,4.91,-.028,FER,'metal',back=True)
            for yy in (1.32,2.88,4.62):m.box(x-.84,yy,-.05,x+.84,yy+.036,-.007,FER,'metal')
    for start,end in ((a,a+1.14),(b-1.14,b)):assises(m,start,end,.0,h-.51,.155,CALCAIRE)
    for j,(x,r) in enumerate(zip(xs,xs[1:])):
        if r-x>6:continue
        pos=.5*(x+r)
        m.box(pos-.81,h-11.73,-.03,pos+.81,h-.56,.168,CALCAIRE)
        m.box(pos-.71,h-1.56,.166,pos+.71,h-.83,.194,CREUX)
        for v in range(9):m.box(pos-.6+.139*v,h-1.46,.193,pos-.545+.139*v,h-.94,.232,SABLE)
        assises(m,pos-.78,.78+pos,.0,h-12.14,.135,CALCAIRE)
    if tag=='montebello':
        for l,r in [(6.8,8.01),(12.48,13.8)]:assises(m,l,r,-.12,h-.4)
        for j in range(3):
            x=9.18+1.07*j
            for i in range(4):
                z=2.03+i*3.94-.46*j
                baie(m,x,z,z+2.67,.735,arc=.17,bois='685c4d')
    for z in (h-12.06,h-.44):corniche(m,a,b,z,.36)
    crans(m,a,b,h-.73)
    for x in (a+.28,b-.28):m.tube(x,.15,h-.36,.238,.069,ZINC)
    m.closure(CALCAIRE)
