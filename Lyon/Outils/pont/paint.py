"""Marquage au sol vectoriel. Les cotes sont en mètres dans le repère du pont."""
from pathlib import Path
import json
import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import Polygon,Point,LineString,box
from geometry import mesh,deck

WHITE=np.array([207,201,187])

def marking(shape,shade=0):
    """Découpe les motifs avant projection, sans décalage coplanaire entre traits."""
    if shape.is_empty:return
    g=shapely.segmentize(shape,.47)
    tris=shapely.constrained_delaunay_triangles(g)
    if len(tris.geoms)==0:return
    xy=shapely.get_coordinates(tris).reshape(-1,4,2)[:,:3]
    ab=xy[:,1]-xy[:,0]
    ac=xy[:,2]-xy[:,0]
    det=ab[:,0]*ac[:,1]-ac[:,0]*ab[:,1]
    xy[det<0]=xy[det<0,::-1]
    xy=xy[np.abs(det)>1.e-7].reshape(-1,2)
    if len(xy)==0:return
    v=deck(xy[:,0],xy[:,1],z=.015)
    mesh('paint','decal').add(v,np.arange(len(xy)).reshape(-1,3),WHITE+shade)

def line(points,width=.10,cap='flat'):
    return LineString(points).buffer(width*.5,join_style='mitre',cap_style=cap,quad_segs=4)

def ellipse(x,y,w,h):
    return affinity.scale(Point(x,y).buffer(1.,quad_segs=11),w/2,h/2)

def glyph(shape,s,t,d=1,shade=0):
    # Le dessin se lit de bas en haut, x positif vers la droite du conducteur.
    marking(affinity.affine_transform(shape,[0,d,-d,0,s,t]),shade)

def arrow():
    return Polygon([(-.085,-2),(.085,-2),(.085,0),(.35,0),(0,2),(-.35,0),(-.085,0)])

def right():
    return Polygon([(-.42,-2),(-.24,-2),(-.24,.61),(.13,.96),(.13,.06),
                   (.58,1.04),(.13,2),(.13,1.41),(-.42,.84)])

def cyclist():
    # Deux roues allongées, motif de cycliste au pochoir et tête séparée.
    a=ellipse(-.306,-.302,.302,.565)
    b=ellipse(.306,-.302,.302,.565)
    head=ellipse(-.056,.562,.162,.209)
    back=line([(-.052,.433),(.053,.108),(.054,-.157)],.104,'round')
    arm=line([(-.021,.312),(-.153,.171),(-.141,-.035)],.077,'round')
    leg=line([(.057,.013),(-.054,-.158),(.028,-.486)],.086,'round')
    return shapely.union_all([a,b,head,back,arm,leg])

def bus():
    B=shapely.union_all([box(-.272,-.80,-.078,.80),
        ellipse(-.089,.401,.71,.80).intersection(box(-.14,.001,.34,.8)),
        ellipse(-.089,-.395,.744,.810).intersection(box(-.14,-.8,.34,.01))])
    for y in [-.391,.4]:
        hole=ellipse(-.059,y,.463,.589).intersection(box(-.147,y-.284,.24,y+.284))
        B=B.difference(hole)
    U=Polygon([(-.274,.80),(-.149,.80),(-.149,-.657),(.149,-.657),(.149,.80),
               (.274,.80),(.274,-.80),(-.274,-.80)])
    y=np.linspace(.52,-.52,25)
    S=line([(.209,.467),(.207,.617),(.179,.7),(.108,.743),(-.08,.743),(-.164,.704),
            (-.208,.616),*zip(-np.sin(y*np.pi/.995)*.206,y),(.205,-.629),(.158,-.711),
            (.079,-.745),(-.088,-.745),(-.167,-.695),(-.204,-.62),(-.208,-.452)],.119)
    return shapely.union_all([affinity.translate(B,xoff=-.787),U,affinity.translate(S,xoff=.787)])

def speed():
    perimeter=ellipse(0,0,.974,1.85).difference(ellipse(0,0,.837,1.61))
    zero=ellipse(.166,0,.26,.974).difference(ellipse(.166,0,.134,.797))
    five=line([(-.06,.432),(-.252,.432),(-.245,.034),(-.174,.076),(-.09,.052),
               (-.057,-.028),(-.051,-.239),(-.076,-.39),(-.136,-.452),(-.223,-.427),
               (-.267,-.316),(-.267,-.25)],.065)
    return shapely.union_all([perimeter,zero,five])

def pictograms():
    bike=cyclist()
    for x,t in [(4.34,7.23),(20.19,7.24),(41.53,7.18),(62.2,7.11),(79.85,7.38),
                (102.04,8.19),(123.83,8.93),(142.97,9.38),(163.78,9.43),(184.23,9.47)]:
        glyph(bike,x,t,-1)
    for x,t in [(2.41,-9.65),(22.10,-9.68),(45.83,-9.68),(65.46,-9.68),(82.55,-9.25),
                (101.17,-8.58),(121.10,-7.90),(141.81,-7.34),(163.33,-7.23),(183.68,-7.15),(202.82,-7.15)]:
        glyph(bike,x,t)
    for x,t,x2,t2 in [(47.55,-1.20,43.8,-1.20),(94.15,-.43,90.4,-.53),
                      (152.4,1.25,148.62,1.22),(199.55,1.47,195.8,1.47)]:
        glyph(bus(),x,t,-1)
        glyph(arrow(),x2,t2,-1)
    glyph(right(),26.98,4.96,-1,-9)
    for x in [160.43,185.12]:glyph(right(),x,-9.65)
    for x,t in [(9.95,-4.15),(9.85,-7.15)]:glyph(speed(),x,t,1,-7)

def stripes():
    features=json.loads(Path(__file__).with_name('peinture_mesuree.json').read_bytes())
    for name,p in features.items():
        w=p['width']
        coords=np.array(p['st']).T
        for a,b in p['segments']:
            if b<=a:continue
            s=np.linspace(a,b,int((b-a)/.45)+2)
            center=np.interp(s,*coords)
            for shift in [-.098,.098] if name=='tourne_aval' else [0.]:
                t=center[:,None]+shift+np.array([-.5*w,.5*w])
                white=WHITE.copy()
                if name in ['ouest','est','tourne_aval']:white-=20
                if name=='est' and b<71:white-=11
                if b<14:white-=7
                mesh('paint','decal').grid(deck(s[:,None],t,z=.015),white)

def hatching():
    north=[
        line([(3.55,8.19),(66.9,8.129),(124.61,9.76)],.109),

        Polygon([(3.55,8.19),(14.59,9.223),(13.86,8.22)]),
        Polygon([(76.44,8.15),(77.80,9.868),(102.8,9.843),(124.60,9.76)])]
    for j in range(22):
        x=15.96+j*2.751
        north.append(Polygon([(x,8.36),(x+.689,8.36),(x+2.10,9.858),(x+1.39,9.858)]))
    south=[
        line([(77.3,-10.287),(139.19,-8.122),(143.55,-10.29)],.114),
        Polygon([(77.3,-10.287),(114.95,-8.98),(113.9,-10.294)]),
        Polygon([(138.43,-10.304),(139.94,-8.512),(143.55,-10.30)])]
    for j in range(9):
        x=115.85+j*2.52
        t=-9.05+j*.091
        dx=(10.29+t)*.748
        south.append(Polygon([(x,-10.29),(x+.675,-10.29),(x+dx+.68,t),(x+dx,t)]))
    for parts in [north,south]:
        marking(shapely.union_all(parts),-7)

def build():
    stripes()
    hatching()
    pictograms()


