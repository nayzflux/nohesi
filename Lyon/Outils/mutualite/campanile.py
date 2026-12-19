"""Campanile octogonal. L'assise, les directions et le pinacle viennent de la maquette 2018."""
from pierre import *

def cadran(m,x,y):
    # L'heure de démonstration est fixe. Aucun mouvement de l'horloge n'est revendiqué.
    p=[(x+1.00*math.cos(i*math.tau/64),y+1.00*math.sin(i*math.tau/64)) for i in range(64)]
    m.relief(p,.09,.364,'484641','metal')
    for radius,d,c,w in [(1.00,.384,BRONZE,.057),(.945,.392,'776650',.077),(.868,.383,'efe7d5',0),(.823,.397,'978465',.018),(.688,.395,BRONZE,.013)]:
        cercle(m,x,y,radius,d,c,64,w,'metal')
    def main(alpha,a,b,width,z,c):
        theta=alpha*math.tau
        m.beam(x+a*math.sin(theta),y+a*math.cos(theta),x+b*math.sin(theta),y+b*math.cos(theta),z,width,c,'metal')
    for i in range(60):
        start,width=(.652,.051) if i%5==0 else (.758,.017)
        main(i/60,start,.795,width,.402,'343733')
    main((10+10/60)/12,-.121,.52,.064,.412,'343733')
    main(10/60,-.116,.709,.043,.423,'32312b')
    cercle(m,x,y,.078,.439,BRONZE,16,mat='metal')
    m.scene.counter['cadrans']+=1

def oculus(m,centre):
    x=m.L*.5
    dep=np.linalg.norm(m.w['left']+x*m.w['u']-centre)
    y=m.H+1.36;d=2.697-dep
    # Collerette circulaire d'un œil-de-bœuf en relief, enchâssé dans l'ardoise.
    p=[(x+.537*math.cos(j*math.tau/30),y+.537*math.sin(j*math.tau/30)) for j in range(30)]
    m.relief(p,d-.92,d,'7a8984','metal')
    cercle(m,x,y,.526,d+.073,ZINC,40,.116,'metal')
    cercle(m,x,y,.409,d+.037,'293638',40,mat='metal')
    cercle(m,x,y,.382,d+.066,'465453',40,.031,'metal')
    for i in range(-3,4):
        h=.085*i;w=(.329**2-h**2)**.5
        m.box(x-w,y+h-.018,d+.004,x+w,y+h+.011,d+.063,'405052','metal')

def tour(m,centre):
    x=.5*m.L
    m.box(-.045,-.208,.0,m.L+.045,.375,.145,SABLE)
    for h in (.56,3.073,m.H-.212):corniche(m,-.087,m.L+.087,h,.295)
    crans(m,.02,m.L-.02,m.H-.488,.215)
    if m.w['index']%2==1:
        baie(m,x,.835,2.617,min(m.L*.54,1.52),arc=.131,bois='535652')
        m.box(x-1.11,2.662,.017,x+1.11,2.785,.199,PIERRE)
        for side in (-1,1):
            cx=x+side*(x-.166)
            chainage(m,cx,.807,2.702,.27,.11)
            chainage(m,cx,3.398,m.H-.578,.382,.154)
            for dx in [-.058,.061]:
                m.box(cx+dx-.012,3.78,.194,cx+dx+.012,m.H-1.17,.202,SABLE)
        # Champ ajouré de la lanterne et ses meneaux.
        a=x-.856;b=x+.856
        m.box(a,3.873,.01,b,10.38,.058,'47423d','metal')
        monture(m,a-.015,3.847,b+.015,10.367,.0,.135,.013,.124,PIERRE)
        for j in range(25):
            z=4.034+j*.161
            m.box(a,z,.061,b,z+.019,.104,'726958','metal')
        for q in range(5):
            xx=a+.075+q*(b-a-.15)/4
            m.box(xx-.038,3.852,.059,xx+.038,8.398,.162,'a39079','metal')
        for z in [4.085,4.987,5.891,6.795,7.699,8.603]:
            m.box(a,z,.138,b,z+.059,.169,'9b876d','metal')
        for z in [3.733,7.771]:
            m.box(a-.132,z,.014,b+.132,z+.156,.25,SABLE)
        for cx in [x-.615,x,x+.615]:
            m.box(cx-.166,3.348,.042,cx+.166,3.733,.161,PIERRE)
        cadran(m,x,8.987)
        oculus(m,centre)
    else:
        chainage(m,x,.729,2.79,m.L*.53,.136)
        chainage(m,x,3.467,m.H-.598,m.L*.632,.169)
        for z in (4.146,9.608):
            cercle(m,x,z,.189,.24,SABLE,18,.052)
        # Statues d'amortissement droit sur socle aux angles du tambour.
        m.box(x-.198,3.141,.163,x+.198,3.525,.609,PIERRE,back=True)
        for z,r,h in [(3.702,.142,.227),(3.951,.172,.177),(4.142,.079,.102)]:
            ellipsoide(m.soup('metal'),x,z,.417,r,h,r,'4d615d',10,7)
    m.closure(CALCAIRE)

def toiture(scene,b):
    # Le pinacle n'excède pas la cote source. Les huit premiers pans triangulaires
    # sont remplacés par des assises bombées qu'épousent les nervures.
    sommet=np.array(b['Roof'][0][0][0],dtype='d')
    base=np.array([r[0] for r in b['Roof'][:8]],dtype='d').reshape(-1,3)
    z0=base[:,2].min()-.047
    z1=sommet[2]
    metal=Soup(False);roof=Soup(False)
    def pt(t,r,z):return (sommet[0]+r*math.cos(t),sommet[1]+r*math.sin(t),z)
    def couronne(a,b,col,s=metal,n=64):
        for j in range(n):
            t=math.tau*j/n;t1=math.tau*(j+1)/n
            s.quad(pt(t,*a),pt(t1,*a),pt(t1,*b),pt(t,*b),col)
    profil=[(.002,z0-.122),(2.783,z0-.122),(2.854,z0-.058),(3.015,z0-.035),
            (3.113,z0+.033),(3.101,z0+.091),(2.982,z0+.128),(2.925,z0+.216),(2.786,z0+.234)]
    for a,c in zip(profil,profil[1:]):couronne(a,c,ZINC)
    def ring(v):
        return 2.786*math.cos(v*1.50),z0+.234+(z1-z0-1.141)*math.sin(v*1.50)
    for j in range(26):
        a,b1=ring(j/26),ring((j+1)/26)
        couronne(a,b1,tone('657476',[1.,1.02,.985,1.01][j%4]),roof)
        if j>1:couronne(a,(a[0]+.018,a[1]+.026),'525f60',roof)
    for i in range(16):
        t=i*math.tau/16+.087
        for j in range(13):
            r,h=ring(j/13);r1,h1=ring((j+1)/13)
            tige(metal,pt(t,r+.019,h),pt(t,r1+.019,h1),.053 if i%2==0 else .03,ZINC,5)
    top=[ring(1.),(.339,z1-.892),(.361,z1-.811),(.233,z1-.729),
         (.121,z1-.705),(.118,z1-.62),(.157,z1-.564),(.136,z1-.485),(.062,z1-.433),(.009,z1)]
    for i,(a,c) in enumerate(zip(top,top[1:])):
        couronne(a,c,LAITON if i in (5,6,7) else '52706c',n=24)
    scene.extend(('metal','decor',''),*metal.arrays())
    scene.extend(('roof','decor',''),*roof.arrays())
    scene.counter['couvertures_campanile']+=1
