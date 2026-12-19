"""Scooters, motos et trottinettes parqués, dessinés sans marque ni immatriculation."""
from atelier import *
ROUGE=(168,47,45)
VERT=(52,111,85)
BLEU=(46,71,97)
BLEU_NUIT=(34,50,73)
VIN=(116,39,48)
ALU=(136,142,146)
AMBRE=(214,128,45)
NOIR_MAT=(43,44,45)
RAYON=(94,99,106)
MIROIR=(135,157,166)
def cyl_x(m,x,y,z,long,rayon,col,n=10,mat='metal'):
 m.tube([x-long/2,y,z],[x+long/2,y,z],rayon,col,mat,n=n)
def axe(m,x,y,z,w,r,col,n=10):
 m.tube([x,y-w/2,z],[x,y+w/2,z],r,col,n=n)
def roue(m,x,rayon,ep,avant,teinte,retro=False):
 R=rayon;ri=R-ep
 bague(m,x,0,R,ri,ep,PNEU,n=24,l=8,width=1.09)
 bague(m,x,0,R,ri-ep+.009,.014,teinte,n=24,l=4,width=2.86)
 if retro:
  bague(m,x,0,R,ri-.02,.012,(201,197,174),n=24,l=4,width=4.75)
 for a in np.arange(6)*math.pi/3:
  qx=x+(.99*ri-ep)*math.cos(a);qz=R+(.99*ri-ep)*math.sin(a)
  m.tube([x+.027*math.cos(a-.52),0,R+.027*math.sin(a-.52)],[qx,0,qz],.020,teinte,n=5,r2=.011,cap=(False,False))
 axe(m,x,0,R,.21,.023,ALU,8)
 axe(m,x,0,R,.108,.053,NOIR_MAT)
 axe(m,x,-.052,R,.014,min(.119,ri-.078),ALU,16)
 axe(m,x,-.063,R,.015,.059,teinte)
 axe(m,x,0,R,.229,.016,INOX,6)
 m.box(x-.078,-.069,R+.023,.039,.037,.087,(110,69,55)if avant else FER,r=.008,k=1)
def garde_boue(m,x,R,y,r,t0,t1,col):
 angles=np.linspace(t0,t1,11)
 rings=[]
 for a in angles:
  # Le long de la tangente, le produit radial x gauche donne l'axe du cintre.
  ring=[]
  for dr,dy in [(-.017,-1.),(.002,-1.),(.013,-.6),(.016,.6),(.002,1.),(-.017,1.)]:
   ring.append([x+(R+r+dr)*math.cos(a),y*dy,R+(R+r+dr)*math.sin(a)])
  rings.append(np.array(ring))
 volume(m,rings,col)
def poste(m,genre,col,haut,x):
 # Colonne, demi-guidons, poignées, leviers et rétroviseurs sur tiges.
 m.path([(x-.086,-.36,haut+.024),(x-.039,-.25,haut+.022),(x,-.128,haut),
         (x,.128,haut),(x-.039,.25,haut+.022),(x-.086,.36,haut+.024)],.016,INOX,n=6)
 for s in (-1,1):
  m.tube([x-.039,s*.241,haut+.022],[x-.083,s*.363,haut+.024],.021,NOIR,n=7)
  m.tube([x-.02,s*.235,haut+.019],[x-.047,s*.261,haut+.022],.028,COAL,n=7)
  m.path([(x-.009,s*.209,haut+.025),(x+.029,s*.243,haut+.01),(x-.018,s*.34,haut-.002)],.007,ALU,n=5)
  m.path([[x-.018,s*.215,haut],[x-.008,s*.25,haut+.125],[x+.013,s*.342,haut+.185]],.008,GRIS,n=6)
  mirror=m.child(x+.01,s*.367,haut+.194,bearing=275+s*14,roll=-16*s)
  mirror.box(0,0,0,.135,.045,.077,COAL,r=.034,k=2)
  mirror.box(0,-.024,0,.112,.005,.056,MIROIR,'paint',r=.024,k=2)
 m.box(x-.014,0,haut,.13,.299,.087,NOIR_MAT,r=.032,k=2)
 m.child(x-.081,0,haut+.046,bearing=90,tip=-44).box(0,0,0,.17,.025,.092,(76,91,97),r=.012,k=1)
 if genre!='sport':
  # Optiques rondes et cerclages à l'ancienne.
  cyl_x(m,x+.035,0,haut-.011,.155,.091,col,12)
  cyl_x(m,x+.116,0,haut-.011,.035,.086,INOX,14)
  cyl_x(m,x+.137,0,haut-.011,.009,.071,LENTILLE,14,'paint')
  for s in (-1,1):
   m.tube([x+.01,s*.117,haut-.022],[x+.046,s*.175,haut-.047],.012,GRIS,n=6)
   cyl_x(m,x+.065,.175*s,haut-.047,.044,.026,AMBRE,8,'paint')
