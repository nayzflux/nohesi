"""Grand dôme de Soufflot. Le profil provient du nuage LiDAR de la Métropole,
les deux demi-portées variant indépendamment. Les sculptures sont des interprétations.
"""
from elevations import *

def portique(P,xs):
 L=P.L;x=L/2
 z=167.706
 ouvertures=[]
 # Arcades de part et d'autre du porche de l'InterContinental
 for u in xs[::2]:
  b=cintre(u,3.124,z,174.442)
  ouvertures.append(b)
  P.retourne(b,-.436,.008,SOCLE,'stone','barrier')
  k=cintre(u,2.117,169.184,173.867)
  dalle(P,u-1.583,u+1.583,z,174.49,-.441,[k],PIERRE)
  P.retourne(k,-.726,-.433,OMBRE)
  P.vitre(k,-.726,(45,58,66))
  P.profil(cintre(u,1.948,169.245,173.781),k,-.686,-.686,NOIR,'metal')
  P.bloc(u-1.547,u+1.547,z-.015,168.831,-.472,-.233,SOCLE)
  P.bloc(u-1.584,u+1.584,168.783,168.936,-.433,-.145,CRAIE)
  P.bloc(u-1.518,u+1.518,166.69,170.437,-.852,-.839,OMBRE,'stone','barrier')
  for a in range(-2,3):
   P.reglet(u+a*.357-.022,u+a*.357+.022,169.241,172.886,-.664,FONTE,'metal')
  for h in (170.17,172.75):P.reglet(u-1.013,u+1.013,h,h+.047,-.661,FONTE,'metal')
 # Porte, tableaux, porte vitrée, ferrures et bandeau doré.
 w=4.552
 l=x-w/2;r=x+w/2
 baie=rectangle(l,r,z-.092,174.921)
 ouvertures.append(baie)
 P.retourne(baie,-1.257,0,SOCLE,'stone','barrier')
 for u in [l-.273,r+.273]:
  P.bloc(u-.276,u+.276,167.458,175.294,-.113,.088,PIERRE)
  P.bloc(u-.186,u+.186,167.458,175.166,.042,.154,CRAIE)
  P.bloc(u-.4,u+.4,167.393,168.903,.012,.237,SOCLE)
 P.bloc(l-.702,r+.702,174.877,175.292,-.14,.271,CRAIE)
 P.vitre(baie,-1.252,(42,55,59))
 P.bloc(l,r,172.68,174.887,-1.25,-.724,(39,55,53),'metal')
 P.bloc(l+.91,r-.91,173.341,173.976,-.741,-.671,(135,106,65),'metal')
 for u in np.linspace(l+.968,r-.968,14):
  P.bloc(u-.037,u+.037,173.516,173.788,-.691,-.655,(210,167,84),'metal')
 for u in (l+.073,x-.881,x,x+.881,r-.073):
  P.bloc(u-.072,u+.061,z,172.751,-1.23,-1.074,(105,86,52),'metal')
 P.bloc(l,r,z-.01,z+.183,-1.214,-1.034,BRONZE,'metal')
 P.bloc(l,r,170.521,170.716,-1.21,-.941,BRONZE,'metal')
 P.bloc(l,r,z-.157,z-.023,-1.51,.02,TAILLE,'stone','barrier')
 P.bloc(l,r,166.683,171.792,-1.319,-1.295,NOIR,'stone','barrier')
 for s in (-1,1):
  u=x+s*3.247
  lanterne(P,u,172.372,.059)
  P.bloc(u-.391,u+.391,169.192,169.541,-.029,.064,(42,48,48),'metal')
  P.bloc(u-.288,u+.288,169.345,169.39,.039,.079,OR,'metal')
 dalle(P,0,L,166.56,175.713,0,ouvertures,TAILLE,'barrier')
 joints(P,0,L,z,175.558,0,[(u,3.124,z,174.442,True)for u in xs[::2]]+[(x,w,z,174.921,False)])
 for u in [0,5.812,15.612,21.268]:
  P.bloc(u,min(u+2.617,L),166.564,168.963,-.008,.052,SOCLE)
 # Entablement inférieur et retrait de l'étage noble
 P.bloc(0,L,175.569,175.857,-1.462,.457,TAILLE,dos=True)
 cavet(P,-.09,L+.09,175.563,.015,.25,.487)
 y=-1.157
 baies=[]
 for u in xs[::2]:
  baies.extend(oeil_orne(P,u,y,176.348))
  balustrade(P,u-1.77,u+1.77,175.801,-.015,.954,True)
 # Haute baie centrale et sculpture en couronnement
 y0=-.829
 baies.append(fenetre(P,x,176.172,182.991,2.944,y,4,7,(75,99,109),True,.47,NOIR,.052))
 P.bloc(x-2.541,x+2.541,183.951,184.162,y-.09,y+.087,CRAIE)
 P.bloc(x-1.857,x+1.857,184.94,187.268,y-.06,y+.161,TAILLE)
 P.bloc(x-1.678,x+1.678,185.119,187.093,y+.093,y+.204,PIERRE)
 for s in (-1,1):
  ligne(P,[(x+s*t,z)for t,z in [(0,184.009),(.59,183.719),(1.72,183.453),(2.089,183.406),(2.089,182.102)]],y+.255,.154,CRAIE,profond=True)
  P.oeuf(x+s*1.903,185.083,y+.219,.155,.216,.139,TAILLE)
  volute(P,x+s*1.85,187.203,y+.269,.182,s)
  u=x+s*2.995
  P.bloc(u-.627,u+.627,175.723,176.726,y-.017,.218,TAILLE)
  P.bloc(u-.526,u+.526,176.725,177.108,y+.324,.21,(76,71,63))
  buste(P,u,-.209,177.062,3.232,s,nuance(PIERRE,.915))
 P.oeuf(x,183.877,y+.238,.441,.315,.274,TAILLE)
 courbe(P,x,183.927,y+.421,.442,.316,0,pi,.145,CRAIE)
 balustrade(P,x-2.376,x+2.376,175.801,.163,.998,True)
 dalle(P,0,L,175.792,189.792,y,baies)
 for u in [1.315,7.166,L-7.166,L-1.315]:
  colonne(P,u,175.725,187.962,-.568,.615,True)
  P.bloc(u-.504,u+.504,175.749,187.9,y-.024,y+.148,TAILLE)
 # Rives d'entablement et assises à denticules
 P.bloc(0,L,187.934,189.831,-1.72,-.161,PIERRE,dos=True)
 corniche(P,-.248,L+.248,189.91,-.402,2.09,1.116,large=True)
 return 189.91,[]

