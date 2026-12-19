"""Surfaces de carrosserie, sertissages et vitrage du modèle original."""
from forme import *
from marques import text_curved
AF=1.425
R=.352
ARCH=.408
FR=2.395
RR=-2.37
XF=2.117
XR=-2.118
SILL=.149
HALFTRACK=.81
CHEEK_FRONT=.500
CHEEK_REAR=.646
rear_base=-1.882
front_base=1.003
rear_glass_end=-.888
front_glass_start=.149

width=knots((XR,.885),(-2.01,.929),(-1.56,.957),(-1.34,.958),(-1.18,.951),(-.78,.937),(-.14,.931),(.52,.933),(.90,.941),(1.4,.952),(1.6,.951),(1.90,.928),(2.07,.897),(XF,.877))
belt=knots((XR,.928),(-2.035,.936),(-1.645,.941),(-1.26,.934),(-.82,.913),(-.37,.891),(.02,.873),(.52,.854),(.82,.852),(1.03,.857),(1.42,.870),(1.61,.856),(1.93,.783),(XF,.724))
sculpt=knots((0,-.074),(.035,-.069),(.068,-.038),(.096,-.027),(.13,-.025),(.156,-.037),(.23,-.047),(.41,-.034),(.69,-.011),(.785,-.006),(.80,-.006),(.867,-.001),(.892,0),(.93,-.003),(.95,-.010),(.972,-.024),(.989,-.046),(1.,-.078))
def hem(x):
    delta=abs(x)-AF
    return SILL if abs(delta)>ARCH else R+sqrt(max(0.,ARCH*ARCH-delta**2))

def side_at(x,z,s=1,d=0):
    u=clip((z-SILL)/(belt(x)-SILL))
    delta=abs(x)-AF
    edge=hypot(delta,max(z-R,0))-ARCH
    influence=smooth(1-max(edge,0)/.119)*(1-smooth((u-.92)/.07))
    offset=sculpt(u)
    waist=.79-.049*x
    valance=.17+.11*(x+.10)**2
    gate=smooth((x+.984)/.34)*smooth((.978-x)/.43)
    offset+=gate*(.0038*gauss(u,waist,.015)-.005*gauss(u,waist-.041,.048)+.012*gauss(u,valance,.017)-.014*gauss(u,valance+.054,.062))
    offset=offset*(1-influence)+.004*influence
    return a([x,s*(width(x)+offset+d),z])

def side(x,v,s=1,d=0):
    return side_at(x,SILL+(belt(x)-SILL)*v,s,d)

def fx(x):
    return smooth((x-1.855)/.262)

