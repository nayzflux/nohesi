"""Travées mesurées sur le quai Jules-Courmont et rue de la Barre."""
from decors import *
from profils import q,repere
from dataclasses import dataclass

# Départs et fins relevés sur les lignes PCRS et exprimés dans le plan des faces CityGML.
# Le lot 2018 suit souvent les rives du toit jusqu'à ~1 m au-delà des murs.
@dataclass
class Aile:
 i:int
 j:int
 debut:tuple
 fin:tuple
 axes:tuple
 variante:str
 def plan(self,M):
  _,t,n=repere(q[self.i],q[self.j])
  a,b=[q[self.i]+t*x+n*d for x,d in (self.debut,self.fin)]
  return Plan(M,a,b)
 def positions(self):
  return np.array(self.axes)-self.debut[0]
AILES=[
 Aile(42,41,(1.01,-.83),(13.37,-1.11),(4.71,9.71),'ouest'),
 Aile(40,39,(-.80,-.84),(37.12,-.75),tuple(np.linspace(2.12,34,6)),'galerie'),
 Aile(38,37,(1.05,-1),(15.1,-1.04),(5.35,10.81),'est'),
 Aile(36,35,(-1.53,.07),(5.64,-.19),(2.65,),'angle'),
 Aile(35,34,(.09,-.17),(6.14,-.41),(3.1,),'pan'),
 Aile(34,33,(.25,-.49),(56.35,-.2),tuple(np.linspace(4.69,52.92,10)),'sud'),
 Aile(32,31,(.77,-.49),(19.87,-.3),(4.74,10.30,15.85),'sud3'),
 Aile(32,31,(19.88,-1.05),(80.4,-.45),tuple(np.linspace(22.7,77.79,11)),'quaiS'),
 Aile(30,29,(.50,-.45),(7.25,-.43),(4.52,),'pilierS'),
 Aile(29,28,(.13,.76),(24.22,.47),(4.36,12.17,19.98),'porte'),
 Aile(28,27,(-.43,-.74),(6.32,-.58),(2.38,),'pilierN'),
 Aile(26,25,(-.57,-.59),(59.52,-.82),tuple(np.linspace(2.16,56.9,11)),'quaiN'),
 Aile(26,25,(59.51,-.08),(78.61,-.23),(63.53,69.09,74.59),'nord3'),
 Aile(24,22,(2.52,.35),(41.95,-.56),tuple(np.linspace(5.89,37.52,7)),'nord'),
 Aile(22,21,(.21,-.4),(8.27,-.32),(4.25,),'panN'),
 Aile(21,20,(.18,-.29),(19.5,-.23),(4.12,9.44,14.73),'retourN')
]

def teinte(i,c=VERRE):
 return nuance(c, (.97,1.04,.84,1.,.91,1.05,.94)[i%7])
def inscription(P,x,z,d,h,texte,c=(235,229,208)):
 # Alphabet de filets dessiné pour les inscriptions historiques, sans texture de marque.
 formes={'A':('009951','2393'),'D':('00096998728000',),
  'E':('99090090','0575'),'G':('97972908110080919454',),'H':('0009','9990','0595'),
  'I':('5059',),'L':('090090',),'N':('00099099',),'O':('201108299898918020',),
  'R':('00097998967505','4590'),'T':('0999','5950'),'U':('090220709299',),'-':('1585',)}
 # Les coordonnées de chaque tracé sont normalisées sur une grille 9×9.
 formes.update({'A':('004990','2373'),'D':('00096098917000',),'O':('200208298998928020',),
 'R':('00097998967505','4590'),'G':('982908027080929555',),'Û':('090220709299',)})
 adv=h*.883
 for i,ch in enumerate(texte):
  sx=x+(i-(len(texte)-1)*.5)*adv-adv*.36
  for traits in formes.get(ch,()):
   pts=[(sx+int(a)/9*h*.66,z+int(b)/9*h)for a,b in zip(traits[::2],traits[1::2])]
   ligne(P,pts,d,h*.1,c,'metal')
