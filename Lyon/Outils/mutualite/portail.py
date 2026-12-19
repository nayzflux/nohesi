"""Façade à pan coupé. Modèle en mètres normalisé par la largeur du mur 42."""
from pierre import *

def arc(m,x,y,rx,ry,r0,r1,d0,d1,c,n=26,joint=.0):
    """Voussoirs d'une archivolte elliptique dans le plan de la façade."""
    for i in range(n):
        u=(i+joint*.5)*math.pi/n;v=(i+1.-joint*.5)*math.pi/n
        def p(t,r):return (x+(rx+r)*math.cos(t),y+(ry+r)*math.sin(t))
        pts=[p(u,r0),p(u,r1),p(v,r1),p(v,r0)]
        col=tone(c,[1.,1.015,.987,.98][i%4] if joint else 1.)
        m.skirt(pts,d0,d1,tone(col,.93))
        m.soup('stone').quad(*[(*q,d1) for q in pts],col)

def allegorie(m,x,y):
    """Lecture schématique du groupe pyramidal. Deux figures centrales et leurs drapés."""
    stone=m.soup('stone')
    def forme(dx,dy,depth,w,h,r,c=PIERRE,alpha=0):
        ellipsoide(stone,x+dx,y+dy,depth,w,h,r,c,12,8,alpha)
    def drape(dx,dy,h,amplitude,c):
        rows=[(0.,-.08,.92),(.21,-.055,.88),(.53,.04,.64),(.68,.015,.61),(.86,.01,.62),(1.,.04,.18)]
        def v(level,u):
            frac,f,large=level
            px=dx+amplitude*(u*large+f)
            d=.40+(.17*math.sin(math.pi*(u+1)*.5)+.07*math.cos(u*14.+frac*4.3))*(1-frac*.25)
            return (x+px,y+dy+frac*h,d)
        for l0,l1 in zip(rows,rows[1:]):
            for i in range(19):
                a=-1+2*i/19;b=-1+2*(i+1)/19
                stone.quad(v(l0,a),v(l0,b),v(l1,b),v(l1,a),tone(c,.98+.03*math.sin(i)))
    for dx,h,t in [(-2.41,1.28,-.35),(-1.83,1.72,-.13),(-1.33,2.14,-.27),(.96,2.10,.24),(1.6,1.69,.45),(2.29,1.38,.22)]:
        forme(dx,h-.17,.246,.174,.198,.136,CALCAIRE,t)
        forme(dx+.18*t,h*.47,.221,.319,h*.44,.2,SABLE,t)
        forme(dx-.26*t,.3,.34,.34,.27,.198,CALCAIRE)
        forme(dx-.54*t,.6,.35,.17,.35,.12,CALCAIRE,t+.5)
    for dx,h,t in [(-.59,2.54,-.27),(.15,3.22,.19)]:
        centre=dx-.33*t
        forme(dx,h-.26,.46,.206,.246,.213,MARBRE,t)
        forme(dx,h-.14,.39,.216,.188,.18,SABLE,t)
        forme(dx-t*.16,h-.29,.645,.056,.09,.061,PIERRE,t)
        forme(dx+.26*t,h-.51,.43,.128,.21,.122,CALCAIRE,t)
        forme(centre,h-.95,.397,.432,.59,.22,PIERRE,t)
        forme(centre,.8,.323,.551,.86,.27,CALCAIRE,t)
        drape(centre,.03,h-.54,.655,PIERRE)
    forme(-.30,2.45,.545,.156,.52,.148,MARBRE,-1.03)
    forme(-.86,2.12,.51,.127,.319,.117,MARBRE,-.64)
    forme(.607,2.06,.49,.136,.48,.126,MARBRE,.41)
    forme(-.85,1.47,.56,.14,.461,.148,PIERRE,.52)
    for j in range(12):
        forme(-2.7+.482*j,.113,.336,.282,.127,.25,PIERRE,math.sin(j)*.164)
    m.scene.counter['tympans_figures']+=1

