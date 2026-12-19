"""Motifs de la façade du quai, dimensions et pas en mètres. Les ponctuels demeurent interprétés."""
from atelier import *

def dalle(P,l,r,z,h,d,baies,c=PIERRE,role='decor'):
 poly=sh.box(l,z,r,h)
 if baies:poly=poly.difference(sh.union_all([sh.Polygon(k)for k in baies]))
 P.plane(poly,d,c,'stone',role)
 return poly

def cavet(P,l,r,z,d,hauteur=.2,saillie=.19,c=CRAIE):
 P.moulure(l,r,[(z,d-.03),(z,d+.03),(z+.21*hauteur,d+.05),
  (z+.61*hauteur,d+saillie*.72),(z+.68*hauteur,d+saillie),
  (z+hauteur,d+saillie),(z+hauteur,d-.03)],c)

def corniche(P,l,r,z,d=0,h=1.86,s=1.08,dents=True,large=False):
 # z est la cote supérieure du larmier
 profil=[(0,-.08),(0,.03),(.067,.10),(.085,.18),(.135,.18),(.155,.22),
  (.188,.22),(.19,.13),(.44,.13),(.45,.22),(.5,.23),(.51,.28),(.56,.33),
  (.7,.33),(.76,.64),(.765,.79),(.81,.8),(.83,.88),(.927,.88),(.952,.99),
  (1,.99),(1,-.08)]
 P.moulure(l,r,[(z+h*(a-1),d+v*s) for a,v in profil],CRAIE)
 if dents:
  n=max(1,round((r-l)/(.55 if large else .44)))
  w=(r-l)/n*.22
  for x in np.linspace(l+w*2.15,r-w*2.15,n):
   P.bloc(x-w,x+w,z-h*.445,z-h*.215,d+.28*s,d+.722*s,nuance(PIERRE,.98))
 P.bloc(l-.02,r+.02,z-.008,z+.037,d-.09,d+1.02*s,ZINC,'metal')
def cordon(P,l,r,z,d=.0,h=1.19,c=TAILLE,saillie=.26):
 # bandeau séparant le soubassement et l'étage noble
 P.moulure(l,r,[(z,d-.22),(z,d+.07),(z+.09,d+.12),(z+.14,d+saillie),
  (z+.23,d+saillie),(z+.26,d+.10),(z+h-.13,d+.1),
  (z+h-.08,d+saillie*.7),(z+h,d+saillie*.7),(z+h,d-.22)],c)
def joints(P,l,r,z,h,d,baies):
 # Les joints rayonnent autour de l'extrados et rejoignent les assises horizontales.
 # La petite lèvre en saillie et la ligne de fond reproduisent un chanfrein au soleil rasant.
 arcs=[k for k in baies if k[-1]]
 step=.42
 for j,top in enumerate(np.arange(h-.22,z+.8,-step)):
  for l1,r1 in [(l,r)]:
   spans=[(l1,r1)]
   for x,w,base,haut,arc in baies:
    if top>haut+.02 and not arc:continue
    centre=haut-w/2
    ex=w/2
    if arc and top>centre:
     # Le joint oblique se prolonge exactement jusqu'au lit de pierre horizontal.
     R=h-centre-.13
     ex=sqrt(max(.01,R*R-(top-centre)**2))
     for s in (-1,1):
      ligne(P,[(x+s*ex*w/(2*R),centre+(top-centre)*w/(2*R)),
       (x+s*ex,top-.009)],d+.013,.039,JOINT)
    if base>top:continue
    a=x-ex;b=x+ex
    spans=[v for lo,hi in spans for v in [(lo,min(hi,a)),(max(lo,b),hi)] if v[1]-v[0]>.018]
   for lo,hi in spans:
    P.reglet(lo,hi,top-.026,top+.011,d+.007,JOINT)
    P.reglet(lo,hi,top-.048,top-.026,d+.007,IVOIRE)


def refend(P,l,r,z,h,d,step=.4):
 P.bloc(l,r,z,h,d-.055,d+.118,TAILLE)
 for y in np.arange(h-step,z+.2,-step):
  P.reglet(l,r,y-.04,y+.012,d+.126,JOINT)
  P.reglet(l,r,y-.058,y-.04,d+.126,IVOIRE)

