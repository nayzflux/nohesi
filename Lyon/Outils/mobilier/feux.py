"""Feux R11, répétiteurs, figurines piétonnes et contrôle de synchronisation.
Les chantiers n'exposent ici aucun état de régulation PC CRITER en temps réel.
"""
from volume import *
from panneaux import disque,carre,m12
from sources import C,dump

ON={'redlight':(255,38,21),'amberlight':(255,164,9),'greenlight':(11,255,140)}
DARK=(33,35,37)
CASE=(76,82,84)
RIM=(53,58,60)
MAST=(88,95,98)
SILVER=(151,156,158)
GASKET=(18,21,24)
def beam(n,x0,x1,z,y,h=.042,diam=.03):
    n.box((x0+x1)/2,y,z,abs(x0-x1),diam,h,STEEL)
def hood(m,x,y,z,r,depth):
    """Visière segmentée à découpe latérale oblique, deux faces et tranche."""
    a=np.linspace(-.20,math.pi+.20,13)
    pts=[]
    for rad,side in [(r,0),(r,1),(r-.006,1),(r-.006,0)]:
        pts.extend(zip(np.cos(a)*rad+x, y-side*depth*(np.maximum(0,np.sin(a))**.45*.72+.28),np.sin(a)*rad+z))
    faces=[];k=len(a)
    for i in range(4):
        for j in range(k-1):
            t=i*k+j;b=((i+1)%4)*k+j
            faces.extend([[t,t+1,b+1],[t,b+1,b]])
    for z0 in [0,k-1]:
        a,b,c,d=[z0+i*k for i in range(4)]
        faces.extend([[a,b,c],[a,c,d]] if not z0 else [[a,c,b],[a,d,c]])
    m.mesh(pts,faces,GASKET)
def dot(m,x,y,z,r,mat,g,arrow=False,segments=16):
    if arrow:
        # Rainure circulaire et chevron de direction tenus en retrait de la visière.
        m.tube((x,y+.01,z),(x,y,z),r,DARK,'metal',segments)
        for k in [-1,1]:
            m.child(x,y-.009,z+k*r*.29,roll=k*48).box(0,0,0,r*.91,.014,r*.31,ON[mat],mat,group=g)
    else:
        m.tube((x,y+.009,z),(x,y-.003,z),r,ON[mat],mat,segments,r2=r*.96,cap=(False,True),group=g)
def head(pole,group,z=2.88,scale=1.,arrow=False,x=0.,y=-.196,small=False):
    m=pole.child(x,y,z,role='decor');w=.271*scale;h=.813*scale;d=.105*scale
    m.box(0,0,0,w,d,h,CASE,r=w*.12,k=2)
    m.box(0,-d*.51,0,w*.968,.022,h*.975,DARK,r=w*.11,k=2)
    if abs(x)<.01:
        for zz in [-h*.38,h*.38]:
            m.box(0,-y*.64,zz,w*.23,abs(y)*.78,.036,STEEL)
    for i,mat in enumerate(['redlight','amberlight','greenlight']):
        zz=(1-i)*.266*scale
        rad=.102*scale
        m.tube((0,-d*.5,zz),(0,-d*.5-.026,zz),rad*1.11,RIM,'metal',12,cap=(False,True))
        dot(m,0,-d*.5-.032,zz,rad*.96,mat,group,arrow=arrow and mat=='greenlight',segments=12 if small else 24)
        if not small:hood(m,0,-d*.5-.023,zz,rad*1.10,.172*scale)
def pedestrian(mast,az,group,flip=False,height=2.2,dist=.214):
    """Boîtier lyonnais R12 à deux figurines juxtaposées sur bras latéral."""
    m=mast.az(az).child(role='decor')
    dx=-dist if flip else dist
    m.box(0.5*dx,.0,height,abs(dx),.058,.062,CASE)
    b=m.child(dx,-.045,height)
    b.box(0,.0,0,.331,.122,.249,CASE,r=.035)
    b.box(0,-.071,0,.317,.045,.238,DARK,r=.037)
    b.box(0,-.095,0,.291,.025,.204,GASKET,r=.036)
    b.box(0,-.119,.114,.26,.085,.011,BLACK)
    for side,mat in [(-1,'redlight'),(1,'greenlight')]:
        x=.067*side;y=-.116
        b.tube((x,y+.008,.069),(x,y,.069),.0165,ON[mat],mat,n=12,group=group)
        b.box(x,y,.016,.029,.012,.059,ON[mat],mat,r=.005,group=group)
        parts=[]
        if side<0:
            for d in [-1,1]:
                parts.extend([((d*.015,.039),(d*.03,.027)),((d*.03,.027),(d*.03,-.007)),
                              ((d*.009,-.007),(d*.009,-.081))])
        else:
            parts.extend([((-.012,.038),(-.035,.010)),((-.035,.010),(-.041,-.002)),
                ((.009,.030),(.032,.009)),((.032,.009),(.049,.019)),
                ((.008,-.009),(.033,-.048)),((.033,-.048),(.046,-.077)),
                ((-.009,-.009),(-.028,-.050)),((-.028,-.050),(-.045,-.076))])
        for (x0,z0),(x1,z1) in parts:
            b.tube((x+x0,y,z0),(x+x1,y,z1),.0085,ON[mat],mat,n=6,group=group)
