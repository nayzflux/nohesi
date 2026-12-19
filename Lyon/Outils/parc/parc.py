"""Construction déterministe du parc de circulation lyonnais, sans asset tiers.

Unité mètre, centre au sol, axes +X avant, +Y gauche, +Z haut.
Les gabarits et styles sont des synthèses originales de silhouettes courantes.
"""
import json
from dataclasses import dataclass
from math import sin, cos, pi, sqrt, exp
from pathlib import Path
import numpy as np
from geometrie import Mesh, vec, unit, mix, lerp, rng, rounded

OUT=Path(__file__).resolve().parents[2]/'Cache'/'parc'
MET,BLK,RUB,PL,GL,FAB,WHITE,RED,LED,CAR='metal','blackmetal','rubber','plastic','glass','fabric','light','redlight','screen','carpaint'
DARK='20242a'; GASKET='15181d'; TIRE='28292a'; RIM='b9bec5'; CHROME='c9d2d7'; TINT='2d4556'; PAINT='ffffff'
UP=(0,0,1); DOWN=(0,0,-1)
BUS_DOORS=((-5.38,-4.16),(-.49,.761),(4.34,5.56))
@dataclass(frozen=True)
class Spec:
    kind:str
    length:float
    width:float
    height:float
    xr:float
    xf:float
    radius:float
    tire:float
    clearance:float
    belt:float
    xrear:float
    xfront:float
    peakrear:float
    peakfront:float
    roofwidth:float
    split:float
    corners:float

MODELS=[
    Spec('citadine',4.08,1.77,1.47,-1.34,1.25,.309,.191,.145,1.008,-1.923,.934,-1.465,.205,.696,-.345,.240),
    Spec('break',4.79,1.864,1.448,-1.350,1.468,.334,.222,.143,1.022,-2.253,.965,-1.916,.152,.737,-.455,.290),
    Spec('suv',4.406,1.863,1.630,-1.36,1.354,.356,.226,.199,1.086,-2.050,1.043,-1.590,.303,.739,-.362,.247),
    Spec('utilitaire',5.220,1.966,1.992,-1.682,1.602,.341,.219,.190,1.170,-2.552,1.795,-2.436,1.148,.847,.432,.180),
    Spec('bus',12.018,2.540,3.257,-3.024,2.884,.479,.278,.231,1.102,-5.993,5.984,-5.932,5.875,1.216,1.882,.196)
]

def wheel(mesh,v,x,s):
    """Enveloppe de pneu fermée, épaulement, jante, moyeu et branches."""
    mesh.group='roues'
    bus=v.kind=='bus'
    commercial=bus or v.kind=='utilitaire'
    cy=v.width*.5-(.062 if bus else .036)
    r=v.radius; tw=v.tire
    rel=.644 if commercial else dict(citadine=.663,suv=.695,**{'break':.706})[v.kind]
    rj=r*rel
    n=28 if bus else 24
    a=np.arange(n)*s*(2*pi/n)
    axis=vec([0,s,0])
    def ring(rad,d):
        return np.column_stack((x+rad*np.cos(a),np.full(n,s*(cy-d)),r+rad*np.sin(a)))
    def face(rad,d,t):return [x+rad*cos(t),s*(cy-d),r+rad*sin(t)]
    def turn(mat,color,prof):
        rows=[ring(rad,d) for rad,d in prof]
        mesh.grid(mat,color,rows,loop=True)
    def disk(mat,color,rad,d):
        mesh.poly(mat,color,ring(rad,d),axis)
    turn(RUB,'28282a',[(rj*.956,tw*.105),(rj*1.012,.013),(r*.826,.0),(r*.939,.009),(r*.989,.026),(r,tw*.206),(r,tw*.812),(r*.948,tw*.96),(rj,tw)])
    # Rainures sur la bande de roulement et bord de jante clair.
    for t in (.312,.477,.652):
        turn(RUB,'16181a',[(r+.00012,t*tw),(r+.00012,(t+.029)*tw)])
    turn(RUB,'1a1c1f',[(r*.837,-.00075),(r*.868,.0017)])
    turn(MET,'7b8087',[(rj*.89,.021),(rj*.91,.010),(rj*.99,.007),(rj*1.011,.013)])
    turn(MET,'e4e6e9',[(rj*.933,.0086),(rj*.973,.007)])
    disk(BLK,'151a20',rj*.902,.049)
    mesh.poly(RUB,'151619',ring(rj,tw),-axis)
    if commercial:
        turn(MET,'858b8e',[(.1*rj,.006),(.38*rj,-.008),(.65*rj,.018),(.92*rj,.008)])
        disk(BLK,DARK,.334*rj,-.0088)
        disk(MET,'adb2b4',.241*rj,-.010)
        for t in rng(0,2*pi,10 if bus else 8)[:-1]:
            mesh.poly(BLK,'212321',[face(.57*rj,.012,t-.103),face(.77*rj,.01,t-.127),face(.781*rj,.01,t+.126),face(.576*rj,.013,t+.09)],axis)
    else:
        disk(MET,'666970',.694*rj,.042)
        disk(BLK,'242830',.50*rj,.041)
        disk(MET,'a9b0b4',.295*rj,.003)
        disk(BLK,'222832',.193*rj,.002)
        count=5 if v.kind!='break' else 7
        sweep={'citadine':.06,'break':.14,'suv':.224}[v.kind]
        for t in np.arange(count)*2*pi/count:
            outline=[(.226,.003,-.436),(.620,.002,sweep*.5-.133),(.948,.009,sweep-.119),
                     (.956,.009,sweep+.128),(.678,.001,sweep*.44+.168),(.226,.003,.441)]
            poly=[face(rj*a,d,t+c) for a,d,c in outline]
            mesh.poly(MET,RIM if v.kind!='suv' else '70767c',poly,axis)
            mesh.poly(MET,'dbdfe0',[face(a*rj,d-.001,t+c) for a,d,c in [(.29,.003,-.27),(.928,.008,sweep-.121),(.936,.008,sweep-.004),(.452,.002,-.04)]],axis)
            for i in [0,1,3]:
                p0,p1=poly[i],poly[i+1]
                vec0=axis*.026
                edge=np.array(p1)-np.array(p0)
                mesh.poly(BLK,'4a5159',[p0,p1,p1-vec0,p0-vec0],np.cross(edge,axis)*s)
        for t in np.arange(5)*2*pi/5:
            mesh.poly(BLK,'171d23',[face(rj*rr,.001,t+b) for rr,b in [(.206,-.07),(.26,-.063),(.26,.063),(.206,.07)]],axis)

