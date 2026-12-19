"""Stations et arceaux des abords du pont, avec vélos originaux non marqués."""
import json,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from volume import *
from sources import R,C,dump
from survey import street,O
from panneaux import line,bike
TIRE=(32,34,36)
ALLOY=(155,156,152)
RIM=(106,111,113)
FRAME=(167,167,157)
CRIMSON=(183,47,45)
EMERALD=(69,139,84)
def wheel(n,x,rear,col,public):
    radius=.324
    arc=circle(20);y=arc[:,1]*radius
    pts=np.column_stack((x+arc[:,0]*radius,arc[:,0]*0,radius+y+.027))
    n.path(pts,.027,TIRE,'metal',n=6,loop=True)
    for a in range(0,20,2):
        n.tube((x,0,.351),pts[a],.0029,ALLOY,n=4,cap=(False,False))
    n.tube((x,-.042,.351),(x,.042,.351),.035,RIM,n=7)
    if rear and public:
        # Garde-boue haut sérigraphié dans la masse.
        verts=[];faces=[]
        for i,a in enumerate(np.linspace(-.04,math.pi-.04,12)):
            for offset,dy in [(.22,-.054),(.36,-.054),(.36,.054),(.22,.054)]:
                verts.append([x+offset*math.cos(a),dy,.351+offset*math.sin(a)])
            if i:
                for j in range(4):
                    k=(i-1)*4+j;v=(i-1)*4+(j+1)%4
                    faces.extend([[k,v+4,k+4],[k,v,v+4]])
        n.mesh(verts,faces,col,'paint')
        n.box(x-.357,0,.438,.03,.095,.032,(198,32,31),'paint')
    elif public:
        n.path([(x+math.cos(a)*.362,0,.351+math.sin(a)*.362) for a in np.linspace(.59,math.pi,8)],.023,ALLOY,n=5)
def cycle(m,public=True,col=CRIMSON):
    """Le vélo est orienté selon +X, le point de contact de la roue avant est à l'origine."""
    m=m.child(role='decor')
    wheel(m,0,False,col,public);wheel(m,-1.099,True,col,public)
    frame=FRAME if public else col
    def bar(a,b,r=.023,clr=frame):
        m.tube(a,b,r,clr,n=6,cap=(False,False))
    for sign in [-1,1]:
        bar((0,.039*sign,.35),(-.116,.046*sign,.743),.021)
        bar((-1.099,.044*sign,.351),(-.638,.031*sign,.346),.014)
        bar((-1.099,.044*sign,.351),(-.743,.035*sign,.752),.015)
    bar((-.12,0,.72),(-.198,0,1.043),.031)
    bar((-.638,0,.346),(-.795,0,.908),.036 if public else .019)
    if public:
        m.path([(-.146,0,.849),(-.353,0,.487),(-.454,0,.384),(-.649,0,.361)],.047,FRAME,n=8)
        m.box(-.684,0,.428,.114,.104,.133,col,'paint',r=.021,k=1)
    else:
        bar((-.638,0,.346),(-.121,0,.737))
        bar((-.776,0,.812),(-.164,0,.854),.019)
    m.box(-.799,0,.922,.23,.164,.057,TIRE,r=.022)
    m.path([(-.254,-.278,1.08),(-.157,-.201,1.069),(-.178,0,1.046),
           (-.157,.201,1.069),(-.254,.278,1.08)],.014,RIM,n=6)
    for sign in [-1,1]:
        bar((-.143,.202*sign,1.069),(-.269,.278*sign,1.081),.021,TIRE)
    m.tube((-.638,-.082,.346),(-.638,.079,.346),.084,ALLOY,n=10)
    for sign in [-1,1]:
        bar((-.638,.077*sign,.345),(-.638+.149*sign,.08*sign,.381),.012,STEEL)
        m.box(-.638+.149*sign,.12*sign,.381,.087,.086,.026,TIRE)
    if public:
        for i,z in enumerate([.763,.916,.988]):
            sx=.138+i*.012;sy=.117+i*.012
            m.path([(.06+sx,sy,z),(.06-sx,sy,z),(.06-sx,-sy,z),(.06+sx,-sy,z)],.0078,TIRE,n=4,loop=True)
        for dx in [-1,1]:
            for dy in [-1,1]:
                bar((.06+dx*.138,dy*.117,.763),(.06+dx*.162,dy*.141,.988),.009,TIRE)
        m.box(.053,0,.751,.284,.249,.038,col,'paint')
        m.box(.194,0,.776,.048,.067,.056,(200,190,164),'light')
def dock(n):
    n.box(0,0,.298,.132,.134,.665,(125,130,130),r=.012,k=1)
    n.box(0,0,.097,.154,.147,.175,(95,97,96))
    n.box(0,0,.603,.152,.145,.143,STEEL,r=.018,k=1)
    n.box(0,-.076,.611,.113,.011,.067,TIRE)
    n.box(0,-.075,.535,.075,.008,.022,CRIMSON,'paint')