# Profil (Z NGF, demi-axe parallèle au quai, demi-axe perpendiculaire au quai).
# Intervalles de 50 cm. L'enveloppe extérieure comprend les nervures en zinc.
NERVURES=[
 (198.13,10.67,8.35),(199.67,10.68,8.36),(200.63,10.67,8.35),
 (201.25,10.68,8.33),(201.75,10.60,8.27),(202.25,10.54,8.23),
 (202.75,10.39,8.13),(203.25,10.32,8.05),(203.75,10.19,7.94),
 (204.25,10.01,7.77),(204.75,9.87,7.63),(205.25,9.59,7.46),
 (205.75,9.37,7.26),(206.25,9.065,7.04),(206.75,8.78,6.785),
 (207.25,8.415,6.51),(207.75,8.03,6.21),(208.25,7.646,5.89),
 (208.75,7.2,5.495),(209.25,6.686,5.075),(209.75,6.114,4.64),
 (210.25,5.49,4.14),(210.75,4.78,3.54),(211.15,4.07,2.765)]
# Médianes des pans droits dans des tranches de 36 cm, hors nervures.
COURBURE=[
 (198.13,10.504,8.07),(199.67,10.495,8.055),(200.63,10.431,8.017),
 (201.25,10.374,7.976),(201.75,10.298,7.918),(202.25,10.252,7.874),
 (202.75,10.163,7.806),(203.25,10.039,7.711),(203.75,9.898,7.604),
 (204.25,9.725,7.467),(204.75,9.533,7.299),(205.25,9.303,7.119),
 (205.75,9.052,6.911),(206.25,8.769,6.681),(206.75,8.450,6.418),
 (207.25,8.089,6.138),(207.75,7.696,5.826),(208.25,7.276,5.500),
 (208.75,6.788,5.096),(209.25,6.233,4.660),(209.75,5.608,4.176),
 (210.25,4.948,3.657),(210.75,4.276,3.099),(211.15,3.832,2.567)]