def column(m,z,r=.062,c=MAST,base=False):
    m.pole(0,0,-.38,z,r,c,n=12,r2=r*.84)
    m.pole(0,0,z-.02,z+.018,r*.91,PALE,n=12,role='decor')
    if base:
        m.box(0,0,.022,r*4.32,r*4.32,.067,STEEL)
        for x in [-1,1]:
            for y in [-1,1]:m.pole(x*r*1.65,y*r*1.65,.05,.077,.014,PALE,n=6,role='decor')
    else:m.pole(0,0,-.025,.053,r*1.32,RIM,n=10)
    m.box(0,-r,.568,r*1.05,.011,.412,c,r=.012,role='decor')
    m.pole(0,0,1.097,1.121,r*.98,SILVER,n=12,role='decor')
    m.pole(0,0,1.12,1.139,r*.98,(118,117,99),'paint',n=12,role='decor')
def potence(m,group):
    # L'extrémité du bras se lit à E 842787.55, N 6519175.96 et H 178.67.
    m.stack(0,0,[(-.33,.142),(.08,.142),(.12,.129),(3.50,.104),(6.96,.069)],MAST,n=12)
    m.pole(0,0,6.87,7.00,.079,STEEL,n=12,role='decor')
    m.tube((0,0,6.922),(-4.33,0,7.18),.079,MAST,'metal',10,r2=.048,role='decor')
    m.box(-4.31,-.004,7.18,.091,.14,.422,STEEL,role='decor')
    m.box(0,-.125,.82,.127,.013,.56,CASE,r=.01,role='decor')
    head(m,group,z=6.982,scale=1.43,x=-4.32,y=-.093)
    head(m,group,z=2.875,scale=.99,y=-.253)
    head(m,group,z=1.38,scale=.46,y=-.202,small=True)
def camera(m):
    m.box(0,0,.61,.296,.298,1.25,PALE)
    for a in [-1,1]:
        m.box(0,a*.153,.628,.194,.009,1.16,(205,65,58),'paint')
        for z in [.21,.59,.97]:
            m.child(0,a*.16,z,roll=24).box(0,0,0,.21,.01,.095,(214,208,198),'paint')
    m.pole(0,0,1.21,5.08,.081,PALE,n=10,r2=.06)
    m.tube((0,0,5.02),(0,-.33,5.02),.051,PALE,n=8,role='decor')
    m.pole(0,-.33,4.873,5.069,.117,PALE,n=10,role='decor')
    m.stack(0,-.33,[(4.746,.019),(4.774,.083),(4.85,.114),(4.91,.115)],DARK,'glass',12,role='decor')
def phases():
    groups={}
    # Réglage de démonstration uniquement. Cycles distincts, mêmes axes verts au départ.
    for junction,origin in [('ouest',0.),('est',10.)]:
        for phase in ('axe','quai'):
            g=junction+'_'+phase
            start=0. if phase=='axe'else 38.
            end=33. if phase=='axe' else 64.
            groups[g]={'junction':junction,'duration':69.,'offset':origin,
                       'green':[start,end],'amber':[end,end+3.],'red':'remainder','type':'vehicules'}
            groups[g+'_pieton']={'junction':junction,'duration':69.,'offset':origin,
                       'green':[start,end-6.],'amber':None,'red':'remainder','type':'pietons'}
    return groups
