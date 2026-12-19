"""Ferronnerie, corbeilles, bancs et points d'eau sur les parties hautes."""
import numpy as np
from survey import street,O
from volume import *
from panneaux import line
from lampes import simple
INK=(47,53,55)
OLD=(47,59,57)
CLIP=(172,172,167)
BAND=(211,205,185)
RED=(151,43,38)
def post(m,cap=False):
    # Fût simple à pied renforcé et tête réfléchissante, diamètre 60 à 70 mm.
    m.stack(0,0,[(-.20,.039),(.04,.039),(.073,.033),(.91,.029),(.976,.027)],INK,n=8)
    m.pole(0,0,.905,.974,.03,BAND if cap else STEEL,'paint',n=8,role='decor')
    m.pole(0,0,.974,.993,.027,CLIP if cap else INK,n=8,r2=.017,role='decor')
def grille(site,a,b):
    # La grille lyonnaise à croisillons est posée entre des couples existants.
    m=site.scene.node(a)
    dz=b[2]-a[2];w,h=(b-a)[:2]
    for z in [.109,.843]:
        m.tube((0,0,z),(w,h,z+dz),.017,OLD,n=6)
    m.tube((0,0,.112),(w,h,dz+.847),.009,OLD,n=5)
    m.tube((0,0,.847),(w,h,dz+.112),.009,OLD,n=5)
def rails(site):
    reg={}
    for i,(_,_,x,y,p) in street().items():
        if not i.startswith('WP'):continue
        row=None;t=None
        if 667.<x<724 and abs(y-(198.56-(x-684)*.389))<1.10:row='Bellecour';t=x
        if 114<y<171 and abs(x-(732.8+(y-169)*.435))<.75:row='Gailleton';t=y
        if not row:continue
        n=site.pcrs(i,180,'grille',role='decor')
        reg.setdefault(row,[]).append((t,i,n.pos))
    for group in reg.values():
        group.sort()
        retained=set()
        for (_,i,a),(_,j,b)in zip(group,group[1:]):
            dist=np.linalg.norm(a-b)
            if 1.02<dist<1.53:
                grille(site,a,b)
                retained.update([i,j])
        for _,k,pt in group:
            if k in retained:
                site.scene.node(pt).tube((0,0,-.13),(0,0,.843),.024,OLD,n=6)
            else:
                site.items[k].update(type='potelet de grille')
                post(site.scene.node(pt))
def posts(site):
    selected={'W':[153,158,163,171,173,175,177,182,185,190,191,192,193,195,196,197,199,200,201,
                      203,204,205,207,208,211,214,216,227,228,230,231],
              'E':[244,250,257,263,266,268,269,272,274,278,279,283,285,287,288,289,296,297,
                      306,309,315,319,322,325,328,331,334,335,338,341,343,345,346,347,348,349,350,351,352,354,357]}
    # Support vélo à proximité de l'îlot nord. Les potelets sont en retrait du nez de bordure.
    for side,items in selected.items():
        for number in items:
            key=side+'P'+str(number)
            if key in site.items:continue
            _,_,x,y,p=street()[key]
            if site.land.sample(x,y)[1]=='chaussees':continue
            if any((item['E']-O[0]-x)**2+(item['N']-O[1]-y)**2<.24**2 for item in site.items.values()):continue
            m=site.pcrs(key,180,'potelet')
            post(m,number in [153,158,163,171,173,175,177,182,185,190,191,192,193,214,216,227,228,230,231])
    # Petits alignements visibles en 2026 à la traversée de la place Raspail.
    for i,(x,y)in enumerate([(1096.36,44.72),(1095.15,42.71),(1095.82,44.96),(1094.86,43.53),
            (1097.19,52.51),(1095.82,53.01),(1094.73,53.53),(1085.93,38.39),(1084.67,39.00)]):
        if site.land.sample(x,y)[1]!='trottoirs':continue
        post(site.place('Raspail-'+str(i),x,y,180,'potelet','Position estimée sur vues IGN 2026',role='barrier'))