def fanions(m,x,signe):
    s=m.soup('metal')
    p0=np.array([x,7.46,.13])
    p1=np.array([x+signe*.36,10.33,1.79])
    tige(s,p0,p1,.026,BRONZE)
    ellipsoide(s,*p1,.06,.081,.06,LAITON,8,5)
    bands=['203f77','e6e1d3','af3f42']
    cloth=m.soup('paint')
    def node(u,v):
        base=(p1+u*(p0-p1)*.48)
        return base+[signe*(-.04+v*(.26+.072*math.sin(11*v+u*3))), -v*(1.12-.10*math.sin(8*v)),v*(.43+.06*math.cos(10*v+u*4))]
    for j in range(12):
        for i in range(5):
            a=i/5;b=(i+1)/5;c=j/12;d=(j+1)/12
            points=[node(a,c),node(b,c),node(b,d),node(a,d)]
            cloth.quad(*points,bands[j//4])
            cloth.quad(*points[::-1],bands[j//4])
    m.scene.counter['drapeaux']+=1

def marquise(m,x):
    s=m.soup('metal');w=4.88
    # Nervures rayonnantes et couverture teintée. Aucun intérieur derrière ce verre.
    def point(v,t):
        out=.09+(2.19+.44*(1-v*v))*t
        z=4.52-.58*t+.21*math.sin(t*math.pi)+.14*(1-v*v)
        return (x+v*(w-.58*t),z,out)
    for i in range(26):
        v=-1+2*i/26;v1=-1+2*(i+1)/26
        for j in range(4):
            t=j/4;t1=(j+1)/4
            qs=[point(v,t),point(v,t1),point(v1,t1),point(v1,t)]
            c=['65777a','738283','829193','697b7d'][i%4]
            s.quad(*qs,c);s.quad(*qs[::-1],tone(c,.71))
            tige(s,qs[0],qs[1],.022,FER,5)
            if i==25:tige(s,qs[3],qs[2],.03,FER)
        a,b=point(v,1),point(v1,1)
        tige(s,a,b,.065,FER)
        h=np.array((0,-.157,0))
        s.quad(a+h,b+h,b,a,'515d5c')
        tige(s,a+h,b+h,.021,'747d78')
        for k in range(2):
            x0,y0,d0=np.array(a)+(np.array(b)-np.array(a))*(k+.5)/2+h
            cercle(m,x0,y0-.02,.067,d0,FER,12,.015,'metal')
    for side in (-1,1):
        for dx in (1.42,3.08):
            p1=(x+side*dx,4.95,.024);p2=point(side*dx/4.3,1)
            tige(s,p1,p2,.024,FER)
            ellipsoide(s,*p2,.061,.084,.061,BRONZE,7,5)
        for dz in [0.,.17]:
            a=(x+side*(w-.1),3.04+dz,.12);b=point(.987*side,.75+dz)
            tige(s,a,b,.036,FER)
    m.scene.counter['marquises']+=1

def portail(m):
    x=m.L*.5
    for side in (-1,1):
        a,b=sorted((x+side*3.018,x+side*x))
        assises(m,a,b,-.13,4.34,.235,'cdbfa9',.466)
        assises(m,a,b,4.34,18.55,.18,CALCAIRE,.307)
        cent=(a+b)*.5
        m.box(a,-.42,-.01,b,.58,.25,SABLE)
        corniche(m,a,b,.75,.29)
        m.box(cent-.71,1.157,.217,cent+.71,2.741,.294,'465050','metal')
        monture(m,cent-.68,1.194,cent+.68,2.7,.0,.064,.263,.335,BRONZE,'metal')
        m.box(cent-.48,1.62,.293,cent+.48,2.23,.301,'686d62','metal')
        m.box(a,18.21,.0,b,m.H+.28,.257,CALCAIRE,back=True)
        for y in (4.38,18.61,m.H+.19):corniche(m,a-.033,b+.033,y,.477)
        for i in range(3):
            xc=cent+(i-1)*.609
            m.box(xc-.195,18.67,.24,xc+.195,19.26,.46,SABLE)
            cercle(m,xc,19.14,.186,.47,PIERRE,16,.061)
            m.box(xc-.181,m.H-.515,.25,xc+.181,m.H+.06,.475,CALCAIRE)
            cercle(m,xc,m.H-.328,.156,.49,PIERRE,16,.048)
        crans(m,a,b,m.H-.07,.546)
    for dx,large in [(-2.162,1.18),(0,2.042),(2.162,1.18)]:
        cx=x+dx
        baie(m,cx,.07,3.744,large,d=-.475,bois='584333',detail=False)
        m.box(cx-large*.5,.014,-.468,cx+large*.5,.65,-.409,'4e392e','wood','barrier')
        for s in (-1,1):tige(m.soup('metal'),(cx+s*.098,.958,-.393),(cx+s*.098,1.572,-.393),.019,LAITON)
        for i,(y0,y1) in enumerate([(4.8,7.31),(8.56,10.94),(12.47,14.894)]):
            baie(m,cx,y0,y1,large,store=([.66,.35,.26] if not dx else [.06,.0,.53])[i],d=-.316,bois='d8ccb8')
            if i in (0,1):
                balustres(m,cx-large*.5,cx+large*.5,y0+.017,.485,.098,CALCAIRE)
            elif not dx:balustres(m,cx-large*.5,cx+large*.5,y0+.021,.566,.11,PIERRE)
            if i==0:
                m.box(cx-large*.5,7.412,.008,cx+large*.5,8.245,.11,SABLE)
                monture(m,cx-large*.5+.108,7.56,cx+large*.5-.108,8.128,0.,.05,.109,.14,PIERRE)
        for y in [10.986,15.019]:
            m.box(cx-large*.5,y,.04,cx+large*.5,y+.318,.193,CREUX)
            for i in range(5):
                xc=cx+(.5-(i+.55)/5)*large
                m.box(xc-.051,y+.01,.192,xc+.051,y+.298,.273,CALCAIRE)
    for dx in (-2.964,-1.297,1.297,2.964):
        chainage(m,x+dx,.145,3.84,.361,.229)
        chainage(m,x+dx,4.55,11.551,.427,.261)
        chainage(m,x+dx,12.02,15.223,.395,.216)
        if abs(dx)<2:
            for z in [4.876,11.224,14.98]:cercle(m,x+dx,z,.142,.338,MARBRE,16,.042)
    for y in (4.257,11.856,15.425):corniche(m,x-3.18,x+3.18,y,.418)
    for s in (-1,1):fanions(m,x+s*2.15,s)
    # Tympan. Rebord mince et large arc à claveaux de pierre.
    m.relief(contour(x-2.99,15.58,x+2.99,19.272,2.684,36),.0,.142,CREUX)
    allegorie(m,x,15.688)
    for s in (-1,1):
        xx=x+s*3.043
        m.box(xx-.093,15.536,.14,xx+.093,16.75,.309,PIERRE)
    arc(m,x,16.677,2.94,2.666,0.,.131,.12,.342,PIERRE,44)
    arc(m,x,16.677,2.94,2.666,.143,.302,.042,.257,SABLE,44)
    arc(m,x,16.677,2.94,2.666,.313,.425,.04,.321,PIERRE,44)
    arc(m,x,17.04,3.331,2.731,.0,1.108,.06,.285,CALCAIRE,33,.057)
    arc(m,x,17.04,3.331,2.731,1.096,1.31,.0,.411,PIERRE,42)
    arc(m,x,17.04,3.331,2.731,1.312,1.551,.0,.498,CALCAIRE,42)
    arc(m,x,17.04,3.331,2.731,1.551,1.72,.0,.574,PIERRE,42)
    arc(m,x,17.04,3.331,2.731,1.724,1.854,.0,.718,PIERRE,42)
    for i in range(31):
        a=(i+.5)*math.pi/31
        cx=x+4.719*math.cos(a);cy=17.04+4.119*math.sin(a)
        m.beam(cx-.095*math.cos(a),cy-.095*math.sin(a),cx+.095*math.cos(a),cy+.095*math.sin(a),.542,.112,PIERRE,'stone',True)
    m.box(x-.238,19.85,.267,x+.238,20.84,.432,PIERRE)
    cercle(m,x,20.36,.194,.453,SABLE,18,.077)
    marquise(m,x)
    m.closure(CALCAIRE)

def retour(m):
    for y0,y1,pas,d in [(-.13,4.34,.466,.172),(4.34,18.55,.307,.14),(18.91,20.93,.297,.12)]:
        assises(m,-.019,m.L+.019,y0,y1,d,CALCAIRE,pas)
    for y in (.75,4.38,18.61,21.06):
        corniche(m,-.064,m.L+.064,y,.32)
    if m.L>.23:crans(m,.0,m.L,20.817,.242)
    m.closure(CALCAIRE)
