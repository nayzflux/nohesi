"""Couvertures secondaires et éléments de silhouette. Mesures issues des nuages classe 6."""
from ilot import *

def tour_pascalon(M):
 # Centre du parafoudre observé [842702.926,6519254.213]. Les dalles de
 # l'octogone supérieur et les arêtes croisées apparaissent bien en orthophoto.
 Q=Plan(M,[702.926,254.213],[703.895,253.969])
 parements=[Q.sub(-6.134,6.127,6.134,6.127),Q.sub(6.134,6.127,6.134,-6.127),
   Q.sub(6.134,-6.127,-6.134,-6.127),Q.sub(-6.134,-6.127,-6.134,6.127)]
 for i,P in enumerate(parements):
  x=P.L/2
  P.bloc(-.023,P.L+.023,195.214,201.21,-.501,-.084,TAILLE)
  for u in (x-4.836,x+4.836):
   P.bloc(u-.536,u+.536,195.67,201.081,-.143,.162,PIERRE)
   cavet(P,u-.683,u+.683,200.349,.06,.403,.296)
  P.bloc(x-3.348,x+3.348,195.439,200.637,-.131,.082,PIERRE)
  P.epais(cintre(x,4.217,195.81,200.165),.074,.133,(84,104,111),'metal')
  courbe(P,x,198.056,.228,2.139,2.139,0,pi,.137,CRAIE,n=20)
  for j in range(-2,3):
   y=198.056+sqrt(2.108**2-(j*.756)**2)
   u=x+j*.756
   P.bloc(u-.051,u+.051,195.94,y,.103,.179,FONTE,'metal')
  P.reglet(x-2.11,x+2.11,198.016,198.134,.181,FONTE,'metal')
  corniche(P,-.326,P.L+.326,201.296,-.059,1.013,.55,True)
  P.bloc(-.186,P.L+.186,201.281,203.561,-.314,.141,PIERRE)
  for u in [x-4.827,x-2.129,x+2.129,x+4.827]:
   P.bloc(u-.25,u+.25,201.311,203.346,.126,.308,CRAIE)
  cavet(P,-.309,P.L+.309,203.298,.106,.477,.364,PIERRE)
  P.bloc(-.344,P.L+.344,203.757,204.051,-.451,.377,ZINC,'metal',dos=True)
 chemise(Q,0,0,[(203.94,6.475,6.475),(204.3,6.44,6.44),(204.61,5.532,5.532)],ZINC)
 profil=[(204.489,5.636,5.636),(206.446,5.614,5.614),(207.482,5.606,5.606),
  (208.082,5.434,5.434),(208.772,5.233,5.233),(209.362,4.904,4.904),
  (210.066,4.444,4.444),(210.651,3.951,3.951),(211.162,3.433,3.433),
  (211.711,2.922,2.922)]
 chemise(Q,0,0,profil,(59,55,61),'ardoise',.268)
 for s in (-1,1):
  for t in (-1,1):
   for j,((z,a,b),(z1,a1,b1))in enumerate(zip(profil,profil[1:])):
    Q.tige((s*(a-.123),z,t*(b-.128)),(s*(a1-.123),z1,t*(b1-.128)),.197,ZINC,'metal',8,ferme=False)
 for P in parements:
  x=P.L*.5
  P.epais(ellipse(x,206.73,.771,.787),-1.09,-.39,(54,67,71),'metal')
  courbe(P,x,206.73,-.348,.796,.805,0,2*pi,.164,PATINE,'metal',23)
  P.reglet(x-.043,x+.043,206.008,207.463,-.331,(67,84,86),'metal')
  P.reglet(x-.733,x+.733,206.694,206.769,-.32,(67,84,86),'metal')
 Q.tour(0,0,[(211.463,3.26),(211.78,3.3),(212.19,2.944),(212.842,2.915),
  (213.103,3.269),(213.314,3.258),(213.869,2.581),(214.173,2.378),
  (214.628,2.202),(214.729,2.254),(215.064,2.114)],PATINE,'metal',n=8,cap=True)
 for i,a in enumerate(boucle(8,pi/8,2*pi+pi/8)):
  s,c=sin(a),cos(a)
  Q.tige((s*1.917,215.05,c*1.917),(s*1.976,219.343,c*1.976),.177,CUIVRE,'metal',n=8)
  Q.tige((s*2.087,214.972,c*2.087),(s*2.087,215.381,c*2.087),.297,ZINC,'metal',n=8)
  Q.tige((s*1.983,219.066,c*1.983),(s*1.983,219.514,c*1.983),.251,PATINE,'metal',n=8)
 Q.tour(0,0,[(219.228,2.372),(219.431,2.414),(219.822,2.037),(220.034,1.875),
  (220.69,1.762),(221.139,1.624),(221.781,1.523),(222.264,1.236),
  (222.66,.814),(222.98,.342),(223.49,.227)],PATINE,'metal',n=16,cap=True)
 Q.oeuf(0,224.151,0,.512,.607,.512,CUIVRE,'metal',n=14,k=7)
 Q.tour(0,0,[(223.27,.168),(224.593,.205),(225.327,.159),
  (225.746,.109),(229.83,.036)],ZINC,'metal',n=10,cap=True)
 Q.tige((-1.014,225.197,0),(1.014,225.197,0),.078,ZINC,'metal',8)