class Vehicle:
    def __init__(self,v):
        self.v=v;self.m=Mesh();self.kind=v.kind;self.l=v.length*.5;self.w=v.width*.5
        self.van=v.kind=='utilitaire';self.suv=v.kind=='suv'
        self.bus=v.kind=='bus';self.estate=v.kind=='break'; self.city=v.kind=='citadine'
        self.A=v.radius+(.067 if self.suv else .052 if self.bus else .045)
        self.toparch=v.radius+self.A+.055
        self.base=v.clearance
        self.r=v.radius
        self.mat=(PL,'f0ebdc') if self.bus else (CAR,PAINT)
        self.facing=lambda side: vec((0,side,0))
        self.ending=lambda end: vec((end,0,0))

    def width(self,x):
        corner=self.v.corners
        along=max(0,abs(x)-self.l+corner)
        roundoff=corner-sqrt(max(0,corner**2-along**2))
        if self.bus or self.van:return self.w-roundoff
        return self.w-roundoff-.029*(abs(x)/self.l)**3

    def belt(self,x):
        v=self.v
        if self.bus:return v.belt
        if self.van:
            return v.belt-.013*x-.178*max(0,(x-v.xfront)/(self.l-v.xfront))**1.25
        fall=.149 if self.city else .146 if self.suv else .117
        return (v.belt-.024*x-.067*max(0.,(x-.1)/(self.l-.1))**2
                -fall*max(0,(x-v.xfront)/(self.l-v.xfront))**1.5)

    def shapeY(self,x,z):
        belt=self.belt(x)
        if self.bus:
            return self.width(x)-lerp([(self.base,.036),(.282,.009),(.47,.0),(.93,.005),(belt,.012)],z)
        t=(z-self.base)/(belt-self.base)
        ck=.53 if self.van else 1
        lower=.061 if self.suv else .051
        inset=lerp([(0,lower),(.076,.03),(.22,.017),(.52,.009),(.75,0),(.817,.001),(.855,.006),(.95,.021),(1.,.04)],t)*ck
        return self.width(x)-inset

    def capShift(self,y,z,end):
        t=min(1.,abs(y)/self.w)
        q=(z-self.base)/(self.belt(end*self.l)-self.base)
        curv=(.018 if self.bus else .034 if self.van else .11 if end>0 else .058)
        bend=lerp([(0,.064),(.085,.012),(.22,0),(.49,.0),(.65,.018),(.79,.014),(1,.028)],q)
        return t*t*curv+bend

    def side(self,x,s,z,d=.0):
        y=self.shapeY(x,z)
        weight=max(0,1-(self.l-abs(x))/.48)**1.43
        e=1 if x>0 else -1
        return vec((x-e*self.capShift(y,z,e)*weight,s*(y+d),z))

    def front(self,e,y,z,d=0):
        return vec((e*(self.l-self.capShift(y,z,e)+d),y,z))

    def base_rows(self):
        v=self.v
        # Un fond continu dans les baies, sans traverser les pneus.
        xs=[]
        R=self.A
        def straight(a,b):
            return [(x,self.base) for x in rng(a,b,max(2,int((b-a)/(.865 if self.bus else .45))))[:-1]]
        suffix=[]
        for s in (-1,1):
            t=self.l-v.corners
            suffix.extend([s*(t+v.corners*sin(a)) for a in rng(0,pi/2,5)])
        at=-self.l
        for c in [v.xr,v.xf]:
            xs+=straight(at,c-R-.007)+[(c-R-.007,self.base)]
            xs += [(c+R*cos(t),self.r+R*sin(t)) for t in rng(pi,0,14)]
            at=c+R+.007
        xs+=straight(at,self.l)+[(self.l,self.base)]
        if self.bus:suffix.extend(x for ends in BUS_DOORS for x in ends)
        for x in suffix+[v.xfront,v.xrear]:
            if abs(x)<self.l and min(abs(x-c) for c in [v.xr,v.xf])>R+.009 and all(abs(x-h[0])>1.e-5 for h in xs):
                xs.append((x,self.base))
        return sorted(xs)

    def shell(self):
        m=self.m;v=self.v
        m.group='caisse'
        rows=self.base_rows()
        cap_levels=[0,.085,.22,.49,.65,.79,1] if self.bus else [0,.085,.22,.49,.65,.79,.855,.950,1]
        for s in [-1,1]:
            # Bande inférieure, passages de roues découpés et lignes de lumière longitudinales.
            m.group='caisse'
            level=[0,.19,.52,1] if self.bus else [0,.18,.46,.74,1]
            g=[[self.side(x,s,mix(btm,self.toparch,t)) for x,btm in rows] for t in level]
            g+=[[self.side(x,s,mix(self.toparch,self.belt(x),t)) for x,btm in rows] for t in ((.26,.60,1.) if self.bus else (.26,.60,.84,1.))]
            for i,(x,btm) in enumerate(rows):
                k=max(0.,1-(self.l-abs(x))/.374)
                if k==0:continue
                for row,t in zip(g,cap_levels):
                    z=mix(row[i][2],mix(btm,self.belt(x),t),k)
                    row[i]=self.side(x,s,z)
            paint=(PL,'a2162b') if self.bus else self.mat
            if self.bus and s<0:
                for i in range(len(rows)-1):
                    h=(rows[i][0]+rows[i+1][0])*.5
                    if not any(a<h<b for a,b in BUS_DOORS):
                        m.grid(*paint,vec(g)[:,i:i+2],self.facing(s))
            else:m.grid(*paint,g,self.facing(s))
            m.grid(BLK,'292b30',[g[0],[vec((p[0],s*(self.w-v.tire-.11),p[2])) for p in g[0]]],DOWN)
            m.grid(RUB,'17191c',[[vec((p[0],s*(self.w-v.tire-.11),max(self.base,p[2]))) for p in g[0]],
                                  [vec((p[0],s*(self.w-v.tire-.11),self.base)) for p in g[0]]],self.facing(s))
            for c in (v.xr,v.xf):
                # Jonc de passage de roue en saillie, débord aligné au flanc.
                rings=[]
                width=.048 if self.suv else .036 if self.bus else .021
                for d,dh in [(0,.001),(.22*width,.012),(.8*width,.010),(width,.001)]:
                    k=self.A+d
                    row=[self.side(c-k-.007,s,self.base+.004,dh)]
                    row += [self.side(c+k*cos(t),s,self.r+k*sin(t),dh) for t in rng(pi,0,14)]
                    row += [self.side(c+k+.007,s,self.base+.004,dh)]
                    rings.append(row)
                m.grid(*( (PL,'2a2a2c') if self.suv or self.van or self.bus else self.mat),rings,self.facing(s))
            m.group='bas_de_caisse'
            a,b=v.xr+self.A+.013,v.xf-self.A-.013
            sk=[self.base+.01,self.base+(.13 if self.suv else .074)]
            m.sheet(*( (PL,'202226') if self.suv or self.van or self.bus else self.mat),
                    lambda x,z:self.side(x,s,z,.012),[a,b],sk,self.facing(s))
            m.line(BLK if not self.suv else MET,'303133' if not self.suv else '818891',
                [self.side(x,s,sk[-1],.015) for x in (a+.03,b-.03)],.012,self.facing(s))
        m.box(BLK,'1c1c1c',(0,0,self.base+.04),(2*self.l-.37,2*(self.w-v.tire-.101),.08))
        for end in (-1,1):
            m.group='boucliers'
            x=self.l*end
            g=[]
            for z in [mix(self.base,self.belt(x),t) for t in cap_levels]:
                w=self.shapeY(x,z)
                g.append([self.front(end,y,z) for y in rng(-w,w,10)])
            m.grid(*( (PL,'ad1930') if self.bus else self.mat),g,self.ending(end))
            m.line(PL,'232427',[self.front(end,y,self.base+.03,.008) for y in rng(-self.w*.70,self.w*.70,8)],.061,self.ending(end))
        for s in (-1,1):
            for x in [v.xr,v.xf]:
                m.wheel_id=1+int(s<0)+2*int(x>0)
                wheel(m,v,x,s)
        m.wheel_id=0

    def top(self,x,u):
        # Surfaces d’appui de la baie et du capot, avec nervures sur les ailes.
        p=self.side(x,1,self.belt(x))
        ishood=x>0
        ratio=min(1,max(0,(x-self.v.xfront)/(self.l-self.v.xfront))) if ishood else 0
        height=(.077 if ishood else .044)*((1-ratio)**.6)
        height*=max(0,min(1,(self.l-abs(x))/.085))
        z=p[2]+height*((1-u**2)*.79+.18*exp(-((abs(u)-.74)/.086)**2)-.18*exp(-((1.-.74)/.086)**2))
        y=p[1]*u
        weight=max(0,1-(self.l-abs(x))/.48)**1.43
        si=1 if ishood else -1
        return vec((x-si*weight*self.capShift(y,self.belt(x),si),y,z))

    def roof(self,x,u):
        v=self.v
        rail=.045 if self.suv or self.estate else 0
        drop=(.070 if self.van else .055)
        t=2*(x-v.peakrear)/(v.peakfront-v.peakrear)-1.
        edge=v.roofwidth*(1-.025*t*t)
        rise=.015 if self.van else .049
        z=v.height-rail-drop*abs(u)**3-rise*t*t
        return vec((x,u*edge,z))

    def wind(self,e,u,t):
        x,z=(self.v.xfront,self.v.peakfront) if e==1 else (self.v.xrear,self.v.peakrear)
        p=mix(self.top(x,u),self.roof(z,u),t)
        p[0]+=e*(.039 if not self.van else .018)*(1-u*u)*sin(t*pi)
        return p

    def pane(self,s,u,t):
        v=self.v
        a=self.top(mix(v.xrear,v.xfront,u),s)
        b=self.roof(mix(v.peakrear,v.peakfront,u),s)
        p=mix(a,b,t)
        p[1]+=s*.011*sin(t*pi)*sin(u*pi)
        return p

    def cabin(self):
        m=self.m;v=self.v
        m.group='pavillon'
        us=[-1,-.92,-.80,-.735,-.63,-.43,0,.43,.63,.735,.8,.92,1.]
        for e in (-1,1):
            # Jonctions en tangence avec les coins du capot.
            xedge=v.xfront if e==1 else v.xrear
            xs=sorted(set([x for x,z in self.base_rows() if x*e>=xedge*e]+[xedge]))
            m.sheet(*self.mat,lambda u,x:self.top(x,u),us,xs,UP)
            m.line(BLK,'202125',[self.top(xedge,u)+vec((0,0,.002)) for u in us],.009,UP)
            if e==1:
                for s in (-1,1):
                    m.line(PL,'454950',[self.top(x,s*.800)+vec((0,0,.0018)) for x in xs],.004,UP)
        m.sheet(*self.mat,lambda u,x:self.roof(x,u),us,rng(v.peakrear,v.peakfront,8),UP)
        m.group='baies'
        for e in (-1,1):
            hint=vec((e,0,.5))
            w=lambda u,t:self.wind(e,u,t)
            # Champs fixes à géométrie commune aux vitrages et tôles.
            low,high=(.067,.926) if e>0 else (.075,.896)
            vs=[0,.035,low,.40,.73,high,.957,1.]
            cols=[-1,-.937,-.891,-.66,-.42,-.22,0,.22,.42,.66,.891,.937,1.]
            if self.van and e==-1:
                m.sheet(*self.mat,w,cols,vs,hint)
                for s in (-1,1):
                    f=lambda u,t:self.wind(-1,u,t)+vec((-.006,0,0))
                    m.sheet(PL,'34383e',f,[.05*s,.31*s,.60*s,.86*s],[.08,.41,.81],hint)
                    m.sheet(GL,'182731',lambda u,t:f(u,t)-vec((.003,0,0)),[.074*s,.35*s,.56*s,.836*s],[.109,.41,.784],hint)
                m.line(BLK,'313639',[w(0,t)+vec((-.004,0,0)) for t in vs],.008,hint)
                continue
            for values,material in [((0,1),self.mat),((1,2),(RUB,'171c21')),((-3,-2),(RUB,'171c21')),((-2,-1),self.mat)]:
                m.sheet(*material,w,[cols[i] for i in values],vs,hint)
            for t,mat in [([0,.035],self.mat),([.035,low],(RUB,GASKET)),([low,.40,.73,high],(GL,TINT if e>0 else '243543')),([high,.957],(RUB,GASKET)),([.957,1],self.mat)]:
                m.sheet(*mat,w,cols[2:-2],t,hint)
            for k in (-.43,.39) if e==1 else (-.21,):
                m.line(RUB,GASKET,[w(x,.104+.041*(x-k))+vec((e*.007,0,.005)) for x in rng(k-.30,k+.294,5)],.012,hint)
        if self.estate or self.suv:
            for s in (-1,1):
                top=[self.roof(x,s*.811)+vec((0,0,.045*max(0,sin(t*pi))**.35)) for x,t in zip(rng(v.peakrear+.1,v.peakfront-.064,9),rng(0,1,9))]
                for p,q in zip(top[:-1],top[1:]):m.tube(MET,'a8adb2',p,q,.015,6,False)
        if not self.van:
            # Excroissance de toit et feu de freinage central.
            ys=rng(-.951,.951,12)
            def wing(u,t,h):
                return self.roof(v.peakrear,u)+vec((.063-t*(.152-.03*u*u),0,.003-.011*t-h*(.021+.010*t)))
            m.sheet(*self.mat,lambda u,t:wing(u,t,0),ys,[0,.36,1],UP)
            m.sheet(BLK,'272c31',lambda u,t:wing(u,t,1),ys,[0,1],DOWN)
            m.sheet(*self.mat,lambda u,h:wing(u,1,h),ys,[0,1],(-1,0,0))
            for s in (-1,1):
                m.sheet(*self.mat,lambda t,h:wing(s*.951,t,h),[0,1],[0,1],self.facing(s))
            m.line(RED,'a20717',[wing(u,1,.52)-vec((.004,0,0)) for u in rng(-.32,.32,6)],.017,(-1,0,0))
        for s in (-1,1):
            self.doors(s)

    def doors(self,s):
        v=self.v;m=self.m;n=self.facing(s)
        def pane(u,t):return self.pane(s,u,t)
        def base(u):return mix(v.xrear,v.xfront,u)
        m.group='baies_laterales'
        # Le montant central suit la verticale du montant réel, indépendamment de la pente du toit.
        def us(t):
            lo=mix(v.xrear,v.peakrear,t)
            hi=mix(v.xfront,v.peakfront,t)
            return (v.split-lo)/(hi-lo)
        ts=[0,.047,.09,.38,.77,.864,.925,1.]
        def cuts(t):
            c=us(t)
            rear=.089+.052*t if self.estate else .124+.043*t
            return [0,rear-.025,rear,.48*(c+rear),c-.034,c+.034,.5*(c+.949),.937,.959,1.]
        for i in range(len(ts)-1):
            a,b=ts[i:i+2]
            for j in range(len(cuts(a))-1):
                mat=self.mat
                if j==4: mat=(BLK,'141a1d')
                if j in (1,7):mat=(RUB,GASKET)
                if j in (2,3,5,6):
                    if i in (1,5): mat=(RUB,GASKET)
                    if i in (2,3,4):mat=(GL,TINT if j>=5 else '243849')
                if self.van and j<4:mat=self.mat
                m.grid(*mat,[[pane(u,t) for u in cuts(t)[j:j+2]] for t in (a,b)],n)
        if self.estate or self.suv:
            m.line(BLK,'141719',[pane(.246,t)+n*.003 for t in ts[1:-1]],.031,n)
        if self.van:
            du=[0.06,.098,.302,us(0)-.044]
            f=lambda u,t:pane(u,t)+n*.009
            edge=[f(u,.13) for u in du]+[f(du[-1],.826),f(du[0],.826)]
            m.line(PL,'a3a8b0',edge,.008,n,closed=True)
            m.poly(*self.mat,edge,n)
        # Joints et filets. Rangée inférieure continue, même avec deux vitrages.
        edge=[pane(t,.063)+n*.003 for t in rng(.07 if not self.van else us(0),.95,15)]
        m.line(MET if self.estate else RUB,CHROME if self.estate else GASKET,edge,.015,n)
        m.group='ouvrants'
        def panel_point(x,z,offset=.0038):return self.side(x,s,z,offset)
        def bottom(x):
            low=self.base+.05
            for c in (v.xr,v.xf):
                if abs(x-c)<self.A+.019: low=max(low,self.r+sqrt((self.A+.019)**2-(x-c)**2))
            return low
        for x in [v.split,v.xfront-.044,v.split-1.024 if self.van else v.xr-.035]:
            a,b=bottom(x),self.belt(x)-.006
            m.line(PL,'30363c',[panel_point(x+.010*sin((z-a)/(b-a)*pi),z) for z in rng(a,b,9)],.0064,n)
        if self.van:
            m.line(BLK,'363c40',[panel_point(x,.963,.005) for x in (-2.315,-.41)],.028,n)
        for hand in ([v.split+.127,v.split-.117] if self.van else [v.split+.151,v.xr+.177]):
            z=self.belt(hand)-.118
            p=panel_point(hand,z,.006)
            m.box(BLK,GASKET,p,(.174,.013,.043),.02)
            m.box(*(self.mat if not self.van else (PL,'464a52')),p+n*.012,(.148,.022,.03),.02)
        m.group='retroviseurs'
        waist=pane(.877,.143)
        mid=waist+n*(.112 if self.van else .092)+vec((-.038,0,.068))
        m.tube(BLK,GASKET,waist,mid,.026,7)
        # Rétroviseur oblong, tête laquée, joint noir et glace sur la face arrière.
        a=.104 if self.van else .098;b=.103 if self.van else .058
        yz=rounded(-a,-b,a,b,.032,2)
        def mirror(k,d):
            return [mid+vec((d+s*y*.128,s*y*k,z*k)) for y,z in yz]
        for k,d,kt,dt,material in [(.869,-.062,1,-.045,(BLK,GASKET)),
                                      (1,-.045,1.008,-.021,(BLK,DARK)),
                                      (1.008,-.021,.96,.027,self.mat if not self.van else (PL,'393d41')),
                                      (.96,.027,.69,.057,self.mat if not self.van else (PL,'393d41'))]:
            p,q=mirror(k,d),mirror(kt,dt)
            dirs=vec([point-mid for point in p])
            m.grid(*material,[p,q],np.repeat(dirs,2,axis=0),loop=True)
        m.poly(*(self.mat if not self.van else (PL,'393d41')),mirror(.69,.057),(1,0,0))
        m.poly(BLK,GASKET,mirror(.869,-.062),(-1,0,0))
        m.poly(MET,'7b8b97',mirror(.761,-.066),(-1,0,0))
        m.line(PL,'efe6db',[mid+vec((.059+s*y*.128,s*y,-.012)) for y in (.006,.063)],.011,(1,0,0))

    def cabin_inside(self):
        v=self.v;m=self.m
        m.group='interieur'
        # Sol de caisse et doublure au-dessous des ouvertures.
        m.box(PL,'232930',(0,0,.406),(v.length*.73,2*self.w*.902,.139))
        for s in (-1,1):
            m.box(PL,'272e34',((v.xfront+v.xrear)/2,s*(self.w-.087),v.belt-.144),(v.xfront-v.xrear-.226,.069,.285))
        m.box(PL,'242b30',(v.xfront-.285,0,v.belt-.121),(.38,self.w*1.49,.156))
        for d in (-1,1):
            m.box(PL,'3b4248',(v.xfront-.39,.328*d,v.belt-.063),(.09,.254,.067))
        m.box(LED,'17222a',(v.xfront-.427,0,v.belt-.002),(.041,.276,.153),-.08)
        seatX=v.xfront-(.999 if not self.van else .937)
        seatY=self.w*.50
        for sign in (-1,1):
            for x in ([seatX,seatX-.795] if not self.van else [seatX]):
                y=seatY*sign
                m.box(FAB,'393e44',(x,y,v.belt-.489),(.416,.444,.12))
                m.box(FAB,'373f46',(x-.198,y,v.belt-.204),(.132,.436,.565),-.17)
                for side in (-1,1):
                    m.tube(MET,'7a7f8a',(x-.222,y+.069*side,v.belt+.008),(x-.222,y+.069*side,v.belt+.166),.009,5,False)
                m.box(FAB,'363c41',(x-.239,y,v.belt+.156),(.117,.254,.169),-.1)
        if self.van:
            m.box(PL,'393d3f',(v.split-.014,0,1.14),(.089,1.652,1.442))
        else:
            m.box(FAB,'393e44',(v.xrear+.252,0,v.belt-.049),(.553,1.338,.044))
        m.box(PL,'1f272c',(seatX+.15,0,v.belt-.393),(.905,.217,.227))
        wheel_center=vec((v.xfront-.544,seatY,v.belt-.012))
        ydir=vec([0,1,0])
        zdir=unit([.35,0,1])
        ring=[wheel_center+.164*(ydir*cos(t)+zdir*sin(t)) for t in rng(0,2*pi,14)]
        for a,b in zip(ring[:-1],ring[1:]):m.tube(RUB,'161a1c',a,b,.015,5,False)
        self.driver(seatX-.031,seatY,v.belt-(.469 if self.estate else .433 if self.city else .412),wheel_center)
        m.box(PL,'292f31',wheel_center,(.082,.26,.092),-.18)
        m.box(BLK,'23282c',(v.peakfront-.063,0,v.height-.174),(.052,.227,.072),-.08)
        m.tube(BLK,'222428',(v.peakfront-.073,0,v.height-.179),(v.peakfront-.004,0,v.height-(.127 if self.suv or self.estate else .079)),.014,6,False)

    def wrap(self,e,y,z,d):
        """Coordonnées sur la coque et sur le retour du bouclier."""
        sign=1 if y>0 else -1
        limit=self.shapeY(e*self.l,z)
        if abs(y)<=limit:return self.front(e,y,z,d)
        a,b=self.l-self.v.corners-.035,self.l
        for _ in range(16):
            mid=(a+b)*.5
            if self.shapeY(e*mid,z)>abs(y):a=mid
            else:b=mid
        p=self.side(e*mid,sign,z)
        ratio=min(.99,max(0.,(abs(y)-limit)/self.v.corners))
        return p+vec((d*e*sqrt(1-ratio*ratio),sign*d*ratio,0))

    def plate(self,e,z):
        m=self.m;m.group='immatriculations'
        hint=self.ending(e)
        f=lambda d:lambda y,z:self.front(e,y,z,d)
        shell=rounded(-.266,z-.063,.266,z+.063,.014,2)
        m.panel(PL,'242833',shell,f(.022),hint)
        m.panel(PL,'ededeb',rounded(-.254,z-.055,.254,z+.055,.009,1),f(.025),hint)
        for side in (-1,1):
            m.sheet(PL,'1a4493',f(.027),[side*.213,side*.253],[z-.051,z+.051],hint)
        # Inscription générique et clairement fictive. Chiffres centraux tous nuls.
        glyphs={
            'L':['07 00 40'],'Y':['07 23 47','23 20'],'-':['03 43'],
            '0':['06 17 37 46 41 30 10 01 06'],
            'C':['46 37 17 06 01 10 30 41'],'T':['07 47','27 20'],
            'R':['00 07 37 46 44 33 03','23 40'],
            'B':['00 07 37 46 45 34 04','34 43 41 30 00'],
            'X':['07 40','00 47'],'U':['07 01 10 30 41 47'],
            'S':['46 37 17 06 05 14 33 42 41 30 10 01'],
            '6':['37 17 06 01 10 30 41 43 34 14 03'],
            '9':['10 30 41 46 37 17 06 04 13 33 44']}
        code='LY-000-'+{'citadine':'CT','suv':'XX','break':'BR','bus':'BS','utilitaire':'UT'}[self.kind]
        def letter(g,cx,cz,size,ink,d):
            for stroke in glyphs[g]:
                points=[self.front(e,e*(cx+size*(int(pair[0])-2)),cz+size*(int(pair[1])-3.5),d) for pair in stroke.split()]
                m.line(*ink,points,size*1.173,hint)
        for i,k in enumerate(code):
            letter(k,(i-4)*.045,z,.00749,(BLK,'1b2227'),.028)
        for i,k in enumerate('69'):
            letter(k,.226+i*.015,z-.023,.00246,(PL,'f0f3f5'),.029)

    def trim(self):
        v=self.v;m=self.m;w=self.w
        m.group='calandres'
        for e in (-1,1):
            hint=self.ending(e)
            belt=self.belt(e*self.l)
            point=lambda d:lambda y,z:self.front(e,y,z,d)
            if e==1:
                # Quatre dessins différents, épaulement percé et liserés chromés.
                hi=belt-.069 if self.suv else belt-.09
                low=self.base+.084
                slab= (self.suv or self.van)
                tw,bw=(.428,.519) if slab else (.31,.462)
                outer=[(-tw+.038,hi),(-tw,hi-.039),(-bw,low+.068),(-bw+.061,low),(bw-.061,low),(bw,low+.068),(tw,hi-.039),(tw-.038,hi)]
                slat=[low,low+.068,*rng(low+.095,hi-.07,7),hi-.039,hi]
                def grille(u,z):
                    edge=lerp([(low,bw-.061),(low+.068,bw),(hi-.039,tw),(hi,tw-.038)],z)
                    return self.front(e,edge*u,z,.008)
                m.sheet(BLK,'11161a',grille,rng(-1,1,10),slat,hint)
                outer=([grille(u,hi) for u in rng(-1,1,9)[:-1]]+[grille(1,z) for z in reversed(slat[1:])]+
                       [grille(u,low) for u in rng(1,-1,9)[:-1]]+[grille(-1,z) for z in slat[:-1]])
                m.line(MET if (self.estate or self.suv) else BLK,'90989a' if self.estate else '3f494f',
                       [p+hint*.003 for p in outer],.017,hint,True)
                if self.suv:
                    for x in rng(-tw+.035,tw-.035,13):
                        m.line(BLK,'485058',[self.front(e,x,z,.014) for z in rng(low+.039,hi-.049,4)],.014,hint)
                else:
                    for t in rng(.12,.88,6):
                        z=mix(low,hi,t)
                        edge=mix(bw,tw,t)-.028
                        m.line(BLK,'43494c',[self.front(e,y,z,.013) for y in rng(-edge,edge,7)],.011,hint)
                self.plate(e,mix(low,hi,.433))
                m.group='calandres'
                for s in (-1,1):
                    za=self.base+.066
                    zb=self.base+.247
                    outline=[(s*(w*.583),za+.014),(s*w*.61,zb-.022),(s*w*.785,zb),(s*w*.745,za)]
                    m.sheet(PL,'22262b',lambda u,t:self.wrap(e,s*w*mix(.583+.027*t,.745+.04*t,u),mix(za+.014*(1-u),zb-.022*(1-u),t),.013),rng(0,1,6),rng(0,1,3),hint)
                    m.line(MET,'7d878c',[self.wrap(e,s*y,za+.041,.020) for y in rng(w*.614,w*.73,5)],.011,hint)
                m.line(MET,'919aa2',[self.wrap(e,y,low-.027,.011) for y in rng(-.57,.57,9)],.012,hint)
            else:
                # Traverse sombre, feu de plaque et canules.
                z0=.625 if self.van else .604 if self.suv else .589
                m.sheet(PL,'333b3d',point(.011),rng(-.315,.315,6),[z0+.071,z0+.087],hint)
                self.plate(-1,z0)
                m.group='calandres'
                za=self.base+.012
                zb=self.base+(.178 if self.suv or self.van else .111)
                m.sheet(PL,'22252a',point(.009),rng(-w*.68,w*.68,12),rng(za,zb,6),hint)
                for s in (-1,1):
                    m.line(RED,'ae1824',[self.wrap(e,s*y,zb+.047,.014) for y in rng(.615*w,.829*w,5)],.024,hint)
                if self.estate:
                    for s in (-1,1):
                        m.panel(MET,'797e87',rounded(.421*s,za+.018,.568*s,za+.095,.034),point(.014),hint)
                        m.panel(BLK,'0c1012',rounded(.431*s,za+.026,.557*s,za+.086,.027),point(.018),hint)
                if self.van:
                    m.line(PL,'333636',[self.front(-1,.0,z,.009) for z in rng(z0+.091,belt,6)],.012,hint)
                    m.box(BLK,'151a22',self.front(-1,-.116,.855,.011),(.027,.167,.049))
            for s in (-1,1):self.lamp(e,s)

    def lamp(self,e,s):
        v=self.v;m=self.m;w=self.w;bus=self.bus
        m.group='optiques'
        nose=e>0
        z=self.belt(e*self.l)
        if nose:
            lvl=z-.116 if not self.suv else z-.129
            half=.066 if not self.van else .082
            p0,p1=(.352,.912) if not self.suv and not self.van else (.479,.928)
        else:
            lvl=z-.151 if not self.van else z-.318
            half=.068 if self.estate else .090 if not self.van else .239
            p0,p1=(.437,.913) if not self.van else (.74,.907)
        if bus:
            half=.089 if nose else .193
            lvl=.79 if nose else .746
            p0,p1=(.61,.91) if nose else (.765,.898)
        hint=unit([e,.4*s,0.])
        def q(u,t,d):
            y=s*mix(p0,p1,u)*w
            h=half*max(.42,1.-.49*abs((u-.56)*1.71)**4)
            slant=(.029 if nose else .032)*(u-.5)+(.022 if self.city else -.006)*sin(u*pi)
            if self.van or bus:slant=0
            return self.wrap(e,y,lvl+h*t+slant,d)
        def band(mat,col,u0,u1,a,b,d,count=9):
            m.sheet(mat,col,lambda u,t:q(u,t,d),rng(u0,u1,count),[a,b],hint)
        band(BLK,'121a22',.0,1.,-1.,1.,.017)
        if nose:
            band(MET,'4b5c69',.031,.964,-.879,.838,.020)
            band(BLK,'1d2930',.038,.947,-.724,.601,.024)
            for u in [.341,.607]:
                pos=q(u,-.07,.027)
                for r,mat,c,xoff in [(.036,MET,'a8b8c2',.0),(.027,WHITE,'b5c5cf',.003),(.019,MET,'6c808e',.006)]:
                    m.poly(mat,c,[pos+vec((e*xoff,r*cos(a),r*sin(a))) for a in rng(0,2*pi,9)[:-1]],self.ending(e))
            if self.suv:
                for u in [.071,.161,.245]:
                    band(WHITE,'f6fcf9',u,u+.035,-.66,.714,.032,1)
                band(WHITE,'e1e9fa',.078,.910,.656,.847,.034,7)
            elif self.estate:
                band(WHITE,'f5ffff',.028,.914,-.747,-.514,.031)
                m.line(WHITE,'e7f2ff',[q(.057+u*.113,-.711+u*1.291,.031) for u in rng(0,1,4)],.013,hint)
            else:
                band(WHITE,'dfebef',.064,.940,.491,.830,.034,8)
                band(WHITE,'eaf1fa',.828,.907,-.627,.562,.035,3)
            band(PL,'ee8a22',.895,.969,-.573,-.008,.032,2)
        else:
            band(RED,'701019',.035,.959,-.84,.864,.022)
            if self.van or bus:
                band(RED,'cd0d19',.091,.926,.006,.743,.028)
                band(PL,'e0a22c',.12,.902,-.368,-.076,.029)
                band(MET,'c9d2cd',.149,.908,-.704,-.449,.029)
            else:
                band(RED,'da1024',.104,.912,.276,.627,.027)
                band(RED,'b5121f',.541,.953,-.642,-.264,.026)
                band(PL,'ccb4a0',.091,.420,-.588,-.211,.026)
                if self.estate or self.suv:
                    m.line(RED,'c21127',[q(.868,.50,.032),q(.793,-.502,.034)],.021,hint)

    def build(self):
        self.shell()
        if self.bus:self.busbody()
        else:
            self.cabin();self.cabin_inside();self.trim();self.details()
        return self.m


    def driver(self,x,y,z,wheel):
        """Silhouette facultative. Toutes les pièces appartiennent au seul matériau driver."""
        m=self.m;m.group='conducteur'
        skin='ac8063';hair='302821';shirt='34455b'
        pos=lambda a,b,c: vec((x+a,y+b,z+c))
        def oval(color,center,rad,n=8,k=5):
            g=vec([[(cos(t)*cos(a),cos(t)*sin(a),sin(t)) for a in rng(0,2*pi,n)[:-1]] for t in rng(-pi/2,pi/2,k)])
            m.grid('driver',color,center+g*rad,normals=g/vec(rad),loop=True)
        oval(shirt,pos(-.005,0,.252),(.148,.224,.30))
        m.tube('driver',skin,pos(-.037,0,.465),pos(-.051,0,.551),.064,7,False)
        oval(skin,pos(-.052,0,.633),(.099,.088,.128),10,6)
        oval(hair,pos(-.066,0,.699),(.102,.092,.073),9,4)
        oval(hair,pos(-.116,0,.653),(.056,.085,.097),7,4)
        oval(skin,pos(.048,0,.620),(.015,.017,.024),5,3)
        for s in (-1,1):
            m.tube('driver',hair,pos(.036,s*.018,.653),pos(.022,s*.047,.649),.004,4,False)
            a=pos(.006,s*.19,.401)
            b=pos(.178,s*.213,.215)
            c=wheel+vec((.013,s*.154,.05))
            oval(shirt,a,(.067,.064,.067),6,4)
            m.tube('driver',shirt,a,b,.06,7,False)
            oval(shirt,b,(.059,.052,.059),6,4)
            d=mix(b,c,.788)
            m.tube('driver',shirt,b,d,.05,7,False)
            m.tube('driver',skin,d,c,.032,6,False)
            oval(skin,c,(.047,.042,.049),6,4)


    # Autobus standard à deux essieux. Les trois portes se trouvent côté trottoir.
    def bus_taper(self,z):
        return lerp([(1.102,0),(2.55,.016),(2.795,.034),(2.907,.054),(2.984,.119)],z)

    def bus_side(self,x,s,z,d=0):
        if z<self.v.belt:return self.side(x,s,z,d)
        p=self.side(x,s,self.v.belt)
        q=self.bus_taper(z)
        p[0]-=np.sign(x)*q*max(0.,(abs(x)-5.60)/(self.l-5.60))
        p[1]+=s*(d-q)
        p[2]=z
        return p

    def bus_end(self,e,u,z,d=0):
        w=self.shapeY(e*self.l,self.v.belt)
        if z<self.v.belt:return self.front(e,w*u,z,d)
        p=self.front(e,w*u,self.v.belt,d)
        q=self.bus_taper(z)
        p[0]-=e*q
        p[1]-=q*u
        p[2]=z
        return p

    def busbody(self):
        v=self.v;m=self.m
        m.group='cellule'
        dark='131d26'; red='ae182e';cream='f2eddc';b=v.belt;h=2.984
        edge=self.l-v.corners
        ends=[edge+v.corners*sin(t) for t in rng(0,pi/2,5)]
        xs=sorted([-k for k in ends]+[-5.60,5.60]+ends)
        for s in (-1,1):
            n=self.facing(s)
            def point(x,z,d=0):return self.bus_side(x,s,z,d)
            for za,zb,mat in [(b,1.176,(PL,cream)),(1.176,1.232,(BLK,dark)),(2.605,2.699,(BLK,dark)),
                              (2.699,2.795,(PL,cream)),(2.795,2.907,(PL,cream)),(2.907,h,(PL,cream))]:
                m.sheet(*mat,point,xs,[za,zb],n)
            for e in (-1,1):
                m.sheet(BLK,dark,point,[e*x for x in [5.60]+ends],[1.232,2.605],n)
                m.line(PL,'d8952a',[point(x*e,.473,.016) for x in (5.486,5.574)],.029,n)
                m.line(PL,'e1a541',[point(x*e,.543,.016) for x in (1.29,1.38)],.028,n)
            cuts=[-5.60,-4.62,-3.11,-1.426,.08,1.614,3.106,4.573,5.60]
            if s==-1:cuts=[-5.60,-5.38,-4.16,-2.945,-1.76,-.49,.761,1.968,3.171,4.34,5.56,5.60]
            for i,(l,r) in enumerate(zip(cuts,cuts[1:])):
                if s==-1 and (l,r) in BUS_DOORS:
                    self.bus_door(l,r)
                    m.group='cellule'
                    continue
                if r-l<.31:
                    m.sheet(BLK,dark,point,[l,r],[1.232,2.605],n)
                    continue
                step=.042
                m.sheet(BLK,dark,point,[l,l+step],[1.232,2.605],n)
                m.sheet(BLK,dark,point,[r-step,r],[1.232,2.605],n)
                mat=(PL,'27333b') if i==0 else (GL,'253b4c')
                m.sheet(*mat,point,[l+step,r-step],[1.232,2.605],n)
                if i%2==1 or (i==len(cuts)-2 and s>0):
                    m.line(BLK,'232b30',[point(k,2.279,.009) for k in (l,r)],.032,n)
                    m.line(BLK,'222a30',[point(.5*(l+r),z,.009) for z in (2.273,2.616)],.032,n)
                if all(abs(l-k)>self.A+.02 for k in [v.xr,v.xf]):
                    m.line(PL,'6b1320',[point(l,z,.007) for z in rng(.34,1.088,4)],.006,n)
            for x1,x2 in ([(-5.59,5.59)] if s==1 else [(-4.144,-.501),(.78,4.32)]):
                m.sheet(PL,'eee8d7',lambda x,z:point(x,z,.009),[x1,x2],[1.042,b],n)
                m.sheet(PL,'d8d1c2',lambda x,z:point(x,z,.009),[x1,x2],[.990,1.011],n)
            if s==1:
                # Aérateur du compartiment moteur.
                m.sheet(BLK,'21272b',lambda x,z:point(x,z,.014),[-5.536,-4.052],[.44,.939],n)
                for z in rng(.459,.91,9):
                    m.line(PL,'90303a',[point(x,z,.022) for x in (-5.517,-4.062)],.021,n)
            else:
                m.sheet(BLK,'141719',lambda x,z:point(x,z,.016),[2.058,3.116],[2.263,2.56],n)
                self.bus_letters(lambda a,t:point(2.587+a,2.422+t,.023),n,.032)
        m.group='pavillon'
        m.sheet(PL,cream,lambda u,x:vec((x,u*(self.w-.012-self.bus_taper(h)),h)),[-1,1],[-5.60,5.60],UP)
        for e in (-1,1):
            up=[self.bus_side(x*e,-1,h) for x in [5.60]+ends]
            up += [self.bus_end(e,u,h) for u in rng(-1,1,8)[1:-1]]
            up += [self.bus_side(x*e,1,h) for x in reversed([5.60]+ends)]
            m.poly(PL,cream,up,UP)
            self.bus_faces(e)
        m.group='pavillon'
        # Capotage profilé du climatiseur et deux couronnes de ventilation.
        for center,lx,h0 in [(-.405,4.386,v.height-.002),(-4.24,2.491,3.175)]:
            p=rounded(center-lx*.5,-.87,center+lx*.5,.87,.185,3)
            g=[]
            for z,k in [(2.97,1),(h0-.054,.976),(h0,.926)]:
                g.append([(center+(x-center)*k,y*k,z) for x,y in p])
            m.grid(PL,'e5e2d9',g,loop=True)
            m.poly(PL,'eae8df',g[-1],UP)
            for s in (-1,1):
                m.box(BLK,'464d52',(center,s*.855,3.045),(lx*.773,.012,.064))
        for x in (-1.453,-.42,.651):
            p=[(x+.336*cos(t),.336*sin(t),v.height) for t in rng(0,pi*2,16)[:-1]]
            m.poly(BLK,'565e65',p,UP)
            for k in rng(-.27,.27,7):
                w=sqrt(.335**2-k*k)
                m.line(PL,'999d9e',[(x+k,-w,v.height+.001),(x+k,w,v.height+.001)],.022,UP)
        m.box(PL,'d4d7d4',(3.31,0,3.031),(.799,.94,.096))
        self.bus_interior()

    def bus_door(self,l,r):
        m=self.m;m.group='portes_bus'
        n=self.facing(-1)
        def door(x,z):
            return vec((x,-self.w-.003+.017*max(0,z-1.10),z))
        mid=.5*(l+r)
        for a,b in [(l,mid),(mid,r)]:
            for x0,x1,z0,z1,mat in [
                (a,b,self.base,.407,(BLK,'1f272c')),(a,b,2.459,2.605,(BLK,'172127')),
                (a,a+.056,.407,2.459,(BLK,'12161a')),(b-.056,b,.407,2.459,(BLK,'12161a')),
                (a+.056,b-.056,.407,2.459,(GL,'1e3244'))]:
                m.sheet(*mat,door,[x0,x1],[z0,z1],n)
            m.line(BLK,'151c20',[door(k,1.398)+n*.003 for k in (a,b)],.044,n)
            m.line(PL,'c1bbb1',[door(.5*(a+b),z)+n*.004 for z in (1.233,1.575)],.025,n)
        for x in (l,r):
            m.line(BLK,'292d30',[door(x,z)+n*.003 for z in (.275,2.625)],.072,n)
        for z in (1.104,1.335):
            m.tube(BLK,'161a1b',door(l,z),door(l,z)+n*.023,.042,8)
            m.tube(PL,'dfaa35',door(l,z)+n*.023,door(l,z)+n*.029,.028,8)
        m.line(PL,'ce9c37',[door(k,.343)+n*.009 for k in (l+.029,r-.029)],.026,n)

    def bus_letters(self,mapper,n,step):
        """Girouette à modules orange sans code de ligne réel."""
        m=self.m
        letters=['100/100/100/100/111','101/101/010/010/010','010/101/101/101/010','1001/1101/1011/1001/1001']
        x=-.5*step*16
        for glyph in letters:
            for row,pattern in enumerate(glyph.split('/')):
                k=0
                while k<len(pattern):
                    if pattern[k]=='0':k+=1;continue
                    start=k;k+=1
                    while k<len(pattern) and pattern[k]=='1':k+=1
                    x0=x+(start+.070)*step
                    x1=x+(k-.070)*step
                    z=(2-row)*step
                    m.sheet(LED,'f5aa42',mapper,[x0,x1],[z-.418*step,z+.418*step],n)
            x+=step*(len(pattern)+1)

    def bus_faces(self,e):
        m=self.m;v=self.v
        n=self.ending(e)
        m.group='masques'
        b=v.belt
        black='121b23'
        def pt(u,z,d=0):return self.bus_end(e,u,z,d)
        us=rng(-1,1,8)
        if e==1:
            sectors=[(b,1.153,(BLK,black)),(1.153,2.384,(GL,'334e5c')),(2.384,2.513,(BLK,black)),
                     (2.513,2.795,(BLK,'0c1317')),(2.795,2.907,(BLK,black)),(2.907,2.984,(PL,'f1ebde'))]
        else:
            sectors=[(b,1.47,(PL,'ece7d9')),(1.47,1.53,(BLK,black)),(1.53,2.564,(GL,'1d313e')),
                     (2.564,2.795,(BLK,black)),(2.795,2.907,(PL,'ebe9dc')),(2.907,2.984,(PL,'ede7d7'))]
        for za,zb,material in sectors:
            m.sheet(*material,pt,us,[za,zb],n)
        for s in (-1,1):
            self.lamp(e,s)
            m.group='masques'
            m.sheet(BLK,black,lambda u,z:pt(u,z,.008),[s*.94,s],[b,2.55,2.795],n)
        if e==1:
            self.bus_letters(lambda a,t:pt(a,2.652+t,.009),n,.048)
            for s in (-1,1):
                m.line(RUB,'13181b',[pt(s*u,1.223+(u-.084)*.24,.028) for u in rng(.084,.878,5)],.024,n)
                m.line(BLK,'172026',[pt(s*u,1.145+(u-.315)*.772,.026) for u in (.315,.52)],.026,n)
                a=self.bus_side(5.575,s,2.43)
                ext=vec((5.782,s*1.482,2.378))
                m.tube(BLK,'252b31',a,ext,.031,6,False)
                m.tube(BLK,'242932',ext,(5.781,s*1.48,2.124),.029,6,False)
                m.box(BLK,'1c252b',(5.784,s*1.48,2.087),(.139,.192,.381),.001,s*.163)
                m.box(MET,'788997',(5.710,s*1.468,2.083),(.009,.17,.351),.001,s*.163)
            m.sheet(BLK,'1f2529',lambda u,z:pt(u,z,.013),us,[.918,1.102],n)
            m.line(PL,'ebebda',[pt(u,.939,.023) for u in us],.052,n)
        else:
            m.sheet(BLK,'1e2329',lambda u,z:pt(u,z,.013),rng(-.766,.766,7),rng(.639,1.007,7),n)
            for z in rng(.658,.990,7):
                m.line(PL,'72262c',[pt(u,z,.018) for u in rng(-.755,.755,7)],.024,n)
            m.line(RED,'ae0e25',[pt(u,2.718,.01) for u in (-.232,.0,.232)],.029,n)
            m.line(PL,'888d90',[pt(u,1.193,.009) for u in us],.008,n)
            m.box(MET,'626d76',(-5.963,.786,.293),(.074,.21,.057))
        for s in (-1,1):
            m.sheet(PL,'efae43' if e==1 else 'cd282e',lambda u,z:pt(u,z,.011),[s*.802,s*.926],[2.857,2.893],n)
        m.sheet(PL,'252b2e',lambda u,z:pt(u,z,.012),us,[.285,.358,.42,.529],n)
        self.plate(e,.445)
        if e==1:
            for s in (-1,1):
                m.sheet(PL,'12161b',lambda u,z:pt(u,z,.017),[.74*s,.837*s,.95*s],[.388,.475],n)
                m.line(WHITE,'c2cede',[pt(u*s,.441,.022) for u in (.81,.93)],.037,n)
            m.sheet(BLK,'191f24',lambda u,z:pt(u,z,.012),rng(-.487,.487,6),[.565,.62,.676],n)
            for z in (.588,.625,.66):
                m.line(BLK,'4e545b',[pt(u,z,.018) for u in rng(-.479,.479,6)],.009,n)

    def bus_interior(self):
        m=self.m;m.group='habitacle_bus'
        m.box(PL,'464946',(0,0,.371),(11.64,1.770,.093))
        m.box(PL,'d5d4cb',(0,0,2.616),(11.434,2.392,.069))
        for s in (-1,1):
            for lo,hi in [(-5.79,-3.59),(-2.461,2.311),(3.45,5.75)]:
                m.box(PL,'464946',((lo+hi)*.5,1.056*s,.371),(hi-lo,.36,.093))
            for x in (-3.024,2.884):
                m.box(PL,'454850',(x,.983*s,1.048),(1.122,.448,.068))
                m.box(PL,'454850',(x,.823*s,.736),(1.122,.135,.676))
            for x in (-4.86,-4.199,-3.542,-2.854,-2.16,-1.465,-.807,-.092,.618,1.284,1.96,2.647,3.32,4.039):
                if s<0 and any(a-.127<x<b+.25 for a,b in BUS_DOORS):continue
                h=.891 if min(abs(c-x) for c in (-3.024,2.884))>.711 else 1.074
                y=.881*s
                if h<.95:m.box(BLK,'4a5154',(x,y,.628),(.132,.126,.438))
                m.box(FAB,'38566a',(x,y,h),(.426,.559,.122))
                m.box(FAB,'30475d',(x-.197,y,h+.335),(.115,.539,.648),-.107)
                m.box(PL,'9ba6a2',(x-.228,y,h+.674),(.062,.515,.044))
            for x in (-4.95,-3.247,-1.162,.963,2.663,4.369):
                m.tube(PL,'e5ae35',(x,s*.596,.399),(x,s*.596,2.591),.021,6,False)
            m.tube(PL,'d69b30',(-5.11,s*.593,2.225),(4.798,s*.593,2.225),.024,6,False)
        m.box(PL,'3b4247',(-5.331,.681,.977),(1.014,.945,1.231))
        m.box(PL,'232b32',(5.647,.198,1.028),(.452,1.923,.28))
        m.box(FAB,'303943',(4.756,.687,1.227),(.173,.458,.738),-.1)
        m.box(FAB,'30414e',(4.911,.687,1.010),(.434,.432,.145))
        w=vec((5.397,.687,1.292))
        m.box(BLK,'212b31',w,(.282,.338,.065),-.21)
        self.driver(4.911,.687,1.049,w)


    def details(self):
        """Raccords de panneaux, boucliers et signatures lumineuses propres à chaque carrosserie."""
        v=self.v;m=self.m;w=self.w
        m.group='hayon'
        n=self.ending(-1)
        high=self.belt(-self.l)
        level=high-(.318 if self.van else .151)
        f=lambda d:lambda y,z:self.wrap(-1,y,z,d)
        z0=.625 if self.van else .604 if self.suv else .589
        # Découpe du hayon, joint de charge et rebord.
        bottom=.397 if self.suv or self.van else .363
        for s in (-1,1):
            t=.668 if not self.van else .669
            pts=[(s*w*t,h) for h in rng(high-.019,bottom+.069,11)]
            pts+=[(s*w*(t-.023),bottom+.023),(s*w*(t-.088),bottom)]
            pts+=[(y,bottom) for y in rng(s*w*(t-.091),0,7)]
            m.line(PL,'3b4248',[f(.0048)(*p) for p in pts],.0058,n)
            if self.van:
                for z in (.534,1.078):
                    m.box(BLK,'393f42',self.front(-1,s*w*t,z,.014),(.021,.071,.047))
                m.line(BLK,'292e34',[self.front(-1,s*.667*w,z,.008) for z in rng(.742,1.123,5)],.007,n)
        m.line(PL,'353d42',[f(.007)(y,bottom-.0192) for y in rng(-w*.71,w*.71,12)],.009,n)
        m.line(MET if not self.van else PL,'8e969f' if not self.van else '272d30',
               [f(.018)(y,z0+.087) for y in rng(-.279,.279,8)],.009,n)
        m.line(BLK,'171c1e',[f(.016)(y,z0+.070) for y in (-.072,0,.072)],.017,n)
        if self.estate or self.suv:
            ys=rng(-.443*w,.443*w,12)
            m.sheet(BLK,'1c252d',f(.011),ys,[level-.029,level+.039],n)
            m.line(RED,'970917',[f(.017)(y,level+.014) for y in ys],.024 if self.estate else .012,n)
            m.line(MET,'848d95',[f(.019)(y,level-.022) for y in ys],.008,n)
        if self.suv:
            m.sheet(MET,'858b8e',f(.016),rng(-.471,.471,8),[.249,.276,.318],n)
            for x in rng(-.34,.34,5):
                m.line(BLK,'292f31',[f(.019)(x,z) for z in (.255,.29)],.04,n)
        if self.city:
            for s in (-1,1):
                ys=rng(.298*s,.507*s,6)
                m.line(BLK,'222a31',[f(.014)(y,level+.025) for y in ys],.055,n)
                m.line(RED,'a70d19',[f(.019)(y,level+.028) for y in ys],.022,n)
            m.line(MET,'b4bfbe',[f(.014)(y,.788) for y in rng(-.119,.119,5)],.014,n)
        m.group='boucliers_avant'
        n=self.ending(1)
        high=self.belt(self.l)
        hi=high-(.069 if self.suv else .090)
        low=self.base+.084
        f=lambda d:lambda y,z:self.wrap(1,y,z,d)
        if self.estate or self.city:
            c=mix(low,hi,.433)
            ys=rng(-.444,.444,14)
            m.sheet(*self.mat,f(.017),ys,rng(c-.071,c+.076,5),n)
            if self.estate:
                for z in (c+.104,c+.139,hi-.019):
                    m.line(MET,'858c93',[f(.019)(y,z) for y in rng(-.309,.309,10)],.014,n)
            else:
                m.line(MET,'909699',[f(.019)(y,hi-.017) for y in rng(-.385,.385,12)],.014,n)
        if self.suv:
            m.line(MET,'a9b0b3',[f(.017)(y,low-.037) for y in rng(-.519,.519,12)],.039,n)
        for s in (-1,1):
            if self.estate or self.city:
                z=low+.078
                y=s*w*.688
                outline=rounded(y-.046,z-.032,y+.046,z+.032,.032,2)
                m.panel(MET,'b3bfc9',outline,f(.022),n)
                m.panel(BLK,'434d59',rounded(y-.035,z-.024,y+.035,z+.024,.023,2),f(.025),n)
                m.line(WHITE,'c2c9d0',[f(.029)(k,z) for k in (y-.022,y+.023)],.014,n)
            elif self.suv:
                for z in rng(low+.024,low+.125,4):
                    m.line(BLK,'59626b',[f(.024)(y,z) for y in rng(.644*s*w,.741*s*w,5)],.012,n)
        m.group='flancs'
        for s in (-1,1):
            n=self.facing(s)
            def same(x,z,d=.007):return self.side(x,s,z,d)
            if self.van:
                for a,b in [(-self.l+.136,v.xr-self.A-.056),(v.xr+self.A+.055,v.xf-self.A-.054),(v.xf+self.A+.046,self.l-.136)]:
                    m.sheet(PL,'30363a',lambda x,z:same(x,z,.009),rng(a,b,7),[.336,.397,.434],n)
                m.line(BLK,'33383f',[self.pane(s,.439,t)+n*.009 for t in rng(.036,.944,8)],.006,n)
                m.line(BLK,'343939',[same(x,.31,.011) for x in rng(-.595,.465,5)],.008,n)
                m.line(PL,'f3aa30',[same(x,.697,.011) for x in (2.138,2.218)],.034,n)
            else:
                p=v.xr+self.A+.032
                q=v.xf-self.A-.035
                m.line(PL,'363c40',[same(x,self.base+.091,.006) for x in (p,q)],.005,n)
                if s==-1:
                    # Trappe de recharge ou de carburant côté trottoir.
                    x=v.xr-.143;z=self.belt(x)-.152
                    r=.077
                    m.line(PL,'3c4041',[same(x+cos(t)*r,z+sin(t)*r,.004) for t in rng(0,2*pi,16)[:-1]],.005,n,True)
                if self.suv:
                    m.line(PL,'2c3134',[same(x,.260,.010) for x in (v.xf+self.A+.003,self.l-.186)],.1,n)
                # Montants de custode et encadrement du toit teinte graphite.
                edge=[self.pane(s,t,.902)+n*.004 for t in rng(.154 if not self.estate else .133,.929,11)]
                m.line(RUB,'161d24',edge,.009,n)
        if not self.van:
            x=v.peakrear+.172
            z=self.roof(x,0)[2]
            # Petite antenne à profil de lame.
            for s in (-1,1):
                n=self.facing(s)
                m.poly(BLK,'353d42',[(x-.068,.012*s,z-.013),(x+.062,.012*s,z-.013),
                                      (x+.052,.009*s,z+.021),(x-.015,.004*s,z+.046),
                                      (x-.028,.004*s,z+.043),(x-.053,.012*s,z+.009)],n)
            m.poly(BLK,'4a5159',[(x-.022,-.004,z+.046),(x-.022,.004,z+.046),
                                  (x+.052,.009,z+.021),(x+.052,-.009,z+.021)],UP)

