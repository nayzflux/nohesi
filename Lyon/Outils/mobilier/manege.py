"""Le carrousel de la place Antonin-Jutard, version bâchée d'août 2026.
Centre, rayons, hauteurs et pans mesurés. Les motifs peints sont originaux.
"""
from volume import *
from ornements import BRASS,GOLD,BONE,GARNET,MINT,INK,PEACOCK,ornament_tiles
N=14
STEP=360/N
A=math.pi/N
X,Y=1073.96,76.65
Z=171.245
RIM=(111,76,80)
DARK=(61,47,45)
ALU=(151,154,149)
def tent(m,idx):
    # Profil radial relevé à la verticale, du sommet vers la périphérie.
    levels=[(.19,178.32),(.5,177.90),(.87,177.48),(1.4,177.00),(2.1,176.55),
            (2.9,176.11),(3.8,175.68),(4.5,175.37),(5.14,175.12),(5.35,175.03)]
    rim=[];uv=[];faces=[]
    for j,(rad,h) in enumerate(levels[::-1]):
        t=rad/5.35
        for i in range(5):
            u=i*.25
            x=rad*math.sin(A)*(2*u-1);y=-rad*math.cos(A)
            z=h-Z-.038*4*u*(1-u)*math.sin(t*math.pi)
            rim.append([x,y,z]);uv.append([u,t])
        if j:
            for i in range(4):
                t=(j-1)*5+i
                faces.extend([[t,t+1,t+6],[t,t+6,t+5]])
    m.mesh(rim,faces,WHITE,'paint',key='soie'+str(idx%2),uv=uv)
    m.path(rim[::5],.022,BONE,'paint',n=6)
    # Guirlande festonnée tendue entre le faîtage et la couronne.
    k=m.child(bearing=180-STEP/2)
    cable=[]
    for t in np.linspace(0,1,16):
        cable.append((0,-(.19+5.23*t),178.54-Z-3.1*t-.40*4*t*(1-t)))
    k.path(cable,.014,INK,n=5)
    for x,y,z in cable[1:-1]:
        k.pole(x,y,z-.084,z-.014,.030,(219,201,156),'paint',n=5,r2=.019)
def panel(m,i):
    # Murs de fermeture articulés entre deux pilastres.
    radius=4.82;dx=radius*math.sin(A);dy=radius*math.cos(A)
    m.box(0,-dy,1.96,dx*2,.115,3.285,DARK,'metal')
    m.decal(0,-dy-.065,1.955,dx*2-.092,3.134,'volet','metal')
    side=m.child(dx,-dy,.0,bearing=180-STEP/2)
    side.box(0,0,1.966,.191,.195,3.35,BRASS,'wood')
    side.box(0,-.106,1.966,.139,.032,3.29,(176,149,117),'wood')
    for s in [-1,1]:side.pole(s*.085,-.107,.4,3.52,.025,GOLD,n=6)
    side.box(0,-.092,.47,.248,.118,.24,RIM,'wood')
    m.box(0,-dy+.02,3.64,2*dx+.10,.396,.32,GARNET,'wood')
    m.box(0,-dy-.198,3.72,2*dx+.14,.077,.084,BRASS,'wood')
    m.box(0,-dy-.124,.342,2*dx+.08,.176,.117,(165,118,134),'paint')
    for t in range(8):
        x=(t-3.5)*dx/4
        m.box(x,-dy-.132,.25,dx/4+.002,.11,.14,(152,103,116),'paint',r=.058,k=2)
    frame=m.child(0,-5.24,3.873)
    ring=np.array([[-.894,-.174],[-.667,-.349],[-.198,-.413],[.198,-.413],[.667,-.349],[.894,-.174],
                   [.894,.165],[.683,.338],[.227,.401],[-.227,.401],[-.683,.338],[-.894,.165]])
    frame.slab(ring,-.096,.196,GARNET,'wood')
    frame.slab(ring*.968,-.134,-.091,BRASS,'wood')
    frame.screen(ring*.935,-.138,'vue_'+str(i%3),'paint')
    frame.box(0,.188,-.142,.115,.528,.135,DARK,'wood')
    for sign in [-1,1]:
        q=frame.child(sign*.55,-.149,.318,roll=sign*9)
        q.box(0,0,0,.187,.055,.116,BRASS,'wood',r=.047)
    # Écusson entre deux panoramas, fils de lumière et moulures.
    b=m.child(bearing=180-STEP/2)
    b.box(0,-5.023,3.77,.172,.72,.279,DARK,'wood')
    b.box(0,-5.348,3.849,.41,.136,.630,GARNET,'wood',r=.113)
    b.box(0,-5.438,3.847,.297,.068,.543,BONE,'paint',r=.11)
    b.box(0,-5.398,4.145,.28,.18,.105,BRASS,'wood',r=.05)
    b.stack(0,-5.375,[(4.196,.079),(4.243,.092),(4.34,.016)],BRASS,n=8)
    b.box(0,-5.475,3.921,.134,.034,.243,BRASS,'wood',r=.046)
    for j in range(7):
        x=(j-3)*.249;z=3.538+.115*(x/.746)**2
        m.tube((x,-5.367,z),(x,-5.41,z),.026,(226,204,161),'paint',n=6)