def sides():
    group("body")
    cx=list(lin(XR,XF,75))+[XR,XF]
    for axle in [-AF,AF]:
        cx.extend(axle-ARCH*np.cos(lin(0,pi,42)))
        for s in (-1,1):
            cx.extend([axle+s*(ARCH-0.00006),axle+s*(ARCH+.0012),axle+s*(ARCH+.015)])
    xx=sorted(set(round(float(x),6) for x in cx))
    def flank(x):
        low=hem(x)
        top=belt(x)
        return a([low+(top-low)*v for v in [0,.036,.067,.095,.135,.164,.21,.27,.39,.52,.62,.704,.747,.78,.812,.84,.869,.894,.92,.941,.957,.973,.983,.993,1.]])
    for s in (-1,1):
        ps=[[side_at(x,z,s) for z in flank(x)] for x in xx]
        grid("ocean",ps,s*Y)
        xx1=[x for x in xx if hem(x)<=SILL+.001]
        # Three undertrays span the sills beside the four wheel wells.
        for start,end in [(XR,-AF-ARCH-.0012),(-AF+ARCH+.0012,AF-ARCH-.0012),(AF+ARCH+.0012,XF)]:
            surface("carbon",lambda x,t:side_at(x,SILL,s)*a([1,t,1]),lin(start,end,18),[0,1],-Z)
        for axle in (-AF,AF):
            outline=[a([axle-ARCH,SILL]),a([axle-ARCH,.25])]
            outline+=[a([axle-ARCH*cos(t),R+ARCH*sin(t)]) for t in lin(0,pi,54)]
            outline+=[a([axle+ARCH,.25]),a([axle+ARCH,SILL])]
            # Inner cheek and coated arch return.
            p=a([side_at(x,z,s,.0014) for x,z in outline])
            q=p.copy()
            q[:,1]=s*(CHEEK_FRONT if axle>0 else CHEEK_REAR)
            grid("seal",[p,q],lambda xyz:a([axle,0,R])-xyz)
            panel("shadow",q,s*Y)
            grid("ocean",[p,p+[0,-s*.024,0]],lambda xyz:a([axle,0,R])-xyz)
            tube("sea",p,.0058,n=7)
            edge=a([side_at(axle+(x-axle)*1.062,R+max(z-R,0)*1.062+min(z-R,0),s,.0018) for x,z in outline])
            grid("ocean",[p,edge],s*Y)
            tube("edge",edge,.0016,n=5)
        # Shadowed lower rocker with one brushed aluminium edge.
        surface("carbon",lambda x,h:a([x,s*(.933-.018*h-.013*x*x),.134+.062*h+.016*x*x]),
                lin(-1.018,1.018,20),[0,.13,.8,1],s*Y)
        surface("sea",lambda x,h:a([x,s*(.911+.022*h-.013*x*x),.131+.006*h+.016*x*x]),
                lin(-1.018,1.018,20),[0,1],-Z)
        tube("graphite",[(x,s*(.924-.013*x*x),.164+.015*x*x) for x in lin(-1,1,18)],.004,6)
        for x0,x1 in [(-.78,-.31),(-.19,.67)]:
            # Door lower bevel.
            tube("edge",[side(x,.114+.018*x*x,s,.001) for x in lin(x0,x1,18)],.0015,5)
        for path in [
                [(.783,.997),(.799,.946),(.836,.799),(.87,.675),(.925,.36),(.946,.185),(.91,.132),(.784,.114),(.15,.11),(-.23,.112),(-.318,.148),(-.341,.208),(-.34,.438),(-.316,.782),(-.329,1.)],
                [(-.318,.131),(-.565,.119),(-.770,.136),(-.868,.178),(-.931,.292),(-.964,.419),(-.996,.546),(-1.089,.723),(-1.25,.871),(-1.329,.988)],
                [(.968,.160),(.96,.321),(.92,.56),(.876,.713),(.859,.817),(.87,.927),(.893,.982)]]:
            tube("seal",[side(x,clip(v),s,.002) for x,v in line_curve(path,5)],.0026,5)
        # Flush handles and the painted grip within the black gasket.
        for cxh in [-1.025,-.112]:
            Rm=frame(X+.020*Z,Z)
            p=side(cxh,.860,s,.002)
            for st,q,w,h,b,dy in [("seal",p,.168,.035,.012,.0),("graphite",p,.158,.029,.010,.002),("ocean",p,.142,.023,.009,.004)]:
                block(st,q+s*dy*Y,(w,h,.006),b,.001,Rm)
            cyl("carbon",p+X*.055+s*Y*.008,Y,.0042,.002,10)
        # Sculpted shadow line on both flanks.
        tube("edge",[side(x,.80-.046*x,s,.001) for x in lin(-1.375,1.108,70)],.0014,5)
    box("shadow",(-.01,0,.172),(4.13,.97,.066))
    box("carpet",(-.122,0,.231),(1.748,1.595,.092))
    box("carpet",(-1.307,0,.231),(.622,1.274,.092))
    box("seal",(-1.684,0,.302),(.66,1.15,.235))