def terminal(n,title):
    key='borne_'+title
    img=Image.new('RGB',(256,512),(87,87,83))
    d=ImageDraw.Draw(img);d.rectangle((0,0,255,86),CRIMSON)
    bike(d,128,45,106,(229,227,212))
    line(img,title,(11,112,245,143),(225,215,203),'arialbd.ttf')
    d.rectangle((31,179,225,314),TIRE)
    d.rectangle((41,188,216,304),(70,100,107))
    d.rectangle((33,335,140,374),(147,149,148))
    d.rectangle((42,345,126,356),TIRE)
    for j in range(5):d.line((32,413+j*7,220-j%2*34,413+j*7),ALLOY,2)
    n.scene.atlas.add(key,img)
    n.box(0,0,1.072,.708,.377,2.273,(104,102,96),r=.083)
    n.box(0,0,2.148,.72,.391,.139,CRIMSON,'paint',r=.055)
    for a in [0,180]:
        q=n.child(bearing=a,role='decor')
        q.decal(0,-.196,1.45,.627,1.37,key,'screen')
        q.box(0,-.2,1.52,.397,.036,.318,BLACK)
        q.box(0,-.22,1.52,.34,.007,.264,(89,115,117),'screen')
def add_bike(site,name,x,y,bearing,public,color):
    z0=site.land.z(x,y)
    side=orient(bearing)[:2,0]
    z1=site.land.z(*([x,y]-1.099*side))
    frame=site.place(name,x,y,bearing,'vélo partagé'if public else'vélo privé','Composition illustrative, aucun état instantané',role='decor',z=z0)
    cycle(frame.child(roll=math.degrees(math.atan2(z1-z0,1.099))),public,color)
def row(site,id,title,points,angle_bike,zones,terminalpos):
    # L'occupation est volontairement distincte du relevé de bornes.
    docks=[]
    for j,p in enumerate(points):
        e,n,src=p
        if src:t=site.pcrs(src,angle_bike,'borne vélo')
        else:t=site.place('E-borne-'+str(j),e,n,angle_bike,'borne vélo','Espacement reconstitué d’après vues IGN',role='barrier')
        dock(t)
        x,y,h=t.tr([.025,-.143,0])
        x-=O[0];y-=O[1]
        nominal=round(site.land.z(x,y),3)
        docks.append(dict(e=round(float(x+O[0]),3),n=round(float(y+O[1]),3),h=nominal,az=angle_bike,index=j))
        if j in zones:
            add_bike(site,f'libre-{id}-{j}',x,y,angle_bike,True,CRIMSON if j%3 or id=='2018'else EMERALD)
    x,y,b=terminalpos
    terminal(site.place('terminal-'+id,x,y,b,'totem de station','LiDAR et vues IGN',role='barrier'),title)
    return dict(id=id,capacity=len(docks),illustration=zones,docks=docks)
def rack(m):
    m.box(0,0,.316,.063,.051,.834,STEEL)
    m.box(0,0,.726,.614,.041,.039,STEEL)
    m.box(0,0,.322,.614,.041,.037,STEEL)
    for s in [-1,1]:m.box(s*.297,0,.525,.035,.041,.411,STEEL)
def private_rows(site,key,starts,bearing,items):
    _,gid,_,_,props=street()[key]
    assert sum(r[0]for r in starts)==props['nbarceaux']
    for z,(n,a,b) in enumerate(starts):
        for i,(x,y)in enumerate(np.linspace(a,b,n)):
            m=site.place(key+'-'+str(z)+'-'+str(i),x,y,bearing,'arceau',
                         'Arceaux Wilmotte, rangée reconstituée',role='barrier',info={'gid':gid})
            rack(m)
            if (z,i) in items:
                px,py,_=m.tr([.555,.102,0])
                add_bike(site,key+f'-velo-{z}-{i}',px-O[0],py-O[1],bearing,False,items[z,i])
def stations(site):
    west=sorted([(x,y,key)for key,(name,gid,x,y,p) in street().items()
                 if key.startswith('WP') and 791<x<802 and 198.9<y<233.2])
    if len(west)!=50:raise ValueError('Contrôler les bornes du quai Jules Courmont')
    east=[(1052.90+i*.174,100.5+i*.693,None)for i in range(40)]
    records=[
        row(site,'2018','HÔTEL-DIEU',west,196.27,[0,1,2,4,7,9,10,12,16,19,23,24,26,29,33,36,37],(790.60,197.17,201)),
        row(site,'3097','AUGAGNEUR',east,14.18,[0,2,3,4,5,7,9,12,13,16,18,19,21,24,27,32,36],(1052.45,98.78,194))]
    dump(C/'stations.json',dict(mode='positions mécaniques, occupation illustrative',crs='EPSG:2154',stations=records))
    private_rows(site,'EB6',[(9,(1043.46,110.10),(1046.02,120.90)),
                            (8,(1047.28,110.56),(1049.77,120.04))],14.1,{(0,6):CRIMSON,(1,1):EMERALD})
    private_rows(site,'WB4',[(8,(669.49,216.37),(676.92,213.60))],111.8,{(0,1):STEEL,(0,3):CRIMSON})
    private_rows(site,'WB5',[(9,(692.44,208.30),(700.61,205.47))],111.8,{(0,1):STEEL,(0,6):INK})
INK=(49,53,55)

