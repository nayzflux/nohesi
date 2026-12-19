"""Les deux rampes du parking et le garde-corps inox du parvis Courmont."""
from atelier import *
ROCHE=(179,172,159)
DESSUS=(197,187,172)
FACE=(146,143,134)
OMBRE=(86,83,79)
RAMP=(165,164,154)
def ouvertures():
 features=[]
 for name,lo,hi,d1,d2 in [('sud',19.66,42.85,4.,7.57),('nord',62.7,80.34,4.055,7.65)]:
  coords=[(en(u,d)+O).round(6).tolist()for u,d in [(lo,d1),(lo,d2),(hi,d2),(hi,d1),(lo,d1)]]
  features.append(dict(type='Feature',geometry=dict(type='Polygon',coordinates=[coords]),properties=dict(cote=name,U0=lo,U1=hi,D0=d1,D1=d2,source='LiDAR Métropole de Lyon 2023 / 2024 et orthophotographie 5 cm')))
 sauvegarder(C/'ouvertures.geojson',dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=features))
 return [f['properties']for f in features]
def prisme(m,xa,xb,ya,yb,za,zb,ha,hb,c,mat='stone',role=None):
 def rang(z1,z2):return np.array([(xa,ya,z1),(xb,ya,z2),(xb,yb,z2),(xa,yb,z1)])
 assert xb>xa and yb>ya and ha>za and hb>zb
 volume(m,[rang(za,zb),rang(ha,hb)],c,mat,role)
def tranche(m,xa,xb,ya,yb,za,zb,ep,c,mat='stone',role=None):
 prisme(m,xa,xb,ya,yb,za-ep,zb-ep,za,zb,c,mat,role)