def tour_nord(M):
 P=Plan(M,[759.236,433.633],[760.184,433.319])
 P.tour(0,0,[(199.773,2.153),(200.118,2.248),(200.365,2.109),
 (200.594,1.802)],PLOMB,'metal',n=8,cap=True)
 for i,t in enumerate(boucle(8)):
  c,s=cos(t),sin(t)
  P.tige([1.907*s,200.54,1.907*c],[1.907*s,203.426,1.907*c],.158,ZINC,'metal',n=6)
 P.tour(0,0,[(203.26,2.024),(203.608,2.346),(203.795,2.291),(204.048,1.986),
  (204.73,1.796),(205.154,1.621),(205.749,1.177),(206.236,.989),(207.105,.781),
  (207.412,1.168),(207.686,.95)],PLOMB,'metal',n=12,cap=True)
 for i,t in enumerate(boucle(8)):
  P.tige([.94*sin(t),207.649,.94*cos(t)],[.97*sin(t),209.271,.97*cos(t)],.071,ZINC,'metal',n=5)
 P.tour(0,0,[(209.116,1.066),(209.357,1.267),(209.732,.742),(210.402,.485),
  (211.135,.306),(211.679,.312),(212.18,.221),(214.75,.065)],ZINC,'metal',n=8,cap=True)
 P.oeuf(0,211.924,0,.436,.504,.436,PLOMB,'metal',n=10,k=6)
 P.tige([-.91,213.517,0],[.91,213.517,0],.084,PLOMB,'metal',n=7)

def lucarne(P,x,d,z,largeur=1.05):
 r=largeur
 # Oeil-de-boeuf, jouées et chapeau cintré côté rue
 k=ellipse(x,z,r*.77,r*.807,n=20)
 P.epais(ellipse(x,z,r,r*1.04,n=20),d-2.04,d+.087,ZINC,'metal')
 P.plat(k,d+.098,(42,55,61),'metal')
 P.reglet(x-.036,x+.036,z-r*.792,z+r*.792,d+.102,FONTE,'metal')
 P.reglet(x-r*.756,x+r*.756,z-.036,z+.036,d+.104,FONTE,'metal')
 courbe(P,x,z,d+.161,r*.823,r*.838,0,2*pi,.127,(144,147,143),'metal',n=23)
 courbe(P,x,z,d+.193,r*1.04,r*1.1,-.027,pi+.027,.121,(163,159,153),'metal',n=22)
 arc=[(x+r*.98*cos(t),z+r*1.03*sin(t)) for t in np.linspace(0,pi,18)]
 P.pont(perimetre(arc,d-2.182),perimetre(arc,d+.192),ZINC,'metal',ferme=False)
 for s in (-1,1):
  P.bloc(x+s*r-.109,x+s*r+.108,z-r*.86,z+.104,d-1.88,d+.086,ZINC,'metal',dos=True)
  P.epais(ellipse(x+s*r,z-.271,.214,.216,n=12),d-.074,d+.216,(146,148,146),'metal')
 P.bloc(x-r*1.214,x+r*1.214,z-r-.036,z-r+.243,d-1.291,d+.145,ZINC,'metal',dos=True)
def chapeau(P,positions,z,aplomb,est=False):
 for x in positions:lucarne(P,x,aplomb,z,1.131 if est else 1.058)