shift=knots((RR,XR-RR),(-2.295,.239),(-2.09,.204),(rear_base,.172),(-1.48,.128),(-.91,.068),(-.47,.014),(.17,-.054),(.70,-.094),(front_base,-.144),(1.68,-.182),(1.97,-.205),(2.237,-.242),(FR,XF-FR))
def xside(x):return x+shift(x)
def ybelt(x):return width(x)-.078
def cb(x):return belt(xside(x))
def yw(x):return ybelt(xside(x))
ztop=knots((RR,.951),(-2.335,.959),(-2.257,.943),(-2.074,.943),(rear_base,cb(rear_base)+.044),(-1.666,1.073),(-1.435,1.178),(-1.12,1.312),(-.895,1.385),(-.682,1.415),(-.455,1.42),(-.218,1.413),(-.005,1.393),(.147,1.361),(.456,1.213),(.719,1.054),(.901,.951),(front_base,cb(front_base)+.043),(1.099,.875),(1.34,.823),(1.714,.749),(1.952,.705),(2.132,.678),(2.262,.659),(FR,.625))
ygl=knots((rear_base,yw(rear_base)),(-1.645,.784),(-1.258,.706),(-.905,.649),(-.471,.641),(-.076,.646),(.145,.664),(.55,.740),(.795,.796),(front_base,yw(front_base)))
dzgl=knots((rear_base,.044),(-1.58,.052),(-1.17,.071),(-.90,.089),(-.55,.099),(-.135,.098),(.15,.082),(.55,.064),(.8,.054),(front_base,.043))
def cap(x,t,rise=0):
    k=abs(t)
    xs=xside(x)
    h=ztop(x)
    if rear_base<=x<=front_base:
        w=ygl(x)
        drop=dzgl(x)
    else:
        w=yw(x)
        drop=h-cb(x)
    u=clip((x-rear_base)/.228)*clip((front_base-x)/.27)
    # Elliptical roof cross-section, progressively sharper edge at the drip moulding.
    q=x+shift(x)*k*k
    z=h-drop*(k*k*(1.-.44*u)+.44*u*k**10)
    if x>front_base:
        z+=smooth((x-front_base)/.22)*smooth((FR-x)/.214)*(
              .021*(gauss(k,.738,.146)-gauss(1,.738,.146)*k**5)
             -.008*gauss(k,.602,.037)+.004*gauss(k,.664,.021))
    if x<rear_base:
        z+=.012*smooth((rear_base-x)/.138)*smooth((x-RR)/.147)*gauss(k,.721,.157)
    return a([q,t*w,z+rise])

def glass_side(x,v,s=1,out=0):
    xs=xside(x)
    b=a([xs,s*ybelt(xs),belt(xs)])
    t=cap(x,s)
    q=b+(t-b)*v
    q[1]+=s*(out+.014*sin(pi*v)*smooth((t[2]-b[2])/.22))
    return q

