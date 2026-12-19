"""Deux familles observées à Lyon. Crosse en console ou couronne de la Fosse aux Ours."""
from volume import *
from panneaux import line
from PIL import Image,ImageDraw

ECL=(193,191,167)
GRIS=(90,97,96)
MAT=(146,149,148)
FONCE=(51,59,61)
def plaques(m,txt):
    key='voie_'+txt
    if key not in m.scene.atlas.textures:
        w=480;h=208
        img=Image.new('RGB',(w,h),(27,41,61));d=ImageDraw.Draw(img)
        d.rounded_rectangle((7,7,w-8,h-8),12,outline=(224,223,218),width=4)
        l1,l2=txt.split('|')
        line(img,l1,(15,26,w-16,77),(227,226,217),'arialbd.ttf')
        line(img,l2,(17,99,w-17,177),(227,226,217),'arialbd.ttf')
        m.scene.atlas.add(key,img)
    q=m.child(0,-.213,2.526,role='decor')
    q.box(0,0,0,.472,.019,.205,STEEL,r=.009)
    q.decal(0,-.012,0,.469,.202,key,r=.009)
def base(m,d=.126):
    m.pole(0,0,-.065,.047,d*1.14,GRIS,n=12)
    m.box(0,0,.022,d*3.96,d*3.96,.053,GRIS)
    m.pole(0,0,.046,.09,d*1.072,FONCE,n=12)
    m.box(0,-d*.951,.57,d*1.02,.024,.493,STEEL,r=.021,role='decor')
    for z in [.406,.724]:
        m.box(0,-d*1.02,z,.017,.007,.021,PALE,role='decor')
def flat(m,x,z):
    # Luminaire en galette, collerette puis optique opale sous face.
    m.stack(x,0,[(z-.060,.195),(z-.046,.235),(z+.026,.235),(z+.077,.156),(z+.091,.055)],
            GRIS,n=12,scale=(1.34,.9))
    m.stack(x,0,[(z-.071,.163),(z-.062,.193)],ECL,'light',n=12,scale=(1.31,.86))
def simple(m,h,style='double',flood=False):
    """X relie les optiques, une seule côté négatif pour la console simple."""
    d=.111 if style=='double' else .094
    m.stack(0,0,[(-.29,d),(.117,d),(.161,.94*d),(h-.35,.052),(h+.046,.05)],GRIS,n=12)
    base(m,d)
    q=m.child(role='decor')
    q.pole(0,0,h+.033,h+.058,.055,PALE,n=10)
    q.pole(0,0,h-.308,h-.260,.066,STEEL,n=10)
    for s in ((-1,1) if style=='double' else (-1,)):
        # Triangulation de la crosse et prolongement supérieur plus fin.
        q.tube((0,0,h-.286),(s*1.428,0,h+.013),.045,GRIS,n=8,r2=.029)
        q.tube((0,0,h+.009),(s*1.043,0,h-.067),.016,GRIS,n=6)
        q.tube((s*1.267,0,h-.02),(s*1.462,0,h+.023),.041,STEEL,n=8)
        flat(q,s*1.631,h+.058)
        if flood:
            t=q.child(s*.37,0,h+.124,tip=24)
            t.box(0,0,0,.211,.152,.168,FONCE)
            t.box(0,-.077,0,.168,.008,.113,ECL,'light')
            q.tube((s*.37,0,h-.2),(s*.37,0,h+.092),.016,GRIS,n=6)
def projector(r):
    r.box(0,.0,0,.416,.125,.391,FONCE,r=.043,k=2)
    r.box(0,-.059,0,.399,.034,.379,GRIS,r=.033,k=2)
    r.box(0,-.08,0,.356,.023,.34,(183,185,173),'metal',r=.021,k=1)
    r.box(0,-.099,0,.263,.018,.221,ECL,'light',r=.014,k=1)
    r.box(0,.087,0,.273,.074,.294,CASE)