def passage(P,x,z,h,w,d,profondeur,arc=True):
 contour=cintre(x,w,z,h) if arc else rectangle(x-w/2,x+w/2,z,h)
 P.retourne(contour,d-profondeur,d+.009,(185,175,155),'stone','barrier')
 # Intrados traversant et bagues de voûte, sans pièce intérieure.
 if arc:
  for t in (d-.05,d-profondeur*.5,d-profondeur+.31):
   p=cintre(x,w-.22,z+.01,h-.11)
   P.profil(p,contour,t,t,TAILLE)
   P.retourne(p,t-.31,t,TAILLE)
   P.profil(contour,p,t-.31,t-.31,TAILLE)
  for s in (-1,1):
   lanterne(P,x+s*(w/2+.63),z+3.46,d)
 else:
  P.bloc(x-w*.5,x+w*.5,h-2.12,h-.018,d-.31,d-.061,(56,77,79),'metal',dos=True)
  inscription(P,x,h-1.93,d-.042,.292,'GRAND HOTEL-DIEU')
  ligne(P,[(x-.31,h-1.53),(x-.24,h-1.467),(x-.14,h-1.53)],d-.04,.022,IVOIRE)
 return contour
def balustre_haut(P,cxs,z,d,plein=(),large=False):
 # Le garde-corps du quai est ajouré (cinq petites arcades par travée).
 pos=[0]+[(a+b)/2 for a,b in zip(cxs,cxs[1:])]+[P.L]
 P.bloc(0,P.L,z,z+.412,d-.64,d+.071,SOCLE,dos=True)
 P.bloc(0,P.L,z+.41,z+.537,d-.72,d+.167,CRAIE,dos=True)
 P.bloc(0,P.L,z+2.068,z+2.302,d-.69,d+.149,CRAIE,dos=True)
 P.bloc(-.025,P.L+.025,z+2.3,z+2.41,d-.77,d+.191,PIERRE,dos=True)
 P.bloc(-.04,P.L+.04,z+2.402,z+2.459,d-.8,d+.218,ZINC,'metal',dos=True)
 for j,(a,b) in enumerate(zip(pos,pos[1:])):
  y=z+.538
  pitch=(b-a)/7.6
  arcs=[]
  for i in range(5):
   x=(a+b)*.5+(i-2)*pitch
   w=pitch*.677
   tr=cintre(x,w,y+.191,y+1.356,6)
   if j not in plein:
    arcs.append(tr)
    P.retourne(tr,d-.42,d+.031,TAILLE)
    P.profil(tr,cintre(x,w+.085,y+.146,y+1.393,6),d+.032,d+.09,CRAIE)
  dalle(P,a,b,y,z+2.079,d+.028,arcs)
  arriere=P.sub(b,d-.43,a,d-.43)
  back=[[(b-x,k) for x,k in p[::-1]]for p in arcs]
  dalle(arriere,0,b-a,y,z+2.079,0,back,SOCLE)
 for i,p in enumerate(pos):
  l=max(0,p-.67);r=min(P.L,p+.67)
  P.bloc(l,r,z+.392,z+2.303,d-.71,d+.195,PIERRE,dos=True)
  P.bloc(l-.035,r+.035,z+1.992,z+2.177,d-.748,d+.245,CRAIE,dos=True)
  P.bloc(l+.087,r-.087,z+.642,z+1.91,d+.184,d+.22,CRAIE)
def oeil_orne(P,x,d,bas=176.71):
 ouvertures=[fenetre(P,x,bas,181.36,1.84,d,3,6,teinte(int(x)),True,.386)]
 ouvertures.append(oeil(P,x,185.66,1.057,d,True))
 P.bloc(x-1.47,x+1.47,181.901,183.17,d-.01,d+.029,TAILLE)
 feston(P,x,182.955,2.658,d+.04,.418)
 cavet(P,x-1.637,x+1.637,183.425,d,.258,.135)
 return ouvertures