def topcase(m,col):
 for s in (-1,1):m.tube([-.62,s*.146,.696],[-.918,s*.155,.821],.019,INOX,n=6)
 m.box(-.832,0,.82,.34,.337,.044,NOIR_MAT,r=.02)
 inclinee(m,[(.838,-.805,.246,.321,.09),(.886,-.828,.351,.424,.123),(.98,-.84,.388,.448,.137)],NOIR_MAT,k=2)
 inclinee(m,[(.968,-.84,.389,.451,.14),(.991,-.84,.394,.452,.141),(1.04,-.817,.33,.365,.13),(1.062,-.794,.224,.252,.089)],col,k=2)
 m.box(-1.032,0,.958,.012,.222,.026,FEU,'paint',r=.005,k=1)
 m.box(-1.041,0,.915,.017,.05,.024,ALU)
def arriere(m,x,r,col):
 # Carter de transmission, amortisseur et silencieux.
 m.beam([x,0,r],[-.13,0,.319],.074,.12,FER)
 m.box(x*.68,.099,r+.022,.459,.093,.132,COAL,r=.06)
 axe(m,x,.131,r,.044,.085,GRIS,10)
 for s in (-1,1):
  m.tube([x+.04,.105*s,r+.042],[x+.11,.108*s,.64],.019,ALU,n=6)
  m.tube([x+.049,.105*s,r+.091],[x+.098,.106*s,.567],.029,(72,74,72),n=6)
 m.path([(-.18,-.104,.219),(-.28,-.156,.22),(-.56,-.161,.30)],.027,(105,96,87),n=7)
 m.tube([-.425,-.165,.254],[-.863,-.168,.361],.052,GRIS,n=9,r2=.074)
 m.tube([-.472,-.183,.261],[-.793,-.185,.345],.063,ALU,n=8,r2=.075)
 m.tube([-.812,-.168,.35],[-.882,-.167,.368],.032,NOIR,n=7)
 m.beam([-.667,0,.63],[-.842,0,.511],.145,.037,CIRE)
 m.tube([-.779,-.159,.637],[-.779,.159,.637],.019,COAL,n=7)
 m.box(-.804,0,.655,.039,.229,.064,FEU,'paint',r=.016)
 m.child(-.84,0,.54,roll=-19).box(0,0,0,.021,.229,.138,COAL,r=.006,k=1)
 m.child(-.854,0,.544,roll=-19).box(0,0,0,.008,.201,.111,CREME,'paint',r=.003,k=1)
 for s in (-1,1):cyl_x(m,-.798,s*.156,.637,.042,.024,AMBRE,7,'paint')
 # Béquille centrale légèrement enfoncée pour absorber les dévers.
 for s in (-1,1):
  m.tube([-.15,.088*s,.218],[-.285,.138*s,-.005],.015,FER,n=6)
  m.box(-.288,.136*s,.003,.077,.034,.02,FER)
def selle(m,col):
 carrosserie(m,[(-.83,.749,.092,.057,.024),(-.696,.754,.353,.128,.057),(-.456,.77,.387,.136,.054),
                 (-.356,.751,.388,.157,.052),(-.241,.714,.38,.119,.052),(-.078,.711,.294,.105,.043),(.022,.7,.116,.057,.023)],col,k=2)
 for s in (-1,1):
  m.path([(-.772,.108*s,.731),(-.655,.171*s,.759),(-.444,.198*s,.769),
          (-.279,.194*s,.708),(-.124,.164*s,.692)],.005,(80,79,71),n=4)