def meridiens(x,d,profil,nervures):
 z,a,b=profil
 _,A,B=nervures
 ring=[]
 px=min(.53,a*.078)
 py=min(.47,b*.091)
 for s,t in [(1,1),(1,-1),(-1,-1),(-1,1)]:
  pts=[(a-px,b),(A-.23,B),(A,B-.248),(a,b-py)]
  if s*t<0:pts=pts[::-1]
  ring.extend([[x+s*p,z,d+t*q] for p,q in pts])
 return np.array(ring)
def anneau(x,d,z,a,b,r=.25):
 # rectangle aux quatre arêtes adoucies, sens antihoraire vu du dessus
 ori=[]
 for sx,sy,angle in [(1,1,0),(1,-1,pi/2),(-1,-1,pi),(-1,1,3*pi/2)]:
  for t in np.linspace(angle,angle+pi/2,4):ori.append([x+(a-r)*sx+r*sin(t),z,d+(b-r)*sy+r*cos(t)])
 return np.array(ori)
def chemise(P,x,d,profil,c,m='zinc',r=.187,cap=True):
 rings=[anneau(x,d,z,a,b,r)for z,a,b in profil]
 for a,b in zip(rings,rings[1:]):P.pont(a,b,c,m)
 if cap:P.fan(rings[-1],c,m)
def ecusson(P,x,z,d):
 # cartouche, couronne et deux allégories assises
 P.epais(ellipse(x,z,1.241,1.197),d-.684,d+.152,TAILLE)
 courbe(P,x,z,d+.278,1.157,1.134,0,2*pi,.141,CRAIE,n=28)
 P.epais(ellipse(x,z,.884,.937),d+.086,d+.241,PIERRE)
 for i in range(-2,3):
  P.oeuf(x+i*.322,z+1.211+(.156 if i==0 else .024),d+.188,.17,.22,.141,CRAIE,n=9,k=4)
 P.epais([(x-.857,z+1.014),(x+.857,z+1.014),(x+.993,z+1.257),(x-.993,z+1.257)],d-.114,d+.264,TAILLE)
 for s in [-1,1]:
  P.oeuf(x+s*1.909,z-.392,d-.038,.394,.578,.389,PIERRE,n=9)
  P.oeuf(x+s*1.658,z+.23,d-.016,.232,.236,.195,CRAIE,n=8)
  P.oeuf(x+s*2.174,z+.013,d-.263,.445,.746,.272,TAILLE,n=8)
  for i in range(3):
   ligne(P,[(x+s*(2.5-i*.123),z+.354),(x+s*(2.181-i*.085),z-.234),(x+s*1.814,z-.476)],d+.013,.11,CRAIE,profond=True)
  P.tige((x+s*1.93,z-.135,d+.162),(x+s*.933,z+.092,d+.328),.143,CRAIE,'stone',7,.112)
  P.tige((x+s*1.901,z-.689,d+.003),(x+s*1.23,z-1.19,d+.249),.226,PIERRE,'stone',7,.14)
  ligne(P,[(x,z-1.36),(x+s*.63,z-1.255),(x+s*1.123,z-1.09),(x+s*2.718,z-.924)],d+.284,.23,CRAIE,profond=True)