def courante(P,l,r,xs,style,zsol,d=0):
 L=P.L
 zc=189.874 if style in ('sud3','nord3','quaiS','quaiN','pilierS','pilierN') else 188.185
 if style=='est':zc=190.133
 elif style=='ouest':zc=185.418
 elif style=='galerie':zc=181.639
 large=style in ('sud3','nord3','pilierS','pilierN')
 jambes=style in ('sud3','nord3')
 bas=175.542
 e=bas+1.165
 d0=d-.143
 ouvertures=[];volets=[];b=[];passages=[]
 for i,x in enumerate(xs):
  arc=True
  z=zsol[i]-.07;h=174.616;w=3.032
  scindee=True;serre=True;auvent=False;store=False;porche=False
  if style in ('ouest','est'):
   scindee=False;w=2.813;h=174.269
  if style=='galerie':
   arc=False;h=174.97;w=4.926;scindee=False
   auvent=i in (0,1,2,4,5);store=auvent
   porche=i==3
  elif style in ('angle','pan','sud'):
   scindee=False;h=174.161
   auvent=style=='sud' and i>0
   store=i in (2,4,5)
  elif style=='sud3':
   porche=i==1;auvent=i!=1;h=174.57
  elif style=='nord3':
   auvent=i<2
  elif style=='quaiS':auvent=i in (7,8,9,10)
  elif style=='quaiN':auvent=i!=4
  elif style in ('pilierS','pilierN'):
   auvent=style=='pilierN'
  elif style in ('nord','panN','retourN'):
   h=174.219;serre=style=='nord' and i<4
   auvent=style=='nord'and i in (0,1,2,3,5,6)
   if style=='nord' and i in (5,6):z=169.287
  if porche:
   w=3.061 if arc else 4.93
   z=zsol[i]+.024
   prof=17.405 if arc else 11.634
   k=passage(P,x,z,h,w,d,prof,arc)
   passages.append((x,z,h,w,prof,arc))
  else:
   k=vitrine(P,x,z,h,w,d,arc,scindee,auvent,serre,store,teinte(i,(68,86,94)))
   # Le plan en retrait ne touche pas le vitrage. Il arrête la physique aux vitrines.
   P.reglet(x-w*.5,x+w*.5,z-.15,min(z+2.4,h-.2),d-.259,NOIR,'metal')
   P.fan(perimetre(rectangle(x-w*.5,x+w*.5,z-.13,min(z+2.4,h-.2)),d-.274),NOIR,'stone','barrier')
  b.append((x,w,z,h,arc));ouvertures.append(k)
  if style in ('est','ouest'):
   P.epais([(x-.148,h-.045),(x+.148,h-.045),(x+.322,h+.632),(x-.322,h+.632)],d-.016,d+.246,CRAIE)
   P.oeuf(x,h+.311,d+.231,.211,.242,.149,TAILLE,n=9,k=5)
   for a in range(-2,3):
    ligne(P,[(x+.051*a,h+.163),(x+.112*a,h+.522)],d+.358,.044,CRAIE,profond=True)
  if style in ('angle','sud','panN','nord','pilierN','quaiS') and i%3==0:
   a=x+w*.5+.56
   P.bloc(a-.238,a+.238,zsol[i]+1.7,zsol[i]+2.016,d-.013,d+.034,(46,65,84),'metal')
   P.reglet(a-.177,a+.177,zsol[i]+1.832,zsol[i]+1.872,d+.045,IVOIRE,'paint')
  if style in ('est','ouest','pan','angle','galerie','sud') and not porche:
   # Séparation haute des vitrines sous passage et sur les façades rénovées.
   u=z+.386
   P.bloc(x-w*.5+.106,x+w*.5-.106,u-.027,u+.046,d-.18,d-.132,(62,70,69),'metal')
   if h-z>=5.4 and style not in ('est','ouest'):
    P.bloc(x-w*.5+.039,x+w*.5-.039,z+4.022,z+4.098,d-.21,d-.138,(62,70,69),'metal')
  if large:
   volets.extend(oeil_orne(P,x,d0))
   continue
  if style=='galerie':
   ww=1.442
   for j in range(3):
    volets.append(fenetre(P,x+(j-1)*1.666,e,180.13,ww,d0,1,2,teinte(i+j),False,.32,NOIR,.037))
   continue
  w1=1.94
  if style in ('est','ouest'):w1=2.076
  if style in ('pan','angle','retourN','panN') or style=='nord' and i>3:w1=2.123
  h1=181.444 if zc>=189 else 181.041
  h2=187.256 if zc>=189 else 186.61
  z2=h2-(2.744 if zc>=189 else 2.571)
  if style=='ouest':h1=182.21
  if style in ('panN','retourN') or style=='nord' and i>=4:
   volets.extend([fenetre(P,x,e,178.97,w1,d0,3,3,teinte(i),True),
    fenetre(P,x,179.628,h1,w1,d0,3,2,teinte(i),True)])
  else:
   volets.append(fenetre(P,x,e,h1,w1,d0,2 if style in ('est','ouest') else 3,6,teinte(i),True))
  if style!='ouest':
   volets.append(fenetre(P,x,z2,h2,w1,d0,2 if style=='est' else 3,3 if style=='est' else 4,teinte(i+2),True))
  if style=='est':feston(P,x,183.627,2.531,d0,.466)
  # table saillante entre croisées
  if i+1<len(xs):
   a=x+w1*.5+.411;b1=xs[i+1]-w1*.5-.411
   if b1>a:
    P.bloc(a,b1,e+.144,zc-1.924,d0-.01,d0+.038,nuance(PIERRE,1.011))
    P.reglet(a,b1,e+.147,e+.204,d0+.041,TAILLE)
 dalle(P,l,r,166.56,bas+.05,d,ouvertures,TAILLE,'barrier')
 joints(P,l,r,max(167,min(zsol)),bas,d,b)
 # soubassements renforcés en pierre plus sombre
 bornes=[l]+[k[0]+k[1]/2 for k in b]; fins=[k[0]-k[1]/2 for k in b]+[r]
 for j,(a,b1) in enumerate(zip(bornes,fins)):
  h=min(zsol[max(j-1,0)],zsol[min(j,len(zsol)-1)])+.689
  if b1>a+.021:P.bloc(a,b1,166.57,h,d-.012,d+.036,SOCLE)
 dalle(P,l,r,bas,zc,d0,volets,PIERRE)
 cordon(P,l,r,bas,d)
 if style=='galerie':
  for a,b1 in zip(xs,xs[1:]):refend(P,a+2.509,b1-2.509,e,180.516,d0,.287)
 elif large:
  for x in [.88,L-.88]if not jambes else [.975,(xs[0]+xs[1])*.5,(xs[1]+xs[2])*.5,L-.975]:
   pilastre(P,x,bas+.167,187.919,d0,1.172,.285)
 elif style in ('ouest','est','pan','sud','panN','retourN','nord'):
  if style not in ('retourN',):refend(P,0,1.358,e,zc-1.064,d0,.34)
  refend(P,L-1.36,L,e,zc-1.064,d0,.34)
 if style=='est':
  cartouche(P,L/2,172.6,d+.052)
 if style in ('quaiS','quaiN','nord','sud','galerie','pan'):
  for x in [(.127 if style=='quaiS' else L-.127)]:
   P.tige([x,166.9,d+.104],[x,zc-.98,d+.104],.072,(76,71,65),'metal',8)
   for h in range(169,187,3):
    if h<zc-1:P.tige([x,h,d+.104],[x,h+.07,d+.104],.091,FONTE,'metal',8)
 corniche(P,l-.041,r+.041,zc,d0,1.971 if large or zc>189 else 1.316,1.09 if zc>189 else .882,True,large)
 if style in ('quaiS','quaiN','sud3','nord3','pilierN','pilierS'):
  balustre_haut(P,xs,zc,d-.068,(1,) if jambes else (),large)
 if style=='galerie':
  balustrade(P,0,P.L,zc+.113,d-.201,1.364,True)
  for x in [(a+b1)/2 for a,b1 in zip(xs,xs[1:])]:
   P.bloc(x-.526,x+.526,zc,183.123,d-.576,d+.066,TAILLE,dos=True)
   P.bloc(x-.653,x+.653,182.986,183.181,d-.591,d+.127,CRAIE,dos=True)
 return zc,passages

def cartouche(P,x,z,d):
 P.bloc(x-.863,x+.863,z-.238,z+.979,d-.061,d+.079,TAILLE)
 cavet(P,x-1.081,x+1.081,z+.908,d,.215,.267)
 P.epais(ellipse(x,z+1.721,.569,.624,n=18),d-.061,d+.115,PIERRE)
 courbe(P,x,z+1.721,d+.213,.58,.624,0,2*pi,.119,CRAIE)
 for s in (-1,1):
  ligne(P,[(x+s*.378,z+1.12),(x+s*.697,z+1.64),(x+s*.724,z+1.94),(x+s*.531,z+2.218)],d+.193,.162,TAILLE,profond=True)
  for j in range(4):P.oeuf(x+s*(.53+.066*j),z+1.347+.18*j,d+.162,.111,.144,.073,CRAIE,n=6,k=3)
 feston(P,x,z-.197,1.257,d+.021,.178)

