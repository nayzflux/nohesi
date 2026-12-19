"""Vitrines et portes à hauteur de voiture. Aucune photographie de rue projetée au RDC."""
import numpy as np
from shapely.geometry import Polygon
from menuiseries import contour, profil, vitre, cercle, tone, BRONZE
from maillage import WHITE

# Tracé original de lettres bâton pour quelques activités publiques effectivement repérées.
# Aucune marque, aucun patronyme, aucune plaque d'immatriculation.
GLYPH={
 'A':['005A90','2353'],'B':['000A6A98765505','657382610000'],
 'C':['989A1A00008091'],'E':['9A0A0090','0565'],'F':['9A0A00','0565'],
 'H':['000A','909A','0595'],'I':['2A8A','5A50','2080'],
 'L':['0A0090'],'M':['000A569A90'],'P':['000A7A99866505'],
 'R':['000A7A99876505','5590'],'T':['0A9A','5A50'],'U':['0A0170909A'],
 'É':['9A0A0090','0565','4C7E']}
LABELS={('b16',0):'PHARMACIE',('b12',2):'TABAC',('b04',0):'CAFÉ',('g16s',1):'PHARMACIE'}

def lettres(m,label,x,y,z,width,height,c):
    h=min(height,width/(.91*len(label)));a=.72*h
    x=x-len(label)*a*.655+a*.15
    for ch in label:
        for path in GLYPH[ch]:
            pts=[(x+a*int(path[i],16)/9,y+h*(int(path[i+1],16)*.1-.50)) for i in range(0,len(path),2)]
            for p,q in zip(pts,pts[1:]):m.beam(*p,*q,z,h*.093,c,'metal',True)
        x+=1.31*a

def auvent(m,l,r,b,h,col):
    # Monture à projection. Bandeaux, toile en lés, ourlet et tirants latéraux.
    y0=h-.045;y1=max(b+2.42,y0-.65)
    if y1>=y0-.14:return
    d=1.38 if r-l>3 else 1.14
    n=max(1,int((r-l)/.84));s=m.soup('paint')
    for j in range(n):
        x=l+(r-l)*j/n;u=l+(r-l)*(j+1)/n
        t=tone(col,.98 if j%2==0 else 1.015)
        a,b,c,e=(x,y1,d),(u,y1,d),(u,y0,.20),(x,y0,.20)
        s.quad(a,b,c,e,t);s.quad(a,e,c,b,tone(t,.72))
        m.box(x,y1-.143,d-.018,u,y1+.004,d+.014,t,'paint',back=True)
        for k in range(3):
            cx=x+(u-x)*(k+.5)/3
            w=(u-x)/6
            m.relief([(cx-w,y1-.12),(cx-w*.76,y1-.185),(cx,y1-.207),(cx+w*.76,y1-.185),
                      (cx+w,y1-.12)],d-.018,d+.011,t,'paint')
    for x in (l+.041,r-.041):
        m.box(x-.015,y1-.025,.01,x+.015,y1+.023,d-.006,'3a3532','metal',back=True)
        m.box(x-.049,y1-.096,.019,x+.049,y0+.045,.18,'655848','metal')
    m.scene.counter['auvents']+=1

def porte(m,x0,b,x1,h,rise,col):
    # Porte palière à deux vantaux, partie pleine et imposte vitrée. Aucun hall.
    cx=(x0+x1)/2; w=x1-x0
    z=min(h-max(.23,rise),max(b+2.32,h-.67))
    m.box(x0,b,-.206,x1,z,-.139,col,'wood','barrier')
    for l,r in [(x0,cx),(cx,x1)]:
        m.box(l+.025,b,-.144,l+.091,z,-.085,tone(col,1.10),'wood')
        m.box(r-.083,b,-.144,r-.021,z,-.083,tone(col,1.11),'wood')
        for y in [b+.20,b+.91,z-.15]:
            m.box(l+.04,y-.045,-.141,r-.04,y+.045,-.087,tone(col,1.09),'wood')
        for bot,top in [(b+.29,b+.83),(b+1.01,z-.235)]:
            if r-l>.35 and top-bot>.13:
                profil(m,l+.142,bot+.043,r-.142,top-.043,0,.045,-.14,-.095,tone(col,.81),'wood')
                m.box(l+.15,bot+.056,-.137,r-.15,top-.056,-.113,tone(col,1.06),'wood')
    m.box(cx-.036,b,-.15,cx+.036,z,-.075,tone(col,.89),'wood')
    m.box(x0-.018,z-.028,-.166,x1+.018,z+.043,-.055,tone(col,1.13),'wood')
    if h-z>.33:
        vitre(m,x0,z,x1,h,rise,-.169,col,role='barrier',wide=True)
        for x in np.linspace(x0+.12,x1-.12,max(3,int(w/.145))):
            m.beam(x,z+.03,x,h-rise-.047,-.067,.023,'35322c')
    else:m.panel(Polygon(contour(x0,z-.01,x1,h,rise)),-.144,col,'wood','barrier')
    for x in (cx-.092,cx+.092):
        m.box(x-.022,b+1.09,-.091,x+.022,b+1.32,-.027,BRONZE,'metal',back=True)
        cercle(m,x,b+1.19,.041,-.021,'b39056',10,mat='metal')
    m.box(x1+.031,b+1.11,.025,x1+.154,b+1.52,.092,'6d5f4e','metal')
    for j in range(5):m.box(x1+.056,b+1.16+j*.05,.091,x1+.127,b+1.183+j*.05,.103,'dbc699','metal')
    m.scene.counter['portes']+=1