def attique(P,large,avant=False,arriere=False):
 L=P.L
 if large:
  xs=[4.247,L*.5,L-4.247]
  colonnes=[.743,7.183,L-7.183,L-.743]
 else:
  xs=[L*.308,L*.692]
  colonnes=[.72,L*.5,L-.72]
 baies=[]
 for i,x in enumerate(xs):
  w=2.686 if large and i==1 else 2.162
  baies.append(fenetre(P,x,191.608,194.892,w,0,4 if w>2.5 else 3,3,teinte(i+2),True,.314))
  cavet(P,x-w/2-.386,x+w/2+.386,195.019,0,.196,.221)
  P.bloc(x-w*.5-.181,x+w*.5+.181,191.119,191.276,-.07,.197,TAILLE)
 dalle(P,0,L,189.796,196.991,0,baies,PIERRE)
 for x in colonnes:
  P.bloc(x-.496,x+.496,189.821,196.72,-.014,.338,CRAIE)
  P.bloc(x-.59,x+.59,189.844,190.541,-.058,.469,TAILLE)
  cavet(P,x-.688,x+.688,196.182,.214,.386,.366)
  if large or .8<x<L-.8:
   P.bloc(x-.583,x+.583,196.923,197.483,-.513,.287,TAILLE,dos=True)
   urne(P,x,-.119,197.49,2.244 if x<1 or x>L-1 else 1.94)
 corniche(P,-.768,L+.768,196.995,0,1.292,.853,False)
 for x in np.linspace(1.37,L-1.37,max(4,round(L/2.5))):
  P.bloc(x-.094,x+.094,196.293,196.695,.176,.59,PIERRE)
 if avant:
  P.bloc(L/2-2.913,L/2+2.913,196.902,197.469,-.202,.407,PIERRE,dos=True)
  ecusson(P,L*.5,199.197,.379)