def upper():
    group("body")
    yy=np.unique(np.r_[lin(-1,1,55),[-.991,-.978,-.97,-.94,.94,.97,.978,.991]])
    surface("ocean",cap,sorted(set(lin(front_base,FR,42))|{1.099,1.34,1.952,2.132,2.262}),yy,Z)
    surface("ocean",cap,lin(RR,rear_base,23),yy,Z)
    surface("ocean",cap,lin(rear_glass_end,front_glass_start,29),yy,Z)
    for s in (-1,1):
        # Bonnet and hatch shut lines. The seam follows the folded steel, including the hood bulges.
        for seq in [ [(x,s*(.795-.094*(x-1.17))) for x in lin(front_base,2.288,50)],
            [(x,s*(.761+.112*(rear_base-x))) for x in lin(rear_base,-2.32,20)],
            [(x,s*.938) for x in lin(rear_glass_end,front_glass_start,36)]]:
            tube("seal",[cap(x,t,.0012) for x,t in seq],.0028,5)
        tube("edge",[cap(x,s*.681,.0005) for x in lin(1.158,2.203,30)],.0018,6)
    for x,c in [(2.288,.795-.094*(2.288-1.17)),(-2.32,.761+.112*(rear_base+2.32))]:
        tube("seal",[cap(x,t,.0013) for t in lin(-c,c,42)],.0030,5)
    # Tail lift, integrated rather than a separate racing wing.
    surface("sea",lambda t,v:cap(RR+.044*v,t,.011-.010*v**2),lin(-.956,.956,51),[0,.4,.7,1],Z)
    tube("ocean",[cap(RR,t,.004) for t in lin(-.96,.96,48)],.009,7)
    for base,rim in [(rear_base,rear_glass_end),(front_base,front_glass_start)]:
        is_front=base>0
        low=.038 if is_front else .02
        side=.944 if is_front else .91
        t=lambda u:base+(rim-base)*u
        group("glazing")
        surface("glass" if is_front else "privacy",cap,lin(t(low),t(.982),22),lin(-side,side,37),Z)
        group("body")
        for u,w in [(0,low),(.982,1.)]:
            surface("seal",cap,lin(t(u),t(w),3),lin(-side,side,43),Z)
        for s in [-1,1]:
            surface("piano",cap,lin(base,rim,28),lin(s*side,s*(side+.016),3),Z)
            surface("ocean",cap,lin(base,rim,28),lin(s*(side+.016),s,7),Z)
            tube("seal",[cap(x,s*(side+.016),.002) for x in lin(base,rim,32)],.0041,6)
            # Inner A or C post visible in driver view.
            group("cabin")
            tube("dash",[cap(x,s*(side+.037)) - a([.018 if is_front else -.021,s*.032,.043]) for x in lin(base,rim,16)],.025 if is_front else .027,10)
            group("body")
    for s in (-1,1):
        # Driver-side daylight opening has three distinct panes and real pillars.
        def side_patch(st,x0,x1,v0,v1,n,m):
            surface(st,lambda x,v:glass_side(x,v,s),lin(x0,x1,n),lin(v0,v1,m),s*Y)
        x0=-1.604;x1=.932
        side_patch("ocean",rear_base,x0,0,1,12,8)
        side_patch("ocean",x1,front_base,0,1,6,6)
        # Triangular rear quarter and colour-matched C-pillar.
        qfun=knots((x0,.124),(-1.584,.305),(-1.512,.530),(-1.391,.725),(-1.265,.830),(-1.154,.908),(-1.05,.925),(-.3,.926),(.29,.924),(.655,.900),(.801,.856),(.911,.6),(x1,.45))
        for st,xl,xh in [("privacy",x0,-1.224),("piano",-1.224,-1.198),("privacy",-1.198,-.374),("piano",-.374,-.262),("glass",-.262,x1)]:
            group("glazing" if st in ("privacy","glass") else "body")
            surface(st,lambda x,v:glass_side(x,.062+(qfun(x)-.062)*v,s),lin(xl,xh,max(3,int((xh-xl)*57))),lin(0,1,11),s*Y)
        group("body")
        xx=lin(x0,x1,126)
        surface("seal",lambda x,v:glass_side(x,v,s),xx,[0,.062],s*Y)
        surface("seal",lambda x,v:glass_side(x,qfun(x)+v*(1-qfun(x)),s),xx,[0,.335],s*Y)
        surface("ocean",lambda x,v:glass_side(x,qfun(x)+v*(1-qfun(x)),s),xx,[.335,.66,1.],s*Y)
        tube("brushed",[glass_side(x,.016,s,.004) for x in xx],.0060,7)
        tube("piano",[glass_side(x,.061,s,.0025) for x in xx],.004,6)
        tube("brushed",[glass_side(x,qfun(x)+.33*(1-qfun(x)),s,.005) for x in xx],.0058,7)
        tube("seal",[glass_side(x,qfun(x),s,.003) for x in xx],.005,6)
        for x in [-1.21,-.37,-.31,-.27]:
            tube("seal",[glass_side(x,v,s,.003) for v in lin(.024,.951,12)],.0030,5)
        group("cabin")
        for xi in (-.356,-.3):
            tube("dash",[glass_side(xi,v,s,-.047) for v in lin(-.024,.914,12)],.027,9)
        tube("dash",[glass_side(x,.944,s,-.043)-.027*Z for x in lin(-1.572,.936,42)],.020,8)
        tube("dash",[glass_side(x,.01,s,-.035)-.008*Z for x in lin(-1.55,.936,64)],.020,8)
        group("body")
    # Two wiper arms, black rubber edges following the windshield curvature.
    for shift_t,centre in [(-.48,-.195),(.16,.504)]:
        tube("seal",[cap(x,t,.012) for x,t in zip(lin(.995,.907,6),lin(shift_t,centre,6))],.006,6)
        tube("carbon",[cap(x,t,.009) for x,t in zip(lin(.93,.88,16),lin(centre-.299,centre+.306,16))],.0068,6)
    # Shark-fin antenna in the centreline.
    surface("ocean",lambda x,t:a([x,.024*sin(t)*sin(pi*(x+.81)/.181),ztop(x)-.004+sin(pi*(x+.81)/.181)*(.046-.024*cos(t))]),lin(-.81,-.629,13),lin(0,TAU,10,endpoint=False),lambda xyz:xyz-[-.731,0,1.426],wrapv=True)