def litter(m):
    # Corbeille à barreaudage vertical, anneau et sac sombre en retrait.
    m.stack(0,0,[(-.102,.141),(.04,.146),(.068,.142)],INK,n=12)
    m.stack(0,0,[(.073,.121),(.683,.176),(.733,.189)],(67,78,79),'metal',n=14)
    m.stack(0,0,[(.055,.16),(.079,.162)],INK,n=12)
    t=m.child(role='decor')
    for i in range(13):
        a,b=circle(13)[i]
        t.tube((a*.152,b*.152,.067),(a*.223,b*.223,.839),.009,OLD,n=5,cap=(False,False))
    t.stack(0,0,[(.795,.216),(.821,.232),(.848,.225),(.848,.195),(.811,.192)],OLD,n=16,cap=(False,False))
    t.pole(0,0,.714,.753,.185,(34,38,38),n=14)
def seat(m,wide=1.99):
    m.box(0,0,.158,wide-.071,.365,.50,(167,157,142),'stone')
    m.box(0,0,.392,wide,.435,.076,(198,188,171),'stone',r=.023)
    m.box(0,0,.071,wide-.052,.384,.055,(126,120,112),'stone')
def hydrant(m):
    m.stack(0,0,[(-.164,.136),(.105,.136),(.135,.115),(.682,.115),(.741,.126),(.78,.117)],RED,'paint',n=12)
    m.stack(0,0,[(.778,.13),(.795,.133),(.858,.098),(.891,.039)],(185,52,43),'paint',n=12)
    m.pole(0,0,.738,.766,.136,BAND,'paint',n=12)
    m.pole(0,0,.875,.929,.035,STEEL,n=6)
    for x in [-1,1]:
        m.tube((x*.077,0,.535),(x*.19,0,.535),.071,RED,'paint',n=10)
        m.tube((x*.17,0,.535),(x*.214,0,.535),.076,PALE,n=10)
    m.tube((0,-.196,.458),(0,-.064,.458),.091,STEEL,n=12)
def fountain(m):
    color=(65,89,85)
    m.stack(0,0,[(-.15,.187),(.064,.207),(.111,.162),(.747,.126),(.941,.121),(1.003,.06)],color,n=12)
    m.stack(0,0,[(.775,.139),(.825,.151),(.852,.132)],STEEL,n=12)
    m.tube((0,-.085,.82),(0,-.216,.82),.028,PALE,n=8)
    m.tube((0,-.216,.82),(0,-.216,.762),.027,PALE,n=8)
    m.box(0,-.355,.019,.455,.379,.042,STEEL)
    for x in np.linspace(-.19,.19,7):m.box(x,-.355,.041,.018,.327,.005,BLACK)
def furniture(site):
    rails(site);posts(site)
    for key in ['WH6','WH7','EH4','EH5']:hydrant(site.pcrs(key,205,'poteau incendie'))
    fountain(site.pcrs('ET1',222,'fontaine'))
    # Les trois premiers sont mesurés dans les retours LiDAR à 30–42 cm du sol.
    for i,(x,y,b,w) in enumerate([(765.78,199.39,202,1.98),(770.46,197.53,201,1.98),
          (774.56,195.86,198,2.0),(789.04,150.94,327,1.82),(782.68,151.26,330,1.95)]):
        seat(site.place('Assise-'+str(i+1),x,y,b,'banc de pierre','LiDAR et IGN'if i<3 else 'Position estimée sur vues IGN',role='barrier'),w)
    for i,(x,y)in enumerate([(731.48,192.65),(705.39,190.61),(786.45,189.38),
          (1062.28,69.52),(1052.42,93.1),(1056.85,78.31),(1034.08,84.67),
          (1094.31,54.64),(1092.68,31.43),(1186.02,14.95)]):
        if site.land.sample(x,y)[1]=='trottoirs':
            litter(site.place('Corbeille-'+str(i+1),x,y,190,'corbeille','Vues IGN, position interprétée',role='barrier'))
    for i in ['EL74','EL76','EL82','EL85']:
        if i not in site.items:
            simple(site.pcrs(i,111 if i!='EL85' else 291,'luminaire'),7.72,'single')

