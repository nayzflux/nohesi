"""Menuiseries extérieures, embrasures, garde-corps et balcons.
Le vitrage n'est qu'une surface UV. Le relief intérieur est simulé en matériau UE.
"""
import math
import numpy as np
from shapely.geometry import Polygon, box as zone
from maillage import rgb, tone, WHITE

IRON='313334'
BRONZE='755b3b'

def contour(x0,y0,x1,y1,rise=0.,n=8):
    if rise<=0:return [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    x=(x0+x1)/2;w=(x1-x0)/2;rise=min(rise,w)
    r=(w*w+rise*rise)/(2*rise)
    a=math.asin(min(w/r,1.))
    return [(x0,y0),(x1,y0)]+[(x+r*math.sin(a*(1-2*j/n)),y1-r+r*math.cos(a*(1-2*j/n))) for j in range(n+1)]

def bord(m,a,b,da,db,c,mat='stone',role='decor'):
    if len(a)!=len(b):raise ValueError('Courbes incompatibles')
    s=m.soup(mat,role)
    for i in range(len(a)):
        j=(i+1)%len(a)
        s.quad((*a[i],da),(*a[j],da),(*b[j],db),(*b[i],db),c)

def profil(m,x0,y0,x1,y1,rise,width,d0,d1,c,mat='stone',steps=8):
    outside=contour(x0-width,y0-width,x1+width,y1+width,rise,steps)
    inside=contour(x0,y0,x1,y1,rise,steps)
    m.skirt(outside,d0,d1,tone(c,.87),mat)
    bord(m,outside,inside,d1,d1,c,mat)
    m.skirt(inside,d1,d0,tone(c,.79),mat)

def triangle(m,x,y,width,h,d,c):
    # Tympan, larmier rampant et base moulurée.
    half=width*.5
    m.relief([(x-half,y),(x+half,y),(x,y+h)],.01,d,tone(c,.94))
    m.box(x-half-.045,y-.08,.01,x+half+.045,y+.014,d+.052,c)
    m.beam(x-half-.01,y,x,y+h,d+.04,.07,tone(c,1.03),'stone',True)
    m.beam(x,y+h,x+half+.01,y,d+.04,.07,tone(c,1.03),'stone',True)

def cercle(m,x,y,rayon,d,c,n=16,b=0.,mat='stone',ratio=1.):
    def ring(r):
        return [(x+r*math.cos(j*math.tau/n),y+ratio*r*math.sin(j*math.tau/n)) for j in range(n)]
    if b>0:bord(m,ring(rayon),ring(rayon-b),d,d-.018,c,mat)
    else:m.panel(Polygon(ring(rayon)),d,c,mat)

def rambarde(m,l,r,bottom,top,d,metal=IRON,large=False,pattern=0):
    """Ferronnerie lyonnaise. Barreaux, lisses, arabesques et retours du balcon."""
    tint=tone(metal,1.22)
    low=bottom+.08;high=top-.09
    m.box(l,top-.037,d-.029,r,top+.006,d+.031,tint,'metal',back=True)
    for z in [low,high]:
        m.box(l,z-.018,d-.013,r,z+.018,d+.013,metal,'metal',back=True)
    for x in (l,r):m.box(x-.023,bottom,d-.02,x+.023,top,d+.02,metal,'metal',back=True)
    n=max(3,round((r-l)/.145))
    delta=(r-l)/n
    for i in range(1,n):
        x=l+i*delta
        m.beam(x,bottom,x,top,d+.013,.018,metal)
        if i%2==1 and i<n:
            z=(low+high)*.5
            w=min(.045,(r-l)/n*.36)
            if large:
                # Rosaces, à plat sur les grilles, pour garder les petits vides translucides.
                rad=min(delta*.64,.079)
                cercle(m,x,z,rad,d+.03,tint,10,.015,'metal',ratio=2.2)
                for q in (-1,1):
                    m.beam(x,z+q*.17,x+q*.07,z+q*.27,d+.024,.017,metal)
            elif pattern%3==0:
                m.beam(x,low+.02,x+delta,high-.02,d+.018,.014,metal)
                m.beam(x+delta,low+.02,x,high-.02,d+.018,.014,metal)
            else:
                m.beam(x-w,z,x,z+.105,d+.018,.015,metal)
                m.beam(x,z+.105,x+w,z,d+.018,.015,metal)
                m.beam(x+w,z,x,z-.105,d+.018,.015,metal)
                m.beam(x,z-.105,x-w,z,d+.018,.015,metal)
    if large:
        for x in [l,r]:
            for y in [low,high,top]:
                m.box(x-.022,y-.018,-.015,x+.022,y+.018,d+.02,metal,'metal',back=True)
            count=max(1,round(d/.145))
            for j in range(1,count):
                v=j*d/count
                m.box(x-.011,bottom,v-.011,x+.011,top,v+.011,metal,'metal',back=True)

def balcon(m,l,r,bottom,c,moderne=False):
    depth=1.05 if moderne else .90
    l=max(.065,l);r=min(m.L-.065,r)
    z=bottom-.06
    m.box(l,z-.195,-.06,r,z,depth,c,'concrete' if moderne else 'stone')
    m.box(l-.03,z-.063,.01,r+.03,z+.015,depth+.07,tone(c,1.06),'stone')
    # Consoles en pierre, en retrait de la face des dalles.
    if not moderne:
        for x in np.linspace(l+.24,r-.24,max(2,round((r-l)/1.8)+1)):
            for k,(b,d) in enumerate([(.64,.21),(.49,.34),(.39,.50),(.30,.64)]):
                m.box(x-.105,z-b,.0,x+.105,z-.197,d,tone(c,.87+.025*k))
    rambarde(m,l+.045,r-.045,z,z+1.01,depth-.03,'37393a',large=True)
    m.scene.counter['balcons']+=1

def vitre(m,x0,y0,x1,y1,rise,d,col,rame=True,moderne=False,role='decor',wide=False):
    """Vitrage complet 0…1, y descendant, même pour les baies cintrées."""
    fw=.067 if not wide else .076
    mat='metal' if moderne or wide else 'wood'
    if min(x1-x0,y1-y0)<.31:return
    steps=8 if not wide else 12
    if rame:profil(m,x0+fw,y0+fw,x1-fw,y1-fw,rise,fw,d-.026,d+.042,col,mat,steps)
    shape=Polygon(contour(x0+fw*.96,y0+fw*.96,x1-fw*.96,y1-fw*.96,rise,steps))
    m.panel(shape,d,WHITE,'glass',role)
    m.scene.counter['vitrages']+=1
    # Meneaux, petits bois et traverses.
    x=.5*(x0+x1); h=y1-y0
    if not wide and x1-x0>.82:
        m.box(x-.028,y0+.03,d-.009,x+.028,y1-.032,d+.049,col,mat)
    if wide and x1-x0>2.45:
        for j in range(1,math.ceil((x1-x0)/1.7)):
            q=x0+j*(x1-x0)/math.ceil((x1-x0)/1.7)
            m.box(q-.03,y0+.03,d-.008,q+.03,y1-.04-rise,d+.045,col,mat)
    if h>1.32 and not moderne:
        bar=y1-max(.47,rise+.12) if not wide else max(y0+1.96,y1-max(.74,rise+.12))
        if bar<y1-.14:
            m.box(x0+.032,bar-.028,d-.009,x1-.032,bar+.028,d+.045,col,mat)
        if not wide and h>2.12 and (m.nwindows%4 in (0,3)):
            for z in (y0+.62,y0+1.16):
                if z<bar-.25:m.beam(x0+.03,z,x1-.03,z,d+.03,.026,col,mat)
    if wide and rise>.37:
        for j in (1,2,3,4,5):
            a=math.pi*j/6
            m.beam(x,y1-rise,x+math.cos(a)*(x1-x0)*.46,y1-rise+math.sin(a)*(rise-.05),d+.048,.033,col,mat)

def store(m,x0,y0,x1,y1,c,level):
    if not level:return
    # Lames métalliques d'un store extérieur. Aucun volume de pièce derrière.
    yt=y1-.055
    ratio={1:.94,2:.37,3:.64}.get(int(level),.20)
    yb=yt-ratio*(yt-y0)
    m.box(x0+.02,yb,-.138,x1-.02,yt,-.103,c,'paint')
    for y in np.arange(yb+.091,yt,.099):
        m.beam(x0+.04,y,x1-.04,y,-.101,.010,tone(c,.74),'metal')
    m.box(x0+.018,yb-.024,-.128,x1-.018,yb+.025,-.087,tone(c,.76),'metal')
    m.scene.counter['stores']+=1

def window(m,x0,y0,x1,y1,row,col,profile,ir,j,balcony=False):
    w=x1-x0;h=y1-y0;x=(x0+x1)*.5
    if min(w,h)<.29:return False
    form=row['form'];style=row['style'];moderne=profile.get('moderne',False)
    rise={'A':w*.5,'C':min(.16,w*.105),'D':min(.085,w*.075)}.get(form,0.)
    pts=contour(x0,y0,x1,y1,rise)
    if not m.cut(Polygon(pts)):return False
    m.nwindows+=1;m.scene.counter['fenetres']+=1
    c=profile['stone'];c0=tone(c,.90)
    # Retour jusqu'au plan des huisseries.
    m.skirt(pts,.001,-.207,tone(c,.76),'stone')
    vitre(m,x0,y0,x1,y1,rise,-.197,col,moderne=moderne)
    blinds=row.get('blinds','')
    state=int(blinds[j]) if j<len(blinds) else 0
    if not blinds and form!='D' and h>1.1 and (m.nwindows*19+len(m.b['id'])+int(m.L))%21==3:state=2
    if state:
        store(m,x0,y0,x1,y1-rise,'a69883' if col!='6e5542' else '685749',state)
    if style=='oeil':
        profil(m,x0,y0,x1,y1,rise,.068,-.01,.026,c0)
        return True
    if not moderne:
        stone_width=.105 if form!='D' else .155
        profil(m,x0,y0,x1,y1,rise,stone_width,-.011,.052,c0)
        m.box(x0-.134,y0-.086,-.043,x1+.134,y0+.012,.167,tone(c,1.02))
        # Lambrequins en tôle, fréquents à Lyon.
        if h>1.48 and form!='A' and profile.get('lambrequin',True) and not state:
            cap=y1-rise-.06
            tint='635d52' if (ir+j)%5 else '847967'
            m.box(x0,cap-.052,-.102,x1,cap+.041,-.044,tint,'metal')
            l=max(5,round(w/.105))
            for i in range(l):
                xi=x0+(i+.5)*w/l
                dd=min(.044,.36*w/l)
                m.soup('metal').add((xi-dd,cap-.05,-.045,xi,cap-.112,-.045,xi+dd,cap-.05,-.045),
                                    (0,1,2),tint)
        if style in ('table','fronton','cle') or form=='D':
            z=y1+.119;lc=tone(c,.98)
            m.box(x0-.165,z-.049,-.015,x1+.165,z+.031,.147,lc)
            if style=='table':
                m.box(x0-.208,z+.031,.004,x1+.208,z+.088,.216,tone(c,1.06))
        if style=='cle':
            m.relief([(x-.073,y1-.005),(x+.073,y1-.005),(x+.138,y1+.235),(x-.138,y1+.235)],
                     .002,.146,lc)
        if style=='fronton' or (ir,j) in profile.get('frontons',[]):
            triangle(m,x,y1+.19,w+.36,.28,.145,c)
        if form=='D':
            # Volume des joues et du fronton de la lucarne.
            for xi in (x0-.143,x1+.143):
                m.box(xi-.084,y0-.11,-.02,xi+.084,y1+.181,.174,tone(c,.96))
            arc=contour(x0-.244,y1-.10,x1+.244,y1+.35,.25,8)[2:]
            ext=contour(x0-.257,y1-.12,x1+.257,y1+.421,.25,8)[2:]
            for a,b,p,q in zip(arc,arc[1:],ext,ext[1:]):
                m.soup('stone').quad((*p,.214),(*q,.214),(*b,.214),(*a,.214),c)
                m.soup('stone').quad((*p,-.25),(*q,-.25),(*q,.214),(*p,.214),tone(c,.94))
    else:
        profil(m,x0,y0,x1,y1,rise,.07,-.01,.042,'cbbfac','concrete')
        m.box(x0-.08,y0-.08,-.01,x1+.08,y0,.10,'d8cab6','concrete')
    if row['rail'] and not balcony and h>.79:
        rail=.53 if h<2.1 else .68
        rambarde(m,x0-.04,x1+.04,y0+.03,y0+rail,.137,pattern=ir)
        m.scene.counter['garde_corps']+=1
    return True

def fenetres(m,profile):
    sx=m.L/400;sy=m.H/500
    positions={}
    for ir,row in enumerate(profile['rows']):
        centres=row['xs'] or profile['xs']
        for j,u in enumerate(centres):
            jamb=row['width']*sx*.5
            x0=max(.13,sx*u-jamb);x1=min(m.L-.13,sx*u+jamb)
            bottom=m.H-sy*row['b'];top=m.H-sy*row['t']
            if m.H-top<1.6:
                q=m.shape.intersection(zone(x0-.025,m.H-3.,x1+.025,m.H+.1))
                if not q.is_empty:
                    # Quand l'égout est incliné, respecter l'arête la plus basse.
                    for x in (x0-.025,x1+.025):
                        section=m.shape.intersection(zone(x-.01,m.H-3.,x+.01,m.H+.1))
                        if not section.is_empty:top=min(top,section.bounds[3]-.084)
            if top-bottom<.40:bottom=min(bottom,top-.41)
            covered=any(a==ir and b<=j<=c for a,b,c in profile.get('balconies',[]))
            col=('ccc4b4','dbd4c5','9f978b','b3ab9e','c6bda8','80786e')[(j*19+ir*5+int(m.L*31))%6]
            if profile.get('moderne'):col='a9a397'
            if window(m,x0,bottom,x1,top,row,col,profile,ir,j,covered):
                positions[ir,j]=(x0,x1,bottom,top)
            else:
                m.scene.counter['baies_non_compatibles']+=1
                m.cuts.append((ir,j))
    for ir,j,k in profile.get('balconies',[]):
        if (ir,j) in positions and (ir,k) in positions:
            l,_,y,_=positions[ir,j];r=positions[ir,k][1]
            balcon(m,l-.30,r+.30,y,profile['stone'],profile.get('moderne',False))
    return positions