def end(s,t,v,d=0):
    """s=1 before the front axle, s=-1 behind the rear axle."""
    tip=FR if s>0 else RR
    x=XF if s>0 else XR
    top=cap(tip,t)
    z=SILL+v*(top[2]-SILL)
    y=t*side(x,v)[1]
    dx=(1-abs(t)**3)*sin(pi*v)*(-.057+.026*gauss(v,.22,.21)-.009*gauss(v,.78,.08))
    return a([top[0]+s*(dx+d),y,z])

def fascia():
    group("body")
    for s in (1,-1):
        surface("ocean",lambda t,v:end(s,t,v),lin(-1,1,85),[0,.045,.089,.147,.21,.31,.43,.55,.68,.78,.856,.919,.958,.985,1.],s*X)
        surface("carbon",lambda t,v:end(s,t,0)*(a([1-v,1,1]))+X*v*(XF if s>0 else XR),lin(-1,1,40),[0,1],-Z)
        for t1,t2 in [(-1,-.28),(.28,1)]:
            tube("blade",[end(s,t,.031,.003) for t in lin(t1,t2,23)],.014,8)
        surface("blade",lambda t,v:end(s,t,.04*v,.030-.026*v)+(.013*v-.014)*Z,lin(-.985,.985,59),[0,.4,.89,1],s*X)

def outline(s,pts,style,d,edge=.0,edge_style="graphite",rounding=3):
    p=line_curve(pts,rounding,True)[:-1] if rounding else np.array(pts)
    c=np.mean(p,axis=0)
    q=[[end(s,*((1-k)*c+k*y),d) for y in p] for k in (0.,.28,.53,.74,.91,1.)]
    grid(style,q,s*X,wrapv=True)
    if edge>0:tube(edge_style,q[-1],edge,6,closed=True)

def stripe(s,pts,sty,d,r,n=7,res=4):
    q=line_curve(pts,res)
    tube(sty,[end(s,t,v,d) for t,v in q],r,n)


def plate(s):
    """Identification de démonstration fictive, en deux parties hors format routier."""
    style("ivory","plastic","e1e6e2")
    style("azure","plastic","12509e")
    style("star","plastic","f2cd63")
    n=s*X
    v0,v1,wide,dep=(.28,.472,.293,.024) if s==1 else (.455,.591,.307,.018)
    mid=(v0+v1)/2.
    w=abs(end(s,wide,mid)[1])
    h=(end(s,0,v1)[2]-end(s,0,v0)[2])*.5
    def P(x,z,d=.002):
        return end(s,s*wide*x/w,mid+.5*(v1-v0)*z/h,dep+d)
    surface("ivory",lambda x,z:P(x,z,0),lin(-w,w,28),[-h,0,h],n)
    for k in (-1,1):
        m=k*(w-.019)
        surface("azure",lambda x,z:P(x,z,.001),[m-.019,m,m+.019],[-h,0,h],n)
        cyl("brushed",P(k*(w-.049),0,.0024),n,.0038,.0016,10)
        if k<0:
            text_curved("ivory","F",lambda x,z:P(m+x,z-.016),n,.023,weight=.18)
            for t in lin(0,TAU,12,endpoint=False):
                uc=m+.0105*cos(t)
                zc=.019+.011*sin(t)
                panel("star",[P(uc+.00141*cos(ti),zc+.0014*sin(ti)) for ti in lin(0,TAU,6,endpoint=False)],n)
        else:
            text_curved("ivory","69",lambda x,z:P(m+x,z-.016),n,.0168,weight=.16)
            for tri in [[(-.013,.009),(-.003,.028),(.008,.009)],[(-.002,.009),(.007,.023),(.014,.009)]]:
                panel("ivory",[P(m+x,z) for x,z in tri],n)
    ht=min(.055,.0075+.963*h)
    text_curved("shadow","LYON 069",lambda x,z:P(x,z),n,ht,.925,.158)
    xc=.4625*ht
    panel("shadow",[P(xc+.007*cos(t),.007*sin(t)) for t in lin(0,TAU,12,endpoint=False)],n)