def croix(m,x,y):
    # Potence et croix de pharmacie à deux faces, dans le sens de circulation.
    m.box(x-.05,y-.12,.0,x+.05,y+.10,.55,'43453e','metal',back=True)
    for dx,dy,z,ds in [(.09,.49,.185,0),(.09,.18,.49,0),(.106,.438,.133,1),(.106,.128,.441,1)]:
        m.box(x-dx,y-dy,.77-z,x+dx,y+dy,.77+z,'3ea056' if ds else '3b4844','metal',back=True)
    # Symbole mural assorti visible de face.
    m.box(x-.12,y-.34,.17,x+.12,y+.34,.229,'48985e','paint')
    m.box(x-.34,y-.12,.17,x+.34,y+.12,.230,'48985e','paint')

def seuil(x,sol,L):
    return float(np.interp(x,np.linspace(.025,.975,len(sol))*L,sol))

def panneau(m,l,r,y0,y1,style,col,label):
    tint=tone(col,.76)
    m.box(l,y0,.001,r,y1,.166,col,'paint')
    m.box(l-.025,y1-.048,.014,r+.025,y1+.012,.22,tone(col,1.14),'metal')
    m.box(l,y0-.035,.008,r,y0+.014,.211,tint,'metal')
    cx=(l+r)/2;y=(y0+y1)/2;h=y1-y0
    if style=='ovale':
        ry=min(.43,.58*h) if not label else .439
        rx=min((r-l)*.44,1.24)
        cercle(m,cx,y,rx,.211,'813633',28,mat='paint',ratio=ry/rx)
        cercle(m,cx,y,rx,.238,'c6a579',28,.066,'metal',ratio=ry/rx)
    if label:
        lettres(m,label,cx,y,.269,r-l-.22,min(.45,.65*h),'eadcbb')
    elif style=='noire':
        m.box(cx-.31,y-.029,.167,cx+.31,y+.029,.21,'ad483c','paint')
        for x in (l+.12,r-.12):
            m.box(x-.037,y0-.55,.143,x+.037,y1-.088,.231,'b2433d','paint')
    else:
        # Frise simple, ton sur ton. Les marques commerciales ne sont pas projetées.
        for z in [y0+.08,y1-.10]:
            m.beam(l+.08,z,r-.08,z,.174,.017,tone(col,1.28))
        if style=='banque':
            for j in range(3):
                x=cx-.27+j*.269
                m.beam(x-.19,y-.113,x+.1,y+.137,.186,.045,'b4a386','metal',True)
    if style in ('pharmacie','vitrine','magasin') and r-l>3.9:
        for x in np.linspace(l+.56,r-.56,max(2,int((r-l)/3.45))):
            m.box(x-.023,y1-.084,.12,x+.023,y1-.032,.42,'403d39','metal',back=True)
            m.box(x-.102,y1-.14,.355,x+.102,y1-.061,.485,'584f46','metal',back=True)
            m.box(x-.066,y1-.146,.381,x+.066,y1-.132,.466,'f0d7aa','paint',back=True)