def signals(site):
    # key = repère local PCRS, (azimut véhicule, piéton, support, inclinaison de feu auxiliaire)
    # Les traversées à deux sections sont groupées avec le flux non conflictuel.
    from lampes import simple
    layout={
     'WS2': (18,108,'std',''), 'WS3':(18,288,'double',''),
     'WS4': (None,198,'ped',''), 'WS5':(None,288,'ped',''),
     'WS6': (None,18,'ped',''), 'WS7':(110,None,'potence',''),
     'WS8': (None,205,'ped',''), 'WS9':(None,25,'ped',''),
     'WS10':(203,112,'std','turn'), 'WS11':(203,292,'double','turn'),
     'WS13':(202,109,'double',''), 'WS14':(202,289,'std',''),
     'ES7':(24,113,'std',''), 'ES8':(None,203,'ped',''),
     'ES9':(24,293,'std',''), 'ES10':(291,None,'std',''),
     'ES11':(111,203,'std',''), 'ES12':(291,21,'std',''),
     'ES13':(111,None,'std',''), 'ES14':(None,24,'velo',''),
     'ES15':(111,203,'std',''), 'ES16':(None,114,'ped',''),
     'ES17':(None,294,'ped',''), 'ES18':(111,None,'std',''),
     'ES19':(291,None,'std','turn'), 'ES20':(None,21,'ped',''),
     'ES21':(204,114,'std',''), 'ES22':(204,294,'std','')}
    items=[];groups=phases()
    for key,(a,p,kind,arrow) in layout.items():
        def lamp(x,ped=False):
            if x is None:return None
            name=('ouest'if key.startswith('W')else'est')+('_axe' if abs(math.sin(math.radians(x)))>.7 else '_quai')
            return name+('_pieton' if ped else '')
        g=lamp(a);gp=lamp(p,True)
        item=dict(id=key,vehicules=g,angle=a,pietons=gp,angle_pieton=p,variante=kind)
        m=site.pcrs(key,a if a is not None else p,'feu',info=item)
        if kind=='double':simple(m.az(198 if key=='WS3' else 201),8.52 if key=='WS3' else 8.60,'double',flood=key in ('WS11','WS13'))
        elif kind=='potence':potence(m,g)
        elif kind=='velo':column(m,2.77,.048);carre(m.az(291),'C113',2.72,.55)
        else:column(m,3.257 if a is not None else 2.393,.063 if a is not None else .05,base=key in ('ES10','ES13','ES18'))
        if g and kind!='potence':
            head(m,g,z=2.828,scale=1.,y=-.231 if kind=='double' else -.187,arrow=bool(arrow))
            if key in ['ES19','ES12','ES11','ES9','ES15','WS14','WS2','WS10']:
                head(m,g,z=1.39,scale=.45,small=True,y=-.144,arrow=bool(arrow))
        if p is not None:
            flip=key in ('WS3','WS4','WS5','WS10','WS13','ES8','ES9','ES11','ES12','ES14','ES17','ES22')
            isdouble=kind=='double'
            pedestrian(m,p,gp,flip,height=2.15 if not isdouble else 2.148,dist=.26 if isdouble else .221)
        if key in ['WS2','WS3','WS10','WS11','ES9','ES21','ES22']:
            north=key in ('WS2','WS3','ES9')
            disque(m.az(201 if north else 21),'B1',2.85,.596,.132 if kind=='double' else .102)
            if key.startswith('E') and key!='ES9':carre(m.az(21),'saufVelo',2.41,.379,.141,.10)
        if key in ['WS11']:disque(m,'B21',2.13,.37,.144)
        if key=='WS14':m12(m,1.92,.337)
        if key=='WS14':disque(m.az(22),'B1',2.86,.565,.104)
        if key=='WS5':
            m.pole(0,0,2.31,2.54,.034,MAST,n=8)
        items.append({**item,'position':m.pos.tolist()})
    # Changement de support près de la caméra: aucun montant au WS12 dans les vues.
    # R12 opposé à WS5 fixé au mât WL69 sur la rive de trémie.
    m=site.pcrs('WL69',198,'luminaire mixte')
    simple(m,8.52,'double')
    pedestrian(m,108,'ouest_axe_pieton',height=2.19,dist=.262)
    items.append(dict(id='WL69',position=m.pos.tolist(),pietons='ouest_axe_pieton',angle_pieton=108))
    # Feu vélo associé au couloir nord, visible en amont et absent du relevé de 2023.
    m=site.place('Ecycle',1047.44,86.84,18,'feu vélo','Approximation visuelle IGN, août 2026',role='barrier')
    column(m,2.734,.046);head(m,'est_quai',2.49,.71,y=-.142);carre(m,'C113',1.882,.354)
    items.append(dict(id='Ecycle',position=m.pos.tolist(),vehicules='est_quai',angle=18))
    camera(site.pcrs('WU3',203,'caméra de circulation'))
    dump(C/'phases.json',dict(unite='secondes',regime='simulation locale, aucune connexion au contrôleur de trafic',
        phase='t=(secondes+offset)%duration ; [début, fin[',groups=groups,supports=items))