def front():
    group("body")
    # Openings stay just proud of the bumper skin. The contour follows its curvature.
    outline(1,[(-.64,.499),(-.552,.185),(-.475,.122),(0,.12),(.475,.122),(.552,.185),(.64,.499),(.61,.579),(0,.596),(-.61,.579)],"blade",.005,.006,"piano",6)
    outline(1,[(-.616,.48),(-.522,.205),(-.46,.149),(0,.156),(.46,.149),(.522,.205),(.616,.48),(.589,.543),(0,.55),(-.589,.543)],"shadow",.012,.003,"graphite",6)
    # Closely spaced forward-leaning vanes, with bright upper lips.
    for i in range(-23,24):
        t=i*.025
        x=abs(t)
        lo=.155+.40*max(0,(x-.422)/.17)**1.85
        hi=.546-.041*x*x
        if lo>=hi-.019:continue
        def fin(t,j):
            return end(1,t*(.956+.07*j),lo+(hi-lo)*j,.017)
        surface("carbon",fin,[t-.0048,t+.0048],lin(0,1,5),X)
        tube("gunmetal",[fin(t-.004,j)+X*.002 for j in lin(.47,1,4)],.0014,4)
    for v,w in [(.237,.495),(.328,.533),(.422,.562),(.51,.589)]:
        surface("carbon",lambda i,j:end(1,i,j,.018),lin(-w,w,38),[v-.0045,v+.0045],X)
    # Frontal number plate with a neutral typographic identification added later.
    surface("piano",lambda u,v:end(1,u,v,.021),lin(-.306,.306,24),[.265,.374,.486],X)
    plate(1)
    for k in (-1,1):
        outline(1,[(k*u,v) for u,v in [(.613,.204),(.717,.147),(.936,.155),(.952,.260),(.940,.539),(.885,.617),(.792,.600)]],"grille",.005,.005,"blade")
        for h in lin(.216,.537,5):
            stripe(1,[(k*(.643+.355*(h-.213)),h),(k*.815,h+.016),(k*.911,h+.051)],"carbon",.015,.007,5)
        stripe(1,[(k*.612,.181),(k*.74,.145),(k*.933,.184),(k*.933,.382)],"graphite",.021,.006)
        # Outer running light blade descends towards the fender.
        stripe(1,[(k*.894,.716),(k*.921,.663),(k*.95,.552),(k*.956,.37),(k*.945,.315)],"piano",.026,.018,8)
        stripe(1,[(k*.893,.724),(k*.922,.668),(k*.952,.556),(k*.956,.37)],"lamp",.046,.0058,7)
        outline(1,[(k*u,v) for u,v in [(.265,.721),(.453,.689),(.672,.686),(.864,.715),(.96,.805),(.96,.900),(.844,.924),(.608,.888),(.401,.842)]],"piano",.012,.005,"graphite",4)
        outline(1,[(k*u,v) for u,v in [(.291,.735),(.557,.71),(.823,.724),(.928,.797),(.932,.876),(.749,.882),(.578,.854),(.385,.819)]],"optic",.018,.0025,"carbon",4)
        for t in (.538,.650,.766):
            v=.785+(t-.52)*.095
            pt=end(1,k*t,v,.022)
            n=unit([1,k*t**3*.83,.19])
            cyl("piano",pt,n,.036,.011,24,.002)
            cyl("silver",pt+n*.006,n,.031,.003,24,.001)
            cyl("optic",pt+n*.008,n,.027,.003,22)
            cyl("lens",pt+n*.011,n,.021,.005,22,.002)
            cyl("dimled",pt+n*.014,n,.012,.002,20)
            tube("lamp",[pt+Y*.023*sin(i)+Z*.023*cos(i)+n*.014 for i in lin(-1.28,1.28,13)],.0021,5)
        stripe(1,[(k*.282,.757),(k*.451,.85),(k*.677,.90),(k*.840,.916),(k*.946,.889)],"lamp",.041,.0068)
        stripe(1,[(k*.372,.733),(k*.56,.693),(k*.701,.704),(k*.804,.727)],"lamp",.039,.0038)
        stripe(1,[(k*.873,.766),(k*.942,.825)],"amber",.040,.0048)
        stripe(1,[(k*.287,.73),(k*.147,.699),(0,.685)],"piano",.013,.011)
        stripe(1,[(k*.300,.765),(k*.145,.734),(0,.721)],"brushed",.017,.0037)
        # Seam continues as an eyeliner toward the front wing.
        tube("piano",[side(x,v,k,.002) for x,v in line_curve([(XF,.779),(2.024,.806),(1.942,.869),(1.91,.934)],5)],.003,6)
        tube("seal",[side(x,v,k,.002) for x,v in line_curve([(2.115,.56),(2.047,.54),(1.918,.552),(1.81,.59)],6)],.0024,5)
    nose=end(1,0,.733,.022)
    cyl("piano",nose,X,.036,.006,32,.002)
    cyl("brushed",nose+X*.004,X,.029,.006,32,.001)
    cyl("carbon",nose+X*.006,X,.023,.005,28)
    # Cylindrical parking sensors.
    for t in (-.68,-.34,.34,.68):
        cyl("sea",end(1,t,.618,.007),unit([1,t*.74,.12]),.009,.003,12)