def devantures(m,plan,sol):
    """Le profil sol, échantillonné devant le mur, est relatif à la cote m.base."""
    sy=m.H/500;sx=m.L/400
    top=m.H-sy*plan['rdc'] if plan['rows'] else m.H-.07
    for k,s in enumerate(plan['shops']):
        l=max(.035,s['l']*sx);r=min(m.L-.035,s['r']*sx)
        style=s['style'];col=s['tone'];n=s['n'];porte_privee=style=='porte'
        arc=style=='arcade'
        if r-l<.6:continue
        y1=top-.04
        frise=.09 if porte_privee or arc else min(.78,max(.31,.142*y1))
        if style=='ovale':frise=.85
        h=y1-frise
        fond=plan['stone'];largeur=(r-l)/n
        selframe=col if not arc else tone(fond,.83)
        interv=min(.29,largeur*.118) if arc else min(.143,largeur*.092)
        if porte_privee:interv=.098
        success=0
        for j in range(n):
            x0=l+j*largeur+interv;x1=l+(j+1)*largeur-interv
            if x1-x0<.50:continue
            base=min(seuil(x0,sol,m.L),seuil(x1,sol,m.L))-.154
            # Découpe plus basse que le trottoir, et au-dessus du pied de la coque.
            base=max(base,m.shape.bounds[1]+.021)
            if h-base<1.53:continue
            rise=min(.474*(x1-x0),.44*h) if arc else .224 if s['arch'] else 0
            points=contour(x0,base,x1,h,rise,12)
            if not m.cut(Polygon(points)):
                m.scene.counter['devantures_non_compatibles']+=1
                m.cuts.append(('rdc',k,j));continue
            success+=1
            m.skirt(points,.002,-.224,tone(fond,.67),'stone','barrier')
            profil(m,x0,base,x1,h,rise,.135 if arc else .088,-.005,.124 if arc else .088,
                   tone(fond,.98) if porte_privee or arc else col,'stone' if arc or porte_privee else 'metal',12)
            if porte_privee:
                porte(m,x0,base,x1,h,rise,col)
                if h+.19<top:
                    m.box(x0-.22,h+.11,.012,x1+.22,h+.215,.22,tone(fond,.95))
                continue
            # Vitrage en retrait et cadres de devanture, sans plan de vitrine copié d'une photo.
            entry=(n<=2 or j==n//2)
            offset=.046 if entry else .28
            lower=base+offset
            if offset>.06:
                m.box(x0,base,-.19,x1,lower,-.082,tone(col,.87),'metal','barrier')
                m.box(x0,lower-.049,-.12,x1,lower+.024,.049,tone(col,1.11),'metal')
            vitre(m,x0,lower,x1,h,rise,-.167,tone(col,.91),role='barrier',wide=True)
            if entry:
                x=(x0+x1)/2
                if x1-x0>1.8:
                    m.box(x-.032,lower,-.19,x+.032,h-rise,-.082,col,'metal')
                q=min(x1-.13,x+.145)
                m.box(q-.019,base+.95,-.151,q+.019,base+1.61,-.028,'bcaf94','metal',back=True)
                m.box(x0,lower-.02,-.173,x1,lower+.06,.075,tone(col,.82),'metal','barrier')
            if not arc:
                for x in (x0-.072,x1+.072):
                    m.box(x-.061,base,-.004,x+.061,h,.12,selframe,'metal')
                    m.box(x-.075,base,-.006,x+.075,base+.32,.151,tone(selframe,.70),'metal')
            if style=='banque':
                y=base+1.46
                m.box(x0+.044,y-.041,-.123,x1-.044,y+.044,-.107,'b9b9ae','paint')
        if success:
            m.nshops+=1;m.scene.counter['groupes_rdc']+=1;m.scene.counter['baies_rdc']+=success
            if not porte_privee and not arc:
                panneau(m,l,r,h,y1,style,col,LABELS.get((m.w['tag'],k)))
            if s['awning']:auvent(m,l,r,max(sol),h+.025,s['awning'])
            if style=='pharmacie':croix(m,l+.38*(r-l),y1+.82)
    # Petits jours du demi-étage au-dessus des vitrines du n°5.
    for a,b in plan.get('entresol',[]):
        for j in range(3):
            x0=sx*(a+(b-a)*j/3)+.09;x1=sx*(a+(b-a)*(j+1)/3)-.09
            lower=top+.23;upper=m.H*(1-359/500)
            poly=contour(x0,lower,x1,upper)
            if m.cut(Polygon(poly)):
                m.skirt(poly,.0,-.17,'827466')
                vitre(m,x0,lower,x1,upper,0.,-.16,'766c5b',moderne=True)
                m.scene.counter['jours_entresol']+=1