def faire_rampe(jeu,props):
 nord=props['cote']=='nord'; k='rampe-'+props['cote']
 lo,hi,c1,c2=(props[u]for u in ('U0','U1','D0','D1'))
 u0=hi if nord else lo
 L=hi-lo;b=(c2-c1)*.5;dc=(c1+c2)*.5
 sens=-1. if nord else 1.
 x0=en(u0,dc);az=angle(N*sens);H=167.
 def en_r(x,y):return en(u0+sens*x,dc-sens*y)
 def h(x):
  if nord:
   return np.interp(x,[0,3.8,5.6,15,16.75,L],[167.493,167.29,167.005,165.315,165.012,164.836])-H
  return np.interp(x,[0,3.64,4.6,11.3,18.3,21.3,L],[168.254,168.058,167.937,166.715,165.47,164.955,164.617])-H
 def sommet(x,y):
  if nord:return 168.375-.008*y+.00817*x-H
  return 169.102+.014*y-.0235*x-H
 def bati(m):
  terrain=jeu.sol
  def bord(x,y):
   pos=en_r(0.,y)
   if nord:return float(ground(*pos))-H
   return terrain.z(*(pos-sens*T*.004))-H
  def hauteur(x,y):
   t=max(0.,1.-x/1.2)
   return h(x)+(bord(0.,y)-h(0))*t
  # Premier mètre raccordé au maillage extérieur, puis interpolation sur l'axe LiDAR.
  xs=np.unique(np.r_[np.linspace(0,L,int(L/.25)+1),.8,1.2,L])
  ys=np.linspace(-b-.055,b+.055,13)
  vertices=[];faces=[];couleurs=[]
  for j,x in enumerate(xs):
   for i,y in enumerate(ys):
    v=len(vertices);vertices.append([x,y,hauteur(x,y)])
    legere=.945+.047*math.cos(y*4.28)
    absorption=1.-.84*max(0., (x-(L-5.8))/5.8)**1.65
    couleurs.append(variation(RAMP,legere*absorption))
    if j and i:
     a=v-len(ys)-1
     faces.extend([[a,v-1,v],[a,v,a+1]])
  m.mesh(vertices,faces,couleurs,'concrete','barrier')
  # Bavettes sous les sols limitrophes. Aucun surplomb visible sur la chaussée.
  for s in (-1,1):
   for a,bx in zip(xs[::6],np.r_[xs[6::6],xs[-1]+.001]):
    if a>=L-.005:continue
    bx=min(L,bx)
    y0,y1=sorted([s*(b-.02),s*(b+.98)])
    def pied(x):
     return jeu.sol.z(*en_r(x,s*(b+.78)))-H-.124
    tranche(m,a,bx,y0,y1,pied(a),pied(bx),.19,FACE,'stone','decor')
  for y1,y2 in zip(ys[:-1],ys[1:]):
   z1=hauteur(0,y1);z2=hauteur(0,y2)
   quad(m,(-.98,y1,z1-.115),(.01,y1,z1-.004),(.01,y2,z2-.004),(-.98,y2,z2-.115),FACE,'stone')
  zfond=167.59-H if nord else 167.77-H
  tranche(m,L-.12,L+.98,-b-.95,b+.95,zfond-.11,zfond-.11,.19,FACE,'stone')
  # Chasses-roues, bandes de rive et les joints de la surface striée.
  for s in (-1,1):
   y=s*(b-.285)
   for a,bx in zip(xs[:-1],xs[1:]):
    p0,p1=hauteur(a,y),hauteur(bx,y)
    tranche(m,a,bx,y-.067,y+.067,p0+.11,p1+.11,.18,FACE,'stone','barrier')
   for x in np.arange(2.4,L-1.,2.15):
    y0=s*(b-.203)
    m.box(x,y0,h(x)+.297,.214,.018,.055,(185,173,142),'paint',r=.011,k=1)
  for a in np.arange(1.58,L-.4,.73):
   bx=a+.016
   tranche(m,a,bx,-b+.34,b-.34,h(a)+.002,h(bx)+.002,.013,(114,114,106),'stone')
  # Parapet à vide horizontal, couronnement de pierre par modules et piles.
  for s in [-1,1]:
   y=s*b
   nb=8 if nord else 10
   joints=np.linspace(0,L,nb+1)
   for i,(a,bx) in enumerate(zip(joints[:-1],joints[1:])):
    za,zb=sommet(a,y),sommet(bx,y)
    pied_a=min(h(a)-.11,-.15);pied_b=min(h(bx)-.11,-.15)
    c=variation(ROCHE,(1.,.992,.96,1.025,.98)[(i+(s+1)*2)%5])
    prisme(m,a,bx,y-.242,y+.242,pied_a,pied_b,za-.44,zb-.44,c,'stone','barrier')
    tranche(m,a,bx,y-.252,y+.252,za-.433,zb-.433,.059,OMBRE)
    tranche(m,a,bx,y-.32,y+.32,za-.366,zb-.366,.085,c)
    tranche(m,a+.009,bx-.009,y-.315,y+.315,za-.018,zb-.018,.235,c,'stone','barrier')
    tranche(m,a+.009,bx-.009,y-.297,y+.297,za,zb,.023,variation(DESSUS,1-.022*(i%3)))
    if i:tranche(m,a-.011,a+.011,y-.285,y+.285,za-.027,za-.027,.203,OMBRE)
    for x in [a]if i else [a+.105]:
     t=sommet(x,y)
     m.box(x,y,t-.315,.213,.447,.225,FACE,'stone',role='barrier')
   m.box(L-.10,y,sommet(L,y)-.316,.19,.441,.23,FACE,'stone')
  # Les accès n'ouvrent pas sur une reproduction du sous-sol. Une seule face terminale opaque.
  z=sommet(L,0)
  m.box(L-.014,0,z-.226,.592,2*b+.34,.394,ROCHE,'stone',r=.015,k=1,role='barrier')
  m.box(L-.014,0,z-.018,.62,2*b+.35,.039,DESSUS,'stone',r=.008,k=1)
  m.box(L-.013,0,z-.647,.49,2*b+.30,.465,FACE,'stone',role='barrier')
  m.box(L+.033,0,(h(L)+z-.94)*.5,.165,2*b+.37,z-h(L)-.48,(23,25,26),'metal',role='barrier')
  # Fente sous le linteau, ventilation métallique et réflecteurs.
  m.box(L-.271,0,z-.75,.032,2*b-.45,.188,(57,61,61),'metal')
  for j in range(3):m.box(L-.294,0,z-.695-j*.052,.055,2*b-.47,.015,(92,92,87),'metal')
  for s in (-1,1):
   m.box(L-.308,s*(b-.42),z-.523,.032,.205,.048,(190,186,158),'paint')
  # Écran intérieur ponctuel de couleur moins claire pour garder le fond de la trémie dans l'ombre.
  for side in (-1,1):
   y=side*(b-.2415)
   for i,x in enumerate(np.linspace(L-4.1,L-.2,7)):
    a=x-.325;bx=x+.325
    prisme(m,a,bx,y-.009,y+.009,h(a)+.07,h(bx)+.07,sommet(a,y)-.61,sommet(bx,y)-.61,
           variation(FACE,.88-i*.081),'stone')
 jeu.modele(k,bati,'Rampe automobile extérieure de la façade du Rhône, parapets à jour, pas de sous-sol jouable')
 jeu.disposer(k,k,x0,az,'rampe de parking','LiDAR Grand Lyon, orthophotographie, IGN 14/11/2025',z=H)
 p=zone((lo,c1+.53,hi,c2-.5))
 d=(p[:,0]-u0)*sens
 sample=(d>1.3)&(d<L-1.6)
 z=p[sample,2]
 ecart=abs(z-h(d[sample])-H)
 jeu.rapports[k]=dict(points=len(z),mediane_m=float(np.median(ecart)),p95_m=float(np.quantile(ecart,.95)),
                       pente_max_pct=float(-100*np.min(np.diff(h(np.linspace(0,L,361)))/(L/360))))