def ligne(P,points,d,w,c=FONTE,m='stone',profond=False):
 a=np.array(points,dtype=float);n=np.gradient(a,axis=0)
 rot=np.column_stack([-n[:,1],n[:,0]])
 delta=.5*w*rot/np.maximum(np.linalg.norm(rot,axis=1)[:,None],1.e-6)
 inn=perimetre(a+delta,d);out=perimetre(a-delta,d)
 P.pont(out,inn,c,m,ferme=False)
 if profond:
  P.pont(out-[0,0,w],out,nuance(c,.84),m,ferme=False)
  P.pont(inn,inn-[0,0,w],nuance(c,.94),m,ferme=False)
def courbe(P,x,z,d,rx,rz,a,b,w,c=PIERRE,m='stone',n=16,p=True):
 ligne(P,[(x+rx*cos(u),z+rz*sin(u))for u in np.linspace(a,b,n+1)],d,w,c,m,p)

def cadre(P,x,z,h,w,d=0,retrait=.32,largeur=.26,arche=False,ornement=True):
 def boucle_cadre(a):
  if arche:return cintre(x,w+2*a,z-a,h+a)
  return rectangle(x-w*.5-a,x+w*.5+a,z-a,h+a)
 baie=boucle_cadre(0)
 if ornement:
  # archivolte en trois filets
  profils=[(0,.086),(.22,.094),(.31,.045),(.66,.039),(.84,.126),(1,.126),(1.05,-.012)]
  for i,((k,b),(k2,b2)) in enumerate(zip(profils,profils[1:])):
   P.profil(boucle_cadre(largeur*k),boucle_cadre(largeur*k2),d+b,d+b2,CRAIE if i in (0,3,4) else TAILLE)
 P.retourne(baie,d-retrait,d+(.085 if ornement else .005),nuance(SOCLE,.97))
 if ornement:
  P.bloc(x-w*.5-largeur-.038,x+w*.5+largeur+.038,z-largeur-.032,z+.015,d-.01,d+.215,PIERRE)
 return baie