def couverture(P):
 L=P.L
 x=L/2+.065
 d=-10.335
 a=11.94;b=9.35
 # tambour barlong à pilastres
 attique(P.sub(x-a,d+b,x+a,d+b),True,True)
 attique(P.sub(x+a,d+b,x+a,d-b),False)
 attique(P.sub(x+a,d-b,x-a,d-b),True,False,True)
 attique(P.sub(x-a,d-b,x-a,d+b),False)
 chemise(P,x,d,[(196.89,12.077,9.483),(197.171,12.077,9.483),(197.231,11.629,9.081),
  (198.016,11.579,9.061),(198.096,11.778,9.205),(198.348,11.778,9.205),
  (198.433,10.657,8.343)],PLOMB)
 # Dôme à l'impériale. Les huit bandes de zinc aux angles restent géométriques.
 rings=[meridiens(x,d,v,n)for v,n in zip(COURBURE,NERVURES)]
 for i,(p,r) in enumerate(zip(rings,rings[1:])):
  for j in range(len(p)):
   k=(j+1)%len(p)
   mat='ardoise' if j%4==3 else 'zinc'
   P.fan([p[j],p[k],r[k],r[j]],(58,55,61) if mat=='ardoise' else ZINC,mat)
  for j in (0,3,4,7,8,11,12,15):
   P.tige(p[j],r[j],.041,(134,141,145),'metal',5,ferme=False)
 # Petites lucarnes métalliques sur les quatre faces
 frames=[P.sub(x-10.42,d+8.046,x+10.42,d+8.046),P.sub(x+10.42,d+8.046,x+10.42,d-8.046),
  P.sub(x+10.42,d-8.046,x-10.42,d-8.046),P.sub(x-10.42,d-8.046,x-10.42,d+8.046)]
 for j,Q in enumerate(frames):
  for u in ([2.07,6.46,Q.L-6.46,Q.L-2.07]if j%2==0 else [2.91,6.673,Q.L-6.673,Q.L-2.91]):
   Q.epais(ellipse(u,200.772,.388,.485,n=16),-.344,.098,(58,62,69),'metal')
   Q.plat(ellipse(u,200.772,.228,.319,n=16),.103,(26,29,33),'metal')
   Q.bloc(u-.46,u+.46,200.264,200.371,-.211,.117,PLOMB,'metal')
   Q.bloc(u-.021,u+.021,200.446,201.092,.107,.144,ARDOISE,'metal')
   courbe(Q,u,200.803,.132,.399,.461,0,pi,.086,PLOMB,'metal')
 chemise(P,x,d,[(211.082,4.25,2.926),(211.323,4.25,2.926),(211.558,3.929,2.71),
  (211.681,3.929,2.71),(211.833,4.042,2.814),(212.096,4.042,2.814),(212.636,3.58,2.365)],ZINC)
 # Garde-corps fin et socle supérieur
 for a,b in [(3.762,2.537)]:
  top=anneau(x,d,213.693,a,b,.359);low=top-[0,1.552,0]
  for i in range(len(top)):
   P.tige(top[i],top[(i+1)%len(top)],.036,FONTE,'metal',6,ferme=False)
   n=max(1,round(np.linalg.norm(top[i]-top[(i+1)%len(top)])/.37))
   for j in range(n):
    v=top[i]+(top[(i+1)%len(top)]-top[i])*(j/n)
    P.tige(v-[0,1.552,0],v,.021,FONTE,'metal',5,ferme=False)
 chemise(P,x,d,[(212.541,3.445,2.391),(213.039,3.441,2.386),(213.343,2.804,1.869),
  (213.993,2.804,1.869),(214.137,2.322,1.622),(214.32,2.064,1.491),(216.504,2.064,1.491),
  (216.665,2.305,1.683),(216.914,2.305,1.683),(217.225,1.73,1.208)],(86,95,98),'metal')
 for s in (-1,1):
  Q=P.sub(x-s*2.05,d+s*1.494,x+s*2.05,d+s*1.494)
  feston(Q,Q.L*.5,215.932,3.422,.018,.732)
  Q.oeuf(Q.L*.5,215.783,.093,.436,.527,.277,PATINE,'metal')
 # Groupe sommital octogonal, volutes de plomb, globe et croix.
 P.tour(x,d,[(217.193,1.341),(217.469,1.183),(217.741,.719),(218.229,.548),
  (219.056,.502),(219.489,1.004),(220.741,1.183),(221.102,1.035),
  (221.69,.795),(221.823,.983),(221.911,.927)],PLOMB,'metal',n=16,cap=True)
 for i,u in enumerate(boucle(8)):
  Q=P.sub(x-.92*cos(u)+.753*sin(u),d+.92*sin(u)+.753*cos(u),
   x+.92*cos(u)+.753*sin(u),d-.92*sin(u)+.753*cos(u))
  Q.oeuf(.92,220.293,.021,.453,.746,.462,(115,120,119),'metal',n=9,k=5)
  Q.oeuf(.92,220.869,.182,.274,.356,.282,(135,133,126),'metal',n=9,k=6)
  Q.tige((.92,219.87,.157),(.92,219.018,.401),.185,ZINC,'metal',8,.085)
 P.oeuf(x,221.942,d,.924,1.011,.924,ZINC,'metal',n=20,k=10)
 P.tour(x,d,[(222.816,.294),(223.059,.279),(223.192,.189),(223.949,.091),
  (224.138,.108),(226.81,.062)],(90,95,98),'metal',n=12,cap=True)
 P.tige((x-1.159,225.612,d),(x+1.159,225.612,d),.092,(95,100,103),'metal',10)
 P.oeuf(x,225.612,d,.169,.169,.114,OR,'metal',n=8,k=5)