CASE=(67,72,73)
def crown(m,h,tip,count):
    """Hauteur et flèche lues indépendamment sur les six grappes de retours LiDAR."""
    m.stack(0,0,[(-.42,.258),(.056,.241),(.108,.214),(2.86,.193),(h-.6,.074),(h+.21,.068)],MAT,n=16)
    m.box(0,-.203,.8,.181,.036,.734,(132,134,132),r=.025)
    m.pole(0,0,.0,.081,.269,GRIS,n=16)
    q=m.child(role='decor')
    q.pole(0,0,2.65,2.712,.20,GRIS,n=16)
    q.pole(0,0,h-.33,h+.16,.094,GRIS,n=12)
    q.pole(0,0,h+.15,tip,.05,MAT,n=8,r2=.022)
    pts=np.column_stack([circle(24)*.836,np.full(24,h+.124)])
    q.path(pts,.034,GRIS,n=6,loop=True)
    for s in [-1,1]:
        q.tube((0,0,h+.127),(2.15*s,0,h+.127),.041,MAT,n=6,r2=.012)
        q.tube((0,.833*s,h+.125),(0,0,h+.125),.037,MAT,n=6)
        q.tube((.785*s,0,h+.124),(0,0,h-.286),.027,GRIS,n=6)
    for i in range(count):
        a=q.child(bearing=i*360/count+12)
        a.tube((0,-.824,h+.124),(0,-.824,h-.153),.023,GRIS,n=6)
        a.tube((0,-.824,h-.14),(0,-.957,h-.14),.022,GRIS,n=6)
        projector(a.child(0,-.966,h-.176,tip=61 if i%3 else 37))
def pale_mast(m):
    # Ancien support du câble de rive, armature blanche et petite crosse nue.
    h=10.667
    m.box(0,0,h/2-.172,.285,.264,h+.344,(207,197,174),'concrete')
    for x in [-.102,.102]:m.box(x,-.133,h*.5,.014,.014,h,(164,152,134),'concrete')
    m.box(0,0,h+.037,.297,.274,.087,(192,181,160),'metal',role='decor')
    m.pole(0,0,h+.074,h+.192,.044,STEEL,n=8,role='decor')
    m.path([(0,0,h-.29),(.386,0,h-.251),(.733,0,h+.048),(.91,0,h+.101),(1.122,0,h+.004)],.037,PALE,n=6,role='decor')
    # Câble détendu raccordé au premier fût du pont modélisé séparément.
    p=m.pos.copy();p[2]=180.47
    b=np.array([842796.17,6519150.28,178.79])
    pts=[]
    for f in np.linspace(0,1,18):
        pt=p*(1-f)+b*f
        pt[2]-=1.583*4*f*(1-f)
        pts.append(pt)
    m.scene.node([0,0,0]).path(pts,.018,(54,57,58),n=5)
def lamps(site):
    for key,az,h,kind in [
        ('WL54',198,7.77,'double'),('WL56',198,7.79,'double'),('WL62',198,8.26,'double'),
        ('WL65',198,7.86,'double'),('WL57',196,7.80,'single'),('WL64',195,7.86,'single'),
        ('WL71',197,8.02,'single'),('WL85',207,6.67,'single'),('WL89',204,6.7,'single'),
        ('EL22',197,6.62,'single'),('EL23',17,7.66,'single'),
        ('EL68',204,6.78,'single'),('EL77',205,7.65,'double'),('EL79',204,6.72,'single'),
        ('EL80',204,7.72,'single'),('EL86',205,7.67,'double'),
        ('EL56',112,7.64,'single'),('EL71',291,7.65,'single')]:
        m=site.pcrs(key,az,'luminaire',info=dict(variante=kind,h=h))
        simple(m,h,kind)
    for key,az,h,tip,n in [('EL46',186,185.67,188.43,8),('EL49',184,185.71,188.50,9),
        ('EL52',189,185.68,188.60,6),('EL55',185,185.57,188.18,7),
        ('EL64',184,185.53,187.40,9),('EL70',187,185.42,186.48,8)]:
        m=site.pcrs(key,az,'couronne',info={'sommet':tip,'couronne':h},
                    rx=-.12 if key=='EL55'else 0.,ry=-1.85 if key=='EL55'else 0.)
        crown(m,h-m.pos[2]+.06,tip-m.pos[2],n)
        if key=='EL49':plaques(m.az(287),'PLACE|ANTONIN JUTARD')
        if key=='EL64':plaques(m.az(299),'PLACE|RASPAIL')
    pale_mast(site.pcrs('WL79',31,'mât de rive'))