def rear():
    group("body")
    # Rear spoiler and upper smoked light bridge.
    outline(-1,[(-.984,.70),(-.96,.821),(-.79,.846),(0,.823),(.79,.846),(.96,.821),(.984,.70),(.789,.668),(.54,.65),(.408,.682),(0,.700),(-.408,.682),(-.54,.65),(-.789,.668)],"piano",.009,.0038,"blade",4)
    for k in (-1,1):
        outline(-1,[(k*u,v) for u,v in [(.405,.725),(.575,.692),(.834,.708),(.954,.751),(.935,.812),(.759,.826),(.57,.806)]],"garnet",.015,.002,"grille",3)
        for t in lin(.552,.92,18):
            surface("coral",lambda u,v:end(-1,k*u,v,.018),[t,t+.010],[.715+.039*(t-.55),.772],-X)
        stripe(-1,[(0,.777),(k*.23,.785),(k*.47,.79),(k*.676,.814),(k*.864,.812),(k*.973,.797)],"rear",.023,.008,8,7)
        stripe(-1,[(k*.413,.752),(k*.54,.709),(k*.694,.699),(k*.822,.729),(k*.935,.763)],"rear",.023,.0068)
        stripe(-1,[(k*.69,.755),(k*.827,.76),(k*.913,.775)],"lamp",.021,.0029)
        surface("piano",lambda x,v:side(x,.774+.237*(x-XR)+v*(.081-.188*(x-XR)),k,.006),lin(XR,-1.773,25),[-1,-.3,0,.5,1.],k*Y)
        corner=[end(-1,k*.968,.796,.023),end(-1,k*.988,.794,.019),side(XR,.787,k,.011)]
        tube("rear",corner+[side(x,.774+.237*(x-XR),k,.012) for x in lin(XR+.022,-1.782,26)],.0059,6)
        # Tailgate seam.
        stripe(-1,[(k*.781,.975),(k*.754,.862),(k*.685,.619),(k*.607,.45),(k*.57,.4),(k*.426,.39),(0,.395)],"seal",.0026,.0023)
        stripe(-1,[(k*.80,.629),(k*.688,.565),(k*.563,.54)],"sea",.003,.0024)
        tube("seal",[side(x,v,k,.0026) for x,v in line_curve([(XR,.49),(-2.027,.509),(-1.912,.605),(-1.81,.641)],5)],.0023,6)
    # Recessed plate ramp.
    outline(-1,[(-.445,.59),(-.32,.437),(0,.412),(.32,.437),(.445,.59),(.38,.624),(0,.632),(-.38,.624)],"sea",.005,.0034,"ocean",3)
    surface("piano",lambda t,v:end(-1,t,v,.014),lin(-.323,.323,24),[.442,.52,.603],-X)
    plate(-1)
    # Accent on the diffuser lip and deep-set exhausts.
    surface("carbon",lambda t,v:end(-1,t,v,.009),lin(-1,1,67),lin(0,.248,8),-X)
    stripe(-1,[(-.974,.237),(-.646,.212),(-.366,.285),(0,.275),(.366,.285),(.646,.212),(.974,.237)],"blade",.023,.013)
    stripe(-1,[(-.96,.258),(-.646,.232),(-.366,.302),(0,.295),(.366,.302),(.646,.232),(.96,.258)],"graphite",.025,.0045)
    for k in (-1,1):
        stripe(-1,[(k*.761,.323),(k*.869,.334),(k*.958,.387)],"garnet",.011,.010)
        stripe(-1,[(k*.761,.323),(k*.869,.334),(k*.958,.387)],"coral",.022,.0045)
        # Rectangular port with two internal circular exhausts.
        q=end(-1,k*.678,.116,.017)
        rm=frame(Y,Z)
        block("graphite",q,(.201,.102,.049),.038,.009,rm,k=6)
        block("shadow",q-X*.019,(.185,.085,.023),.036,.005,rm,k=6)
        for t in (-.043,.043):
            cyl("carbon",q-X*.03+t*Y,X,.036,.006,24,.002)
            cyl("shadow",q-X*.033+t*Y,X,.032,.006,24,.001)
    for t in (-.42,-.22,0,.22,.42):
        block("blade",end(-1,t,.09,.014),(.053,.016,.149),.004,.003,rot(0,.13,0))
    for t in (-.716,-.355,.355,.716):cyl("sea",end(-1,t,.362,.006),-X,.0085,.004,12)
    cyl("brushed",end(-1,0,.766,.03),-X,.031,.009,24,.002)
    cyl("carbon",end(-1,0,.766,.036),-X,.024,.004,22,.001)