def queue(site):
    # Barrières mobiles en acier sur patins au contact du terrain.
    count=15;step=math.tau/count
    for i in range(count):
        theta=.18+step*i
        r=5.99
        x=X+r*math.sin(theta);y=Y+r*math.cos(theta)
        z=site.land.z(x,y)
        n=site.scene.node((x+842000,y+6519000,z),math.degrees(theta))
        half=r*math.tan(step*.5)-.044
        for sign in [-1,1]:
            n.box(sign*(half-.34),0,.017,.041,.59,.041,ALU)
            n.tube((sign*(half-.34),0,-.084),(sign*(half-.34),0,.219),.021,ALU,n=6)
        n.path([(-half+.12,0,.184),(-half,0,.215),(-half,0,.923),(-half+.04,0,1.012),
                (-half+.12,0,1.034),(half-.115,0,1.034),(half-.041,0,1.012),(half,0,.932),
                (half,0,.218),(half-.096,0,.184)],.023,ALU,n=6,loop=True)
        for xbar in np.linspace(-half+.15,half-.15,16):
            n.pole(xbar,0,.195,1.021,.0094,ALU,n=5,cap=(False,False))
def booth(n):
    n.box(0,0,1.02,3.06,2.994,2.219,PEACOCK,'paint')
    n.box(0,0,.058,3.164,3.073,.164,DARK)
    n.box(0,0,2.13,3.172,3.105,.097,ALU)
    n.box(.04,.1,2.242,2.253,2.12,.148,ALU)
    for i in range(4):
        t=n.child(bearing=180-i*90,role='decor')
        y=-1.52 if i%2==0 else -1.555
        t.box(0,y,1.093,3.08,.042,1.99,MINT,'paint')
        t.decal(0,y-.025,1.086,2.905,1.92,'caisse')
        for s in [-1,1]:
            t.box(s*1.49,y-.029,1.09,.064,.041,2.,ALU)
            t.box(0,y-.036,.989+s*1.016,3.094,.04,.05,ALU)
def carousel(site):
    ornament_tiles(site.scene)
    root=site.place('Carrousel',X,Y,180,'manège','LiDAR et orthophoto 2023, IGN août 2026',
                    role='barrier',z=Z,info=dict(pans=N,diametre_couverture=10.70,sommet=179.97,config='fermé'))
    # Socle surélevé, qui absorbe la bosse résiduelle du MNT au centre de la couverture.
    root.stack(0,0,[(-.41,4.97),(.218,4.97),(.29,5.028),(.397,4.93)],DARK,'wood',n=28)
    root.pole(0,0,.095,.203,5.006,(164,116,132),'paint',n=28)
    root.pole(0,0,.331,.424,5.048,(195,147,160),'paint',n=28)
    root.pole(0,0,3.404,3.605,5.218,GARNET,'wood',n=28,role='decor')
    root.pole(0,0,3.585,3.725,5.27,BRASS,'wood',n=28,role='decor')
    for i in range(N):
        m=root.az(3.43+(i+.5)*STEP)
        panel(m.child(role='decor'),i)
        tent(m.child(role='decor'),i)
    top=root.child(role='decor')
    top.stack(0,0,[(6.932,.239),(7.096,.194),(7.234,.091)],BRASS,n=14)
    top.pole(0,0,7.045,8.729,.052,DARK,n=8)
    for a in range(3):
        q=top.az(44+120*a)
        q.box(0,-.174,7.923,.608,.038,1.474,(85,78,79),'metal')
        q.box(0,-.198,7.922,.548,.02,1.404,(64,62,64),'metal')
        q.box(0,-.184,8.661,.618,.069,.056,ALU)
    queue(site)
    k=site.place('Caisse-Jutard',1065.78,79.97,294,'caisse de manège','LiDAR et vues IGN',role='barrier')
    booth(k)