def ligne_aretes(M,data):
 for i,js in [(67,[0,1,2]),(68,[0,1,2]),(69,[0,1,2]),(72,[0,1,2]),
   (278,[0,1,2]),(279,[0,1,2]),(281,[0,1,2]),(284,[0,1,2])]:
  p=data['Roof'][i][0];P=Plan(M,[0,0],[1,0])
  for a,b in zip(js,[*js[1:],js[0]]):
   A=p[a];B=p[b]
   if A[2]>B[2]+.01 or abs(A[2]-B[2])<.081:
    P.tige([A[0],A[2]+.02,-A[1]],[B[0],B[2]+.02,-B[1]],.109,(146,151,154),'metal',n=7,ferme=False)
 # arêtiers inférieurs des pavillons
 paires=[(38,1,2),(70,1,2),(73,2,1),(80,1,2),(280,0,1),(282,1,2),(283,0,1),(276,0,1)]
 for i,a,b in paires:
  p=data['Roof'][i][0];A=p[a];B=p[b]
  P.tige([A[0],A[2]+.02,-A[1]],[B[0],B[2]+.02,-B[1]],.12,ZINC,'metal',n=7,ferme=False)
def cheneau(P,l,r,z,d):
 P.bloc(l,r,z-.079,z+.093,d-.117,d+.119,ZINC,'metal',dos=True)
def chassis(P,x,z,d,t,w,h,c=(59,73,82)):
 # Châssis de toit sur le rampant, t en dénivelé par mètre.
 def rect(dx,ab,up):
  a=x-dx/2;b=x+dx/2;u=d+ab/2;v=d-ab/2;y=z-t*ab/2+up;y2=z+t*ab/2+up
  return np.array([[a,y,u],[b,y,u],[b,y2,v],[a,y2,v]])
 out=rect(w+.172,h+.167,.072)
 P.pont(rect(w+.172,h+.167,-.43),out,PLOMB,'metal')
 P.pont(out,rect(w,h,.074),ZINC,'metal')
 P.fan(rect(w,h,.075),c,'metal')
 P.fan(rect(.059,h,.085),PLOMB,'metal')
 P.fan(rect(w,.068,.084),ZINC,'metal')
def finitions(M,ailes,data):
 tour_pascalon(M);tour_nord(M)
 P,xs,zc,_=ailes['est']
 chapeau(P,xs,192.416,-.056,True)
 chapeau(P.sub(0,-12.535,0,0),[3.646,8.886],192.416,.01,True)
 P,xs,zc,_=ailes['ouest']
 chapeau(P,[P.L*.5],187.52,-.088)
 Q=Plan(M,q[43],P.a)
 chapeau(Q,[Q.L*.5],187.482,.061)
 chapeau(P.sub(P.L,0,P.L,-13.02),[6.22],187.516,.02)
 ligne_aretes(M,data)
 # Châssis du brisis en ardoise et puits de jour du quai.
 P,xs,z,_=ailes['sud']
 for j,x in enumerate(xs):
  zz=189.874+.0131*x
  chassis(P,x,zz,-1.883,.784,1.011,.922,(111,131,138))
 # Raccord de rive entre des hauteurs d'égout différentes
 a,b,c=data['Roof'][29][0][[7,6,5]]
 R=Plan(M,c,a);R.reglet(0,R.L,188.144,190.176,-.04,TAILLE)
 R.fan([[0,190.112,-.039],[R.L,189.758,-.04],[0,191.858,-.039]],PIERRE)
 for nom in ('sud3','quaiS','quaiN','nord3'):
  P,xs,z,_=ailes[nom]
  e=1 if nom in ('sud3','nord3')else 0
  for x in xs:
   chassis(P,x,191.642+.122*e,-4.695-.539*e,.309,1.623,3.654,(79,82,87))
   if nom in ('quaiS','quaiN'):
    Q=P.sub(P.L,-17.103,0,-17.103)
    chassis(Q,P.L-x,191.796,-4.16,.372,1.649,3.175,(79,82,87))
  cheneau(P,0,P.L,192.738,-8.25-e*.809)
 # Coupes et profils en zinc des pavillons et sous-faces.
 for nom in ['ouest','est']:
  P,_,z,_=ailes[nom]
  P.bloc(-1.033,P.L+1.031,z-.235,z-.034,-1.098,.922,CRAIE,dos=True)
  cheneau(P,-1.065,P.L+1.048,z+.012,.942)