def mirrors():
    group("body")
    for s in (-1,1):
        # Mirror tripod and base where the A-pillar meets the belt.
        tube("carbon",[(.698,s*.839,.843),(.669,s*.896,.868),(.607,s*.953,.907)], [.039,.024,.028],10)
        tube("blade",[(.677,s*.843,.875),(.644,s*.906,.896),(.607,s*.955,.906)],[.028,.017,.024],9)
        centre=a([.570,s*1.001,.925])
        # Le miroir passager est plus ouvert vers le conducteur.
        angle=-.23 if s==1 else -.45
        u=unit([angle*s,1,.025*s]); v=unit([.064,-.041*s,1])
        rm=frame(u,v)
        ellipsoid("ocean",centre+rm[:,2]*.019,[.062,.118,.066],22,11,rot(.045*s,.024,-atan(angle)*s))
        front=centre-rm[:,2]*.038
        block("carbon",front,(.212,.118,.039),.044,.009,rm,k=6)
        block("piano",front-rm[:,2]*.017,(.201,.105,.021),.042,.006,rm,k=6)
        glace("gauche" if s==1 else "droite",front-rm[:,2]*.026,(.191,.094,.007),rm)
        tube("lamp",[centre+a([.072*cos(t),.11*sin(t)*s,-.018]) for t in lin(-.43,1.297,17)],.0033,6)

def generate():
    sides(); upper(); fascia(); front(); rear(); mirrors()