def mains_courantes(jeu):
 with np.load(R/'Cache/hotel/marches.npz')as f:
  SA=f['A']-O;ST=f['T'];SN=f['N']
 def escal(u,d):return SA+u*ST+d*SN
 # Profilés jumelés cintrés aux extrémités, sur montants en Y d'après IGN du 03/03/2026.
 def une(nom,u,d,longueur,direction,debut,fin,appuis):
  angle_long=angle(np.array([direction[1],-direction[0]]))
  pos=escal(u,d)
  z0=jeu.sol.z(*pos)
  z1=jeu.sol.z(*(pos+direction*longueur))
  def dessus(x):
   return .927+(z1-z0)*np.clip((x-debut)/(fin-debut),0.,1.)
  def construire(m):
   r=.102;segments=9
   tracks=[]
   for a in np.linspace(-math.pi/2,math.pi/2,segments):
    tracks.append((longueur+r*math.cos(a),r*math.sin(a),dessus(longueur)))
   tracks.extend((x,r,dessus(x))for x in [fin,debut])
   for a in np.linspace(math.pi/2,3*math.pi/2,segments):
    tracks.append((r*math.cos(a),r*math.sin(a),dessus(0.)))
   tracks.extend((x,-r,dessus(x))for x in [debut,fin])
   m.path(tracks,.022,INOX,n=8,loop=True)
   for a in np.linspace(.212,longueur-.212,appuis):
    hz=jeu.sol.z(*(pos+direction*a))-z0
    z=dessus(a)
    m.pole(a,0,hz-.062,z-.22,.026,(126,133,132),n=10,role='barrier')
    m.stack(a,0,[(hz-.02,.055),(hz+.015,.055),(hz+.023,.04)],GRIS,n=10)
    for side in (-1,1):
     m.tube([a,0,z-.256],[a,side*r,z],.017,INOX,n=7)
   for end in (debut,fin):
    for side in (-1,1):
     m.tube([end-.015,side*r,dessus(end)],[end+.015,side*r,dessus(end)],.0235,(110,115,113),n=8)
  jeu.modele(nom,construire,'Main courante double en inox à supports fourchus')
  jeu.disposer(nom,nom,pos,angle_long,'main courante','PCRS 12018418–12018444, orthophotographie et LiDAR, Panoramax IGN 03/03/2026',z=z0)
 une('retour-sud',4.42,2.025,4.42,ST,.38,4.,4)
 for i,(u,d,fin) in enumerate([(12.70,2.87,6.87),(23.43,2.90,6.06),(34.41,2.86,5.07)]):
  une('volee-basse-'+str(i+1),u,d,fin-d,SN,.44,fin-d-.37,4 if i==0 else 3)
 for i,(u,d,fin) in enumerate([(23.39,9.43,11.54),(34.32,8.35,10.76),(44.83,6.98,9.84),(58.28,6.13,8.52)]):
  une('volee-haute-'+str(i+1),u,d,fin-d,SN,.36,fin-d-.315,3)
def obstacles(jeu):
 def potelet(n):
  n.stack(0,0,[(-.095,.035),(.745,.035),(.776,.032),(.79,.024)],GRIS,n=10,role='barrier')
  n.pole(0,0,.68,.728,.036,CREME,'paint',10)
 jeu.modele('potelet-inox',potelet,'Potelet de délimitation de la livraison')
 for u,d,xy,props in mobilier('habillage'):
  if 584038<=props['gid']<=584047:
   jeu.disposer('pcrs-'+str(props['gid']),'potelet-inox',xy,angle(N),'potelet','PCRS habillage, orthophotographie et Panoramax IGN',gid=props['gid'])
def ouvrages(jeu):
 for props in ouvertures():faire_rampe(jeu,props)
 mains_courantes(jeu);obstacles(jeu)
if __name__=='__main__':
 jeu=Jeu();ouvrages(jeu);print(jeu.rapports);jeu.sauver()