def two_wheeler(m,genre,col,coffre=False,vitrage=False,assise=NOIR_MAT,steer=0):
 moto=genre=='route'
 sport=genre=='sport'
 retro=genre=='retro'
 graphite=(58,62,68)if not retro else (140,147,146)
 x=.637 if moto else .618
 r=.284 if moto else (.253 if sport else .238)
 ep=.058 if not moto else .065
 f=m.child(x,0,0,bearing=180-steer)
 roue(f,0,r,ep,True,graphite,retro);roue(m,-x,r,ep+.005,False,graphite,retro)
 garde_boue(f,0,r,.088,.034,.42,2.94,col)
 garde_boue(m,-x,r,.086,.029,.81,3.10,NOIR_MAT)
 for s in (-1,1):
  f.tube([0,.091*s,r],[-.163,.098*s,.828],.028,INOX,n=7)
  f.tube([.006,.095*s,r-.018],[-.076,.097*s,r+.239],.038,FER,n=7,r2=.033)
 f.tube([-.146,0,.713],[-.223,0,.982],.055,COAL,n=8)
 arriere(m,-x,r,col)
 # Longeron, protection inférieure et raccord au carénage.
 carrosserie(m,[(-.45,.311,.176,.23,.053),(-.306,.278,.383,.226,.051),(.217,.251,.361,.132,.047),
                 (.335,.283,.221,.106,.043)],NOIR_MAT,k=2)
 if not moto:
  carrosserie(m,[(-.858,.657,.11,.105,.04),(-.729,.625,.38,.172,.074),(-.58,.608,.437,.252,.098),
                  (-.414,.551,.435,.301,.104),(-.217,.481,.409,.394,.123),(-.034,.455,.338,.354,.098),(.067,.37,.231,.169,.069)],col,k=3)
  for s in (-1,1):
   m.box(.059,.163*s,.302,.467,.104,.057,NOIR_MAT,r=.026,k=2)
   m.path([(-.776,.143*s,.661),(-.60,.208*s,.671),(-.27,.214*s,.58),(-.067,.191*s,.399)],.009,ALU,n=5)
   m.path([(-.324,.213*s,.337),(.14,.211*s,.254),(.27,.194*s,.329)],.011,variation(col,1.18),n=6)
  # Tablier avant à double courbure.
  inclinee(m,[(.249,.243,.124,.317,.057),(.322,.271,.171,.439,.061),(.521,.32,.184,.491,.074),
              (.688,.392,.236,.48,.092),(.813,.429,.229,.435,.104),(.937,.423,.157,.299,.059)],col,k=3)
  inclinee(m,[(.34,.189,.083,.32,.032),(.694,.277,.051,.367,.023),(.91,.34,.053,.248,.021)],COAL,k=2)
  if sport:
   inclinee(m,[(.561,.486,.198,.187,.055),(.682,.514,.264,.378,.111),(.834,.485,.291,.491,.128),
              (.963,.439,.262,.438,.116),(1.035,.407,.176,.316,.079)],col,k=3)
   inclinee(m,[(.614,.568,.063,.078,.027),(.769,.616,.091,.25,.041),
              (.918,.558,.107,.296,.048),(1.064,.43,.127,.234,.056)],CIRE,k=2)
   for s in (-1,1):
    m.path([(.641,s*.015,.696),(.646,s*.082,.752),(.605,s*.164,.834),(.557,s*.204,.889)],.024,LENTILLE,'paint',n=6)
    m.path([(.633,s*.058,.663),(.639,s*.128,.732),(.581,s*.195,.782)],.012,variation(col,1.3),'paint',n=6)
    m.tube([.544,s*.209,.862],[.514,s*.223,.889],.017,AMBRE,'paint',n=6)
    m.beam([.334,s*.236,.438],[.409,s*.237,.623],.034,.011,CIRE)
  else:
   for s in (-1,1):
    m.path([(.35,s*.199,.372),(.406,s*.227,.568),(.459,s*.213,.749),(.482,s*.176,.84)],.011,INOX,n=6)
    m.tube([.478,s*.164,.65],[.509,s*.131,.75],.021,CREME,'paint',n=7)
   m.tube([.419,0,.54],[.55,0,.816],.032,ALU,n=7)
   m.box(.54,0,.794,.02,.061,.053,(89,134,135),r=.01,k=1)
 else:
  # Roadster, moteur apparent et réservoir.
  carrosserie(m,[(-.111,.716,.146,.107,.051),(.031,.731,.367,.273,.098),(.172,.766,.432,.313,.13),
                 (.277,.788,.407,.278,.103),(.38,.735,.243,.161,.064)],col,k=3)
  m.pole(.217,0,.915,.928,.052,ALU,n=9)
  carrosserie(m,[(-.854,.687,.124,.075,.026),(-.68,.67,.316,.14,.061),(-.442,.651,.318,.146,.064),
                 (-.129,.595,.229,.118,.049)],col,k=2)
  for s in (-1,1):
   m.path([(-.708,.104*s,.654),(-.345,.173*s,.574),(-.108,.163*s,.296),
           (.16,.147*s,.271),(.329,.146*s,.62),(.401,.071*s,.777)],.026,(79,82,84),n=6)
   m.tube([-.026,.145*s,.297],[-.026,.251*s,.302],.021,FER,n=6)
   m.path([(.19,.084*s,.519),(.303,.093*s,.447),(.298,.095*s,.275),(.156,.095*s,.193),(-.194,.118*s,.201)],.021,(139,119,99),n=6)
  for a in (-1,1):
   m.tube([.024,0,.34],[.024+a*.134,0,.583],.142,NOIR_MAT,n=8)
   for i in range(5):
    m.box(.024+a*(.089+.011*i),0,.495+.023*i,.178,.317,.011,GRIS,r=.004,k=1)
  axe(m,.004,0,.356,.335,.121,GRIS)
  axe(m,.004,0,.356,.362,.089,FER)
  for s in (-1,1):
   for j in np.arange(6)*math.pi/3:axe(m,.004+.084*math.cos(j),.181*s,.356+.084*math.sin(j),.008,.009,ALU,5)
  cyl_x(m,.51,0,.846,.16,.114,NOIR_MAT,14)
  cyl_x(m,.592,0,.846,.032,.109,INOX,14)
  cyl_x(m,.612,0,.846,.014,.096,LENTILLE,14,'paint')
 selle(m,assise)
 poste(f,'sport'if moto else genre,col,.987 if moto else 1.029,-.234)
 if coffre:topcase(m,NOIR_MAT)
 if vitrage:
  # Bulle fumée traitée en surface réfléchissante, sans shader de fenêtre de bâtiment.
  base=.925 if not moto else .886
  inclinee(m,[(base,.543,.064,.186,.024),(base+.11,.484,.068,.296,.024),
              (base+.272,.419,.072,.296,.022),(base+.313,.395,.058,.222,.019)],(88,111,124),'metal',2)
  for s in (-1,1):
   m.path([(.548,s*.092,base),(.484,s*.148,base+.114),(.419,s*.149,base+.27),(.398,s*.11,base+.313)],.008,ALU,n=5)