def fenetre(P,x,z,h,w,d=0,nx=3,ny=6,teinte=VERRE,ornement=True,retrait=.32,metal=NOIR,montant=.045,epais=True):
 baie=cadre(P,x,z,h,w,d,retrait,.235,False,ornement)
 y=d-retrait
 P.vitre(baie,y,teinte)
 for j in range(nx+1):
  p=x-w*.5+j*w/nx
  b=.07 if j==0 or j==nx else montant*.5
  g=max(x-w*.5,p-b);k=min(x+w*.5,p+b)
  if epais:P.bloc(g,k,z,h,y+.01,y+.071,metal,'metal')
  else:P.reglet(g,k,z,h,y+.034,metal,'metal')
 for j in range(ny+1):
  p=z+j*(h-z)/ny
  b=.064 if j==0 or j==ny else (.056 if j==ny//2 and ny>4 else montant*.5)
  a=max(z,p-b);b=min(h,p+b)
  if epais:P.bloc(x-w*.5,x+w*.5,a,b,y+.008,y+.061,metal,'metal')
  else:P.reglet(x-w*.5,x+w*.5,a,b,y+.022,metal,'metal')
 return baie
def oeil(P,x,z,r,d=0,large=False,teinte=VERRE):
 baie=ellipse(x,z,r)
 y=d-.265
 P.vitre(baie,y,teinte)
 P.retourne(baie,y,d+.11,SOCLE)
 for j in [-1,1]:
  a=r*.34*j;h=r*.943
  P.reglet(x+a-.025,x+a+.025,z-h,z+h,y+.03,NOIR,'metal')
  P.reglet(x-h,x+h,z+a-.025,z+a+.025,y+.025,NOIR,'metal')
 for i,(w,dd,c) in enumerate([(.054,.12,IVOIRE),(.172,.08,TAILLE),(.237,.142,CRAIE),(.254,.0,SOCLE)]):
  P.profil(ellipse(x,z,r+(ow if i else 0)),ellipse(x,z,r+w),d+(od if i else .11),d+dd,c)
  ow,od=w,dd
 if large:
  courbe(P,x,z,d+.138,r+.43,r+.43,.08,pi-.08,.127,PIERRE,n=20)
  for s in [-1,1]:
   for i in range(7):
    a=1.41-i*.31
    xx=x+s*cos(a)*(r+.415)
    zz=z+sin(a)*(r+.415)
    P.oeuf(xx,zz,d+.103,.146,.119,.135,TAILLE,n=6,k=3)
 return baie
def vitrine(P,x,z,h,w,d,arc=True,scindee=True,auvent=False,serre=False,store=False,teinte=(66,85,91),entree=False):
 b=cintre(x,w,z,h)if arc else rectangle(x-w/2,x+w/2,z,h)
 r=w*.5
 y=d-.23
 P.retourne(b,y,d+.006,SOCLE,'stone','barrier')
 if entree:
  # Ouvrant unique toute hauteur de la baie, verre en retrait et non un deuxième mur.
  P.vitre(b,y,teinte)
 else:P.vitre(b,y,teinte)
 P.profil(cintre(x,w-.13,z+.065,h-.065) if arc else rectangle(x-r+.065,x+r-.065,z+.065,h-.065),b,y+.061,y+.061,NOIR,'metal')
 haut=h-r if arc else h
 seuil=min(z+3.06,haut-.195)
 if scindee:
  # allège en pierre et imposte réduite en arc de cercle sur les ailes principales
  seuil=min(haut-.784,z+3.748)
  all=haut-.37 if arc else haut-.01
  P.bloc(x-r-.013,x+r+.013,seuil-.073,all+.018,y+.02,d-.025,TAILLE)
  P.bloc(x-r-.032,x+r+.032,all-.036,all+.065,d-.076,d+.042,CRAIE)
  if serre and arc:
   for s in [-1,1]:
    p=[(x+s*r,all)]+[(x+s*r*cos(a),haut+r*sin(a))for a in np.linspace(0,np.arccos(.54),10)]
    p.append((x+s*r*.54,all))
    P.epais(p,y+.008,d-.109,TAILLE)
   for u in (-.32,0,.32):
    K=x+u*r
    P.reglet(K-.022,K+.022,haut+.035,h-r*.082,y+.08,FONTE,'metal')
 else:
  seuil=min(z+2.99,haut-.10)
  if arc:
   for u in (-.5,0,.5):
    K=x+u*r
    P.reglet(K-.019,K+.019,seuil,h-r*(1-sqrt(1-u*u))-.026,y+.042,FONTE,'metal')
  if not arc:
   for u in range(1,4):
    K=x+r*(u*.5-1)
    P.reglet(K-.027,K+.027,seuil,haut,y+.04,FONTE,'metal')
 P.bloc(x-r,x+r,seuil-.227,seuil-.017,y+.009,y+.13,(65,68,66),'metal')
 P.bloc(x-r,x+r,z,z+.135,y+.019,y+.1,FONTE,'metal')
 K=3 if w<3.8 else 4
 for j in range(1,K):
  u=x-r+j*w/K
  P.bloc(u-.028,u+.028,z+.1,seuil-.19,y+.007,y+.076,NOIR,'metal')
 # Dormants, poignées et traverses au niveau des passants.
 for s in (-1,1):
  k=x+s*(w/(2*K)-.104)
  P.bloc(k-.015,k+.015,z+1.018,z+1.513,y+.056,y+.139,(100,93,76),'metal')
 P.reglet(x-r+.062,x+r-.062,z+.187,z+.225,y+.035,(111,115,112),'metal')
 if not scindee:
  P.reglet(x-r+.071,x+r-.071,haut-.05,haut+.012,y+.086,FONTE,'metal')
  for aa in (-.25,.25):
   k=x+r*aa
   P.reglet(k-.013,k+.013,seuil,haut,y+.061,FONTE,'metal')
 if auvent:
  yy=d+(1.14 if not store else .44)
  t=min(z+3.05,seuil-.16) if z<168.6 else seuil-.23
  v=t-(.62 if not store else .3)
  a,b=x-r+.09,x+r-.09
  toile=TOILE if store else (196,191,177)
  P.fan([[a,v,yy],[b,v,yy],[b,t,d-.042],[a,t,d-.042]],toile,'paint')
  P.bloc(a,b,v-.20,v,yy-.043,yy,toile,'paint',dos=True)
  P.bloc(a,b,t-.051,t+.057,d-.077,d+.097,(57,60,55),'metal')
  for u in [a+.107,b-.107]:
   P.tige([u,t-.224,d-.08],[u,v-.06,yy-.08],.026,FONTE,'metal',5,ferme=False)
 return b if not auvent else (cintre(x,w,z,h)if arc else rectangle(x-w/2,x+w/2,z,h))
def pilastre(P,x,z,h,d,w=1.38,saillie=.31,chap=True):
 r=w/2
 P.bloc(x-r-.13,x+r+.13,z,z+.96,d-.02,d+saillie+.16,TAILLE)
 cavet(P,x-r-.21,x+r+.21,z+.92,d+saillie,.18,.21)
 P.bloc(x-r,x+r,z+1.08,h-.19,d-.016,d+saillie,PIERRE)
 if chap:
  P.bloc(x-r-.1,x+r+.1,h-.56,h-.46,d-.015,d+saillie+.103,CRAIE)
  cavet(P,x-r-.231,x+r+.231,h-.46,d+saillie,.48,.23)
  for s in (-1,1):volute(P,x+s*r*.88,h-.29,d+saillie+.234,.213,s)
def volute(P,x,z,d,r,s):
 path=[]
 for a in np.linspace(0,2.77*pi,22):
  t=r*(1-a/(3.45*pi))
  path.append((x+s*t*sin(a),z+t*cos(a)))
 P.epais(ellipse(x,z,r,n=13),d-.26,d-.02,TAILLE)
 ligne(P,path,d+.031,r*.31,IVOIRE,profond=True)

def colonne(P,x,z,h,d,rad=.58,libre=False):
 P.bloc(x-rad-.254,x+rad+.254,z,z+.96,d-.29,d+rad+.16,TAILLE,dos=libre)
 cavet(P,x-rad-.295,x+rad+.295,z+.9,d+rad,.21,.203)
 P.tour(x,d,[(z+1.08,rad+.182),(z+1.18,rad+.166),(z+1.25,rad+.048),(z+1.3,rad+.121),(z+1.4,rad),
  (z+2,rad-.015),(z+5,rad-.028),(h-.57,rad-.11),(h-.51,rad-.029),(h-.45,rad-.034),(h-.38,rad-.099),(h-.19,rad+.125),(h-.06,rad+.18)],CRAIE,n=20)
 P.bloc(x-rad-.19,x+rad+.19,h-.14,h+.02,d-rad-.11,d+rad+.127,CRAIE,dos=True)
 for s in (-1,1):volute(P,x+s*(rad-.009),h-.29,d+rad+.128,.227,s)
 P.oeuf(x,h-.269,d+rad-.034,.37,.163,.137,PIERRE,n=8,k=4)
def feston(P,x,z,w,d=0,haut=.56):
 # Deux rubans festonnés par travée, suspentes et nœuds.
 for j in (0,1):
  points=[(x+w*.49*u,z-j*.122-haut*(1-u*u)*(1+.39*j))for u in np.linspace(-1,1,13)]
  ligne(P,points,d+.227-j*.046,.122 if j else .15,PIERRE if j else CRAIE,profond=True)
 for s in (-1,1):
  u=x+s*w*.475
  P.oeuf(u,z-.034,d+.147,.182,.13,.11,CRAIE,n=7,k=4)
  ligne(P,[(u,z),(u+s*.088,z-.24),(u-s*.068,z-.42),(u,z-.61)],d+.186,.147,TAILLE,profond=True)
  P.oeuf(u,z-.62,d+.106,.089,.129,.09,CRAIE,n=6,k=3)
def urne(P,x,d,z,hauteur=1.36):
 a=hauteur/1.36
 P.tour(x,d,[(z+i*a,r*a)for i,r in [(0,.269),(.14,.28),(.23,.165),(.32,.23),(.62,.421),(.75,.426),(.94,.292),(1.041,.344),(1.1,.338),(1.171,.157),(1.23,.103),(1.26,.162),(1.36,.018)]],OR,'metal',n=12,cap=True)
 for s in (-1,1):
  courbe(P,x+s*.387*a,z+.767*a,d+.023,.137*a,.177*a,-pi/2,1.5*pi,.055*a,OR,'metal',11,True)
def buste(P,x,d,z,h=3.12,s=1,c=TAILLE,m='stone'):
 # Silhouette sculptée en volume, sans relever ni importer la sculpture originale.
 a=h/3.12
 def v(u,y,e):return (x+s*a*u,z+y*a,d+e*a)
 def o(u,y,e,r,t,b):P.oeuf(*v(u,y,e),r*a,t*a,b*a,c,m,n=8,k=5)
 for j in [-1,1]:
  px=j*.134
  o(px,.108,.125,.129,.102,.241)
  P.tige(v(px,.12,0),v(px*.88,.87,0),.105*a,c,m,7,.16*a)
 P.tour(x,d,[(z+i*a,r*a,t*a)for i,r,t in [(.29,.391,.29),(.401,.438,.28),(1.199,.263,.23),(1.69,.251,.201),(2.21,.374,.221),(2.32,.32,.184),(2.419,.152,.151)]],c,m,10,cap=True)
 for j in [-1,0,1]:
  P.tige(v(j*.16,.33,.239),v(j*.09,1.74,.184),.061*a,c,m,6,.047*a)
 for j in [-1,1]:
  P.tige(v(j*.293,2.24,0),v(j*.452,1.77,.018),.159*a,c,m,8,.117*a)
  P.tige(v(j*.452,1.77,.018),v(j*.354,1.44+.25*(j+1),.177),.113*a,c,m,8,.083*a)
  o(j*.354,1.44+.25*(j+1),.177,.081,.109,.089)
 o(0,2.423,0,.113,.17,.14)
 o(-.025,2.704,.018,.194,.278,.218)
 o(-.055,2.749,.204,.053,.085,.068)
 o(.018,2.819,-.073,.238,.212,.221)
 P.tour(x,d,[(z+2.914*a,.227*a),(z+3.02*a,.24*a),(z+3.12*a,.119*a)],c,m,9,cap=True)
def lanterne(P,x,z,d):
 P.bloc(x-.065,x+.065,z-.26,z+.26,d-.025,d+.099,FONTE,'metal')
 P.tige((x,z,d+.094),(x,z+.21,d+.58),.041,FONTE,'metal')
 P.tige((x,z+.21,d+.58),(x,z+.03,d+.58),.027,FONTE,'metal')
 P.tour(x,d+.58,[(z-.079,.207),(z+.03,.031)],FONTE,'metal',n=8,cap=True)
 P.tour(x,d+.58,[(z-.45,.098),(z-.08,.161)],(255,215,146),'paint',n=6)
 P.tour(x,d+.58,[(z-.56,.023),(z-.449,.131)],FONTE,'metal',n=8,cap=True)
def balustrade(P,l,r,z,d,hauteur=1.19,compact=False):
 P.bloc(l,r,z,z+.14,d-.216,d+.215,TAILLE,dos=True)
 P.bloc(l,r,z+hauteur-.168,z+hauteur,d-.24,d+.25,CRAIE,dos=True)
 count=max(1,round((r-l)/(.363 if compact else .448)))
 for i in range(count):
  x=l+(i+.5)*(r-l)/count
  if compact:
   P.tour(x,d,[(z+.133,.105),(z+.27,.128),(z+hauteur*.62,.067),(z+hauteur-.155,.113)],PIERRE,n=6)
  else:
   P.tour(x,d,[(z+.131,.14),(z+.236,.156),(z+.33,.127),(z+hauteur*.51,.198),(z+hauteur*.74,.091),(z+hauteur-.158,.162)],PIERRE,n=7)