def trottinette(m):
 indigo=(50,99,168)
 for x in (-.429,.429):
  bague(m,x,0,.119,.097,.022,PNEU,16,6,width=1.62)
  axe(m,x,0,.119,.066,.083,COAL,12);axe(m,x,0,.119,.089,.036,ALU,8)
  axe(m,x,0,.119,.099,.022,NOIR,7)
 for s in (-1,1):m.beam([-.451,s*.051,.118],[-.271,s*.065,.139],.023,.03,FER)
 m.box(0,0,.12,.688,.18,.072,indigo,r=.023,k=2)
 m.box(-.015,0,.157,.638,.166,.014,PNEU,r=.006)
 for s in (-1,1):m.box(-.124,s*.092,.118,.174,.008,.018,CREME,'paint')
 m.box(-.446,0,.253,.078,.079,.04,FEU,'paint',r=.013,k=2)
 garde_boue(m,-.429,.119,.045,.018,.37,2.96,COAL)
 m.tube([.249,0,.133],[.408,0,.323],.052,indigo,n=8,r2=.045)
 m.tube([.45,0,.163],[.247,0,1.203],.034,indigo,n=9,r2=.027)
 m.tube([.32,0,.816],[.249,0,1.191],.036,COAL,n=8,r2=.03)
 for s in (-1,1):
  m.tube([.43,s*.044,.114],[.391,s*.04,.351],.017,FER,n=6)
  m.tube([.25,s*.147,1.186],[.25,s*.286,1.186],.022,ROUGE,n=6)
 axe(m,.25,0,1.186,.375,.018,NOIR,8)
 m.box(.232,0,1.185,.108,.134,.072,COAL,r=.017,k=2)
 m.box(.301,0,1.191,.035,.083,.044,LENTILLE,'paint',r=.011,k=1)
 m.path([(.23,-.131,1.179),(.162,-.106,1.04),(.183,-.052,.905),(.325,-.026,.749)],.005,NOIR,n=4)
 m.tube([-.14,-.066,.12],[-.19,-.214,0],.011,GRIS,n=5)
if __name__=='__main__':
 jeu=Jeu()
 for genre in ['retro','route','sport']:
  m=Scene();two_wheeler(m.node([0,0,0]),genre,BLEU,True,True);list(paquets(m))
  print(genre,m.tally)

