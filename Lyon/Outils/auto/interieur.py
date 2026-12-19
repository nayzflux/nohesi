"""Habitacle gauche, garnitures, instrumentation analogique et aiguilles animables."""
from forme import *
from marques import text_curved
from coque import side, belt, cap, glass_side, rear_glass_end,front_glass_start

STEER=a([.365,.375,.862])
NSTEER=unit([.944,0,-.330])
GAUGE=unit([.95,0,-.31224989991991997])
GAUGE_UP=unit([-GAUGE[2],0,GAUGE[0]])
SPEED=a([.625,.466,.850])
RPM=a([.625,.284,.850])
SWEEP=260

def segment(style,c,u,v,ax,ay,bx,by,w):
    p=c+u*ax+v*ay;q=c+u*bx+v*by
    l=unit((ay-by)*u+(bx-ax)*v)*w*.5
    panel(style,[p+l,p-l,q-l,q+l],-np.cross(u,v) if np.cross(u,v)[0]>0 else np.cross(u,v))
def digits(st,origin,u,v,text,height,weight=.106):
    # Seven-segment scales on dials and console.
    gap=.76
    dots=[(-.237,.45,.237,.45),(.258,.413,.258,.04),(.258,-.04,.258,-.413),(-.237,-.45,.237,-.45),
          (-.258,-.413,-.258,-.04),(-.258,.04,-.258,.413),(-.237,0,.237,0)]
    keys=["abcdef","bc","abged","abgcd","fgbc","afgcd","afgecd","abc","abcdefg","abcdfg"]
    for k,j in enumerate(str(text)):
        mid=origin+(k-.5*(len(str(text))-1))*height*gap*u
        if not j.isdigit():continue
        for ix in keys[int(j)]:
            x,y,z,t=dots[ord(ix)-97]
            segment(st,mid,u,v,x*height,y*height,z*height,t*height,weight*height)

def arcpos(ang):
    ang=radians(ang)
    return GAUGE_UP*cos(ang)-Y*sin(ang)

def dial(p,rpm):
    group("cabin")
    # Tuned so both scales remain visible through the top opening of the wheel.
    pointer="needleRPM" if rpm else "needleSpeed"
    c=p+.005*GAUGE
    cyl("carbon",c+.004*GAUGE,GAUGE,.072,.020,64,.0027)
    cyl("brushed",c-.005*GAUGE,GAUGE,.069,.004,64,.001)
    cyl("piano",c-.005*GAUGE,GAUGE,.0665,.005,64,.0006)
    cyl("screen",c-.006*GAUGE,GAUGE,.062,.004,64)
    # Bring pointer and marks towards driver; the pivot is the fixed rotation axis and may sit in the dial.
    p0=p-.0038*GAUGE
    cyl("screen2",p0+.0008*GAUGE,GAUGE,.029,.001,42)
    tube("glow",[p0+arcpos(t)*.057 for t in lin(-130,130,57)],.00055,5,caps=False)
    ticks=40 if rpm else 52
    for ix in range(ticks+1):
        angle=-SWEEP/2+ix*SWEEP/ticks
        major=ix%(5 if rpm else 4)==0
        e=arcpos(angle)
        d=arcpos(angle+90)
        tip=p0+.060*e
        base=tip-e*(.009 if major else .004)
        h=.00105 if major else .00045
        col="warn" if rpm and ix>=33 else ("digit" if major else "glow")
        panel(col,[base-h*d,tip-h*d,tip+h*d,base+h*d],-GAUGE)
        if major:
            label=str(ix//5 if rpm else 5*ix)
            digits("digit" if col!="warn" else col,p0+.042*e,-Y,GAUGE_UP,label,.00685 if rpm else .0062,.104)
    label="X1000" if rpm else "KM/H"
    text_curved("dimled",label,lambda x,y:p0-Y*x+GAUGE_UP*(y-.016),-GAUGE,.0052,.965,.13)
    segment("glow",p0,-Y,GAUGE_UP,-.012,-.022,.012,-.022,.0008)
    if rpm:
        tube("warn",[p0+arcpos(t)*.063 for t in lin(81,130,19)],.00125,5)
    group(pointer)
    d=arcpos(-130)
    flat=arcpos(-40)
    tip=p0-.0024*GAUGE
    extrusion("warn",[tip-.012*d-.002*flat,tip+.054*d-.0007*flat,tip+.054*d+.0007*flat,tip-.012*d+.002*flat],GAUGE,.00095)
    cyl("graphite",tip-GAUGE*.001,GAUGE,.0075,.0035,24,.0007)
    cyl("dimled",tip-GAUGE*.0034,GAUGE,.0037,.0011,24)
    group("cabin")

def gauges():
    group("cabin")
    c=(RPM+SPEED)*.5
    basis=frame(-Y,GAUGE_UP)
    block("dash",c+GAUGE*.057,(.380,.164,.082),.055,.009,basis,7)
    block("carbon",c+GAUGE*.031,(.365,.154,.045),.048,.008,basis,7)
    block("screen",c+GAUGE*.005,(.345,.147,.009),.043,.004,basis,7)
    for p,rpm in [(SPEED,False),(RPM,True)]:dial(p,rpm)
    # Trip computer between the two dials. Lane marks replace invented telemetry.
    for s in (-1,1):
        segment("glow",c-.007*GAUGE,-Y,GAUGE_UP,.012*s,-.033,.005*s,.015,.0016)
        for k in range(3):
            block("dimled",c-.007*GAUGE+GAUGE_UP*(.026+.004*k)+Y*s*.005,(.007,.0015,.0006),.0005,0,basis,2)
    block("digit",c-.008*GAUGE-GAUGE_UP*.016,(.009,.017,.0007),.0023,0,basis,2)
    # Stitched binnacle brow extends toward the driver.
    def brow(t,r):
        top=sin(pi*t)**.31
        return a([.552+.213*r+.037*abs(2*t-1),.375+(2*t-1)*(.199-.018*r),.774+.185*top-.079*r**3])
    surface("dash",brow,lin(0,1,44),lin(0,1,7),lambda p:p-[.69,.375,.788])
    surface("cabin",lambda t,v:brow(t,0)-Z*v*.010,lin(0,1,44),[0,1],-X)
    tube("leather",[brow(t,0)-Z*.006 for t in lin(0,1,51)],.0057,7)
    tube("linen",[brow(t,.085)+Z*.0012 for t in lin(.04,.96,39)],.0008,4,caps=False)

def steering():
    group("steering")
    c=STEER
    n=NSTEER
    up=unit([-n[2],0,n[0]])
    rm=frame(-Y,up)
    d=unit([.1,0,1])
    def pos(t,r=.169,s=0):
        h=r*cos(t)
        if h<-.130:h=-.130+(h+.13)*.535
        return c-Y*r*sin(t)+up*h+s*n
    values=lin(0,TAU,92,endpoint=False)
    rim=[pos(t) for t in values]
    radius=[.0163+.0044*gauss(cos(t),.25,.236)+.003*gauss(cos(t),-.93,.15) for t in values]
    tube("leather",rim,radius,11,closed=True)
    for a0,a1 in [(1.076,2.184),(TAU-2.184,TAU-1.076)]:
        tt=lin(a0,a1,20)
        tube("rubber",[pos(t) for t in tt],[.0178+.0044*gauss(cos(t),.25,.236) for t in tt],11)
        for end in (a0,a1):
            tube("graphite",[pos(end-.007),pos(end+.007)],.021,12)
        for i in range(18):
            theta=a0+.025+i*(a1-a0-.05)/18
            segment("linen",pos(theta,.160,-.016),unit(-Y*cos(theta)-up*sin(theta)),n,-.002,0,.002,0,.00081)
    tube("dimled",[pos(-.022),pos(.022)],.0169,14)
    # Airbag and its stitched border.
    cyl("cabin",c+n*.01075,n,.068,.0525,38,.006)
    block("piano",c-n*.006,(.155,.109,.036),.043,.006,rm,7)
    block("leather",c-n*.019,(.149,.104,.033),.044,.009,rm,8)
    loop=rounded_path(.135,.091,.039,8)
    tube("cabin",[c-.035*n-Y*u+up*v for u,v in loop],.00115,5,closed=True)
    cyl("graphite",c-.036*n,n,.021,.003,32,.001)
    cyl("piano",c-.037*n,n,.018,.004,30,.001)
    # Broad lower spoke with a floating metallic insert.
    for sign in (-1,1):
        c0=c+sign*.024*Y-.041*up
        c1=c+sign*.067*Y-.142*up
        tube("brushed",[c0,c1],[.012,.0095],8)
        tube("blade",[c0+.011*n,c1+.009*n],[.014,.011],8)
        y=Y*sign
        arm=c+y*.109-.009*up
        block("graphite",arm,(.112,.059,.030),.023,.004,rm,5)
        block("piano",arm-.014*n,(.103,.052,.015),.018,.003,rm,5)
        block("cabin",arm-.022*n,(.055,.039,.006),.008,.001,rm,4)
        cyl("graphite",arm-.027*n,n,.012,.005,18,.001)
        cyl("carbon",arm-.030*n,n,.0095,.004,18,.0005)
        for k in (-1,1):
            segment("digit",arm-.026*n,y,up,k*.015,.006,k*.022,.006,.001)
            segment("digit",arm-.026*n,y,up,k*.015,-.006,k*.022,-.006,.001)
        # Paddle shifters beneath the wheel.
        block("brushed",c+n*.039+.123*y+.014*up,(.028,.105,.009),.009,.001,rm,4)
        segment("piano",c+n*.033+.123*y+.047*up,y,up,-.005,0,.005,0,.0013)
        if sign==-1:segment("piano",c+n*.033+.123*y+.047*up,y,up,0,-.005,0,.005,.0013)
    group("cabin")
    # Column and static stalks.
    cyl("cabin",c+n*.194,n,.056,.313,24,.009)
    for sign in (-1,1):
        q=c+n*.078+Y*sign*.051
        tube("carbon",[q,q+sign*.091*Y,q+sign*.136*Y+.017*Z],[.013,.011,.016],9)
        cyl("piano",q+sign*.143*Y+.018*Z,Y,.016,.026,16,.003)
        cyl("brushed",q+sign*.132*Y+.018*Z,Y,.0168,.003,16)

def console():
    group("cabin")
    # Driver-oriented centre display: no fake geographic data or fixed speed.
    c=a([.590,-.013,.78])
    n=unit([1.,-.236,-.295]);u=unit([-.236,-1,0])
    rm=frame(u,a([.295,0,1]))
    v=rm[:,1];n=-rm[:,2]
    block("cabin",c+n*.022,(.345,.199,.052),.033,.013,rm,7)
    block("graphite",c-.005*n,(.340,.192,.017),.029,.004,rm,7)
    block("piano",c-.011*n,(.335,.186,.012),.027,.003,rm,7)
    screen=c-n*.018
    block("screen",screen,(.303,.160,.004),.015,.001,rm,5)
    # Four layered curved lines and a minimal audio equaliser.
    for j in range(3):
        q=[screen-n*.003+i*u+(.026*sin(21*i+j*.27)+.013*sin(30*i-j*.4)+j*.003-.002)*v for i in lin(-.141,.139,44)]
        tube(("glow","dimled","display")[j],q,.00095 if j==2 else .00065,4,caps=False)
    for i in range(34):
        hh=.010*(.35+.65*abs(sin(i*.32)*cos(i*.21)))
        segment("display",screen-n*.003,u,v,-.13+i*.004,-.05,-.13+i*.004,-.05+hh,.0012)
    for i in range(5):
        cx=screen-n*.003+v*.061+u*(-.129+.06*i)
        block("glow" if i>0 else "display",cx,(.031,.003,.001),.001,0,rm,2)
    for i in range(3):
        cyl("digit",screen-.004*n+v*(-.059)+u*(.107+.011*i),n,.002,.001,9)
    # Climate control bar, knurled rotary dials and piano keys.
    ca=a([.526,-.004,.631])
    rm=frame(-Y,[.51,0,1])
    n=-rm[:,2];u=rm[:,0];v=rm[:,1]
    block("carbon",ca,(.294,.078,.035),.025,.007,rm,6)
    for s in (-1,1):
        pos=ca+s*.109*u-.027*n
        cyl("graphite",pos,n,.027,.029,30,.0025)
        cyl("screen",pos-.015*n,n,.023,.005,28,.001)
        digits("digit",pos-.018*n,u,v,21,.012)
        for k in range(16):
            ang=2*pi*k/16
            p=pos+.027*(cos(ang)*u+sin(ang)*v)
            tube("brushed",[p-.011*n,p+.006*n],.0007,4,caps=False)
    for k in range(-3,4):
        pos=ca+.021*u*k-.025*n
        block("graphite",pos,(.0185,.031,.023),.004,.003,rm,3)
        block("carbon",pos-.009*n+.0015*v,(.0175,.026,.008),.003,.001,rm,3)
        segment("warn" if not k else "digit",pos-.014*n,u,v,-.004,0,.004,0,.0013)
    # Raised tunnel, gear selector and twin cup recesses.
    block("leather",[-.046,0,.414],(1.38,.262,.245),.045,.032)
    block("graphite",[.148,0,.535],(.814,.244,.034),.043,.006)
    block("piano",[.15,0,.548],(.792,.232,.025),.041,.006)
    for y in (-.053,.053):
        cyl("graphite",[.045,y,.56],Z,.045,.009,28,.003)
        cyl("shadow",[.045,y,.565],Z,.040,.006,28)
    tube("brushed",[(.301,.014,.56),(.293,.014,.624),(.272,.014,.648)],[.034,.022,.03],12)
    block("leather",[.268,.014,.645],(.084,.056,.041),.019,.008,rot(0,.15,0),5)
    block("brushed",[.237,.014,.65],(.02,.052,.028),.008,.003,rot(0,.15,0),4)
    for i in range(6):
        block("gunmetal",[.217+.043*i,-.073,.564],(.033,.035,.012),.004,.002)
    block("saddle",[-.308,0,.563],(.45,.227,.098),.039,.02)
    tube("linen",[(-.308+x,y,.609) for x,y in rounded_path(.392,.191,.035,6)],.0013,5,closed=True)


def trim_dashboard():
    group("cabin")
    # Soft, continuously curved dashboard sweeping into both door caps.
    def face(y,q):
        yp=abs(y)
        fore=.556+.066*gauss(y,-.271,.404)-.067*yp**3+.046*(q-.5)**2
        fore+=.129*smooth((y+.275)/.082)*smooth((.632-y)/.085)
        height=.807+.017*gauss(y,.371,.24)-.025*yp**3
        return a([fore,y,.46+(height-.46)*q])
    def top(y,u):
        p=face(y,1)
        return a([p[0]+u*(.992-.23*y*y-p[0]),y,p[2]+u*.047+.009*sin(u*pi)])
    yy=lin(-.810,.810,50)
    surface("cabin",face,yy,lin(0,1,7),-X)
    surface("dash",top,yy,lin(0,1,15),Z)
    surface("cabin",lambda y,t:top(y,1)+.038*Z*t+.039*t*X,yy,[0,1],-X)
    surface("saddle",lambda y,t:face(y,.288+.43*t)-X*.006,yy,[0,.23,.7,1],-X)
    surface("leather",lambda y,t:face(y,.761+.179*t)-X*.004,yy,[0,.32,1],-X)
    for k,sty in [(1,"leather"),(.944,"brushed"),(.871,"display"),(.742,"graphite"),(.724,"linen"),(.282,"umber")]:
        tube(sty,[face(y,k)-X*.006 for y in yy],.0055 if k==1 else (.003 if sty=="brushed" else .0018),6)
    for y0,y1 in [(-.774,-.209),(.56,.774)]:
        surface("grille",lambda y,v:face(y,v)-X*.005,lin(y0,y1,32),[.784,.918],-X)
        for k in (.808,.838,.868,.898):
            tube("blade",[face(y,k)-X*.009 for y in lin(y0,y1,16)],.0021,5)
        for yy0 in lin(y0+.014,y1-.014,5):
            tube("cabin",[face(yy0,t)-X*.009 for t in (.797,.905)],.0019,5,caps=False)
        block("brushed",face(y0*.23+y1*.77,.842)-X*.014,(.038,.009,.006),.003,.0009,frame(Y,Z))
    # Passenger glove box, defrost slots and stereo speaker.
    tube("umber",[face(y,.335)-X*.008 for y in lin(-.777,-.222,25)],.0022,6)
    block("graphite",face(-.489,.591)-X*.014,(.074,.015,.007),.004,.002,frame(Y,Z))
    for sign in (-1,1):
        for k in (.792,.844):
            tube("grille",[top(sign*y,k)+Z*.001 for y in lin(.124,.612,17)],.0037,6)
    for i in range(-4,5):
        tube("cabin",[top(y,.640+.029*i)+Z*.001 for y in lin(-.093,.093,10)],.0024,4,caps=False)
    # Firewall, sloping pedal support, dead pedal and accelerator.
    box("carpet",(.882,0,.535),(.12,1.63,.644),rot(0,.204,0))
    block("carpet",(.51,.322,.292),(.495,.592,.073),.027,.007,rot(0,-.17,0))
    for y,w in [(.594,.082),(.403,.081),(.271,.051)]:
        pos=a([.724,y,.388])
        rm=frame(Y,a([.28,0,1]))
        block("rubber",pos,(w,.127,.013),.009,.003,rm)
        for t in lin(-.047,.047,5):
            block("graphite",pos-.007*X+rm[:,1]*t,(w*.79,.008,.003),.002,.0008,rm)

def interior_side():
    group("cabin")
    for s in (-1,1):
        def wall(x,u):
            u0=side(x,1,s)
            y=s*(.810-.016*cos(8*u)+.014*x*x-.047*gauss(u,.45,.17))
            z=.223+(u0[2]-.233)*u
            # The rear wheel arch follows the backrest below the belt line.
            k=smooth((-x-.90)/.137)*smooth((.861-z)/.079)
            return a([x,y*(1-k)+s*.635*k,z])
        xx=lin(-1.59,.938,55)
        surface("cabin",wall,xx,lin(0,1,19),-s*Y)
        surface("saddle",lambda x,u:wall(x,u)-s*Y*.003,xx,lin(.495,.826,12),-s*Y)
        surface("leather",lambda x,u:wall(x,u)-s*Y*.003,xx,lin(.844,1,7),-s*Y)
        surface("dash",lambda x,v:wall(x,1)*(1-v)+v*side(x,.999,s),xx,[0,1],Z)
        for q,st,r in [(.832,"brushed",.005),(.801,"glow",.0019),(.538,"linen",.0011),(.917,"cabin",.003)]:
            tube(st,[wall(x,q)-s*Y*.006 for x in xx],r,6)
        for x in (-.73,.178):
            block("leather",[x,s*.743,.521],(.54,.083,.061),.031,.010)
            grip=a([x+.068,s*.760,.703])
            rm=frame(X,Z)
            block("piano",grip,(.197,.062,.032),.019,.005,rm,5)
            block("brushed",grip-s*.016*Y,(.138,.021,.029),.008,.003,rm,5)
            cyl("carbon",a([x+.239,s*.758,.385]),Y,.067,.017,26,.004)
            cyl("grille",a([x+.239,s*.747,.385]),Y,.062,.006,26,.001)
            for i in range(4):
                block("piano",[x+.071+.027*i,s*.726,.555],(.020,.022,.012),.003,.001)
        tube("seal",[wall(-.313,u)-s*Y*.012 for u in lin(.10,1,22)],.0045,6)
        tube("dash",[wall(-.320,.866)-s*Y*.037,[-.339,s*.614,1.219]],.037,9)
        tube("seal",[[-.277,s*.746,.58],[-.356,s*.713,1.123]],.011,7)
    # Headliner and mounting bracket of the frameless mirror.
    surface("dash",lambda x,t:cap(x,t,-.028),lin(rear_glass_end,front_glass_start,16),lin(-.988,.988,25),-Z)
    for sign in (-1,1):
        block("wool",[.043,.338*sign,1.289],(.164,.338,.025),.012,.003,rot(0,.151,0))
    rm=frame(a([.36,1.,0.]),a([.095,0,1]))
    socle=a([.325,0.,1.218])
    tube("carbon",[(.127,0,1.331),(.26,0,1.305),(.357,-.015,1.274),(.365,-.017,1.23),socle+rm[:,2]*.012],[.020,.016,.011,.010,.009],12)
    block("piano",socle,(.239,.074,.035),.019,.005,rm,6)
    glace("centre",socle-rm[:,2]*.019,(.228,.064,.005),rm)
    # Parcel shelf and padding across the base of the rear window.
    box("carpet",[-1.435,0,.757],(.153,1.253,.311))
    surface("dash",lambda x,v:a([x,v*.775,.923+.012*(1-v*v)]),[-1.829,-1.34],lin(-1,1,17),Z)

def seats():
    group("cabin")
    for s in (-1,1):
        c=a([-.043,s*.375,.329])
        rm=rot(0,.081,0)
        block("carpet",c,(.477,.462,.137),.063,.02)
        block("saddle",c+.079*Z,(.471,.453,.119),.077,.026,rm,5)
        block("umber",c+.130*Z,(.379,.314,.047),.048,.013,rm,4)
        for i in range(5):
            h=c+X*(.143-.077*i)+Z*(.152+.006*i)
            block("saddle",h,(.073,.289,.036),.021,.009,rm,4)
        for side in (-1,1):
            ellipsoid("sienna",c+.161*Z+side*.192*Y,[.225,.059,.074],18,9,rm)
            tube("linen",[c+a([x,.189*side,.226-.072*x-1.11*x*x]) for x in lin(-.168,.168,19)],.0012,5)
        # Bucket-style backrest with separate leather bolsters and stitched shoulder pads.
        rm=rot(0,-.216,0)
        fore=rm[:,0]; up=rm[:,2]
        centre=c-.207*X+.432*Z
        back=frame(Y,up)
        block("cabin",centre,(.466,.686,.114),.112,.022,back,6)
        block("umber",centre+.042*fore,(.426,.664,.089),.098,.009,back,5)
        for i in range(7):
            pos=centre+fore*(.092+.011*cos(i))+up*(.225-.084*i)
            block("saddle",pos,(.294,.084,.033),.028,.009,back,4)
        for sign in (-1,1):
            p=centre+sign*.183*Y+.096*fore
            ellipsoid("sienna",p,[.088,.062,.318],20,10,rm)
            for v in (.04,-.032):
                tube("linen",[p+Y*v+up*z+fore*.086*sqrt(max(0,1-(z/.318)**2-(v/.062)**2)) for z in lin(-.224,.224,18)],.00125,5)
            tube("graphite",[centre+Y*sign*.072+up*.272,centre+Y*sign*.072+up*.428],.007,8)
        block("saddle",centre+up*.436+.029*fore,(.243,.209,.118),.068,.022,back,6)
        block("sienna",centre+up*.435+.084*fore,(.216,.185,.054),.057,.011,back,5)
    # Rear bench, seatbacks and head restraints.
    block("saddle",[-.967,0,.421],(.52,1.231,.124),.055,.021,rot(0,.131,0))
    for k in (-1,0,1):
        rm=frame(Y,a([-.317,0,1]))
        block("saddle",[-1.272,k*.410,.699],(.417,.565,.165),.074,.021,rm,5)
        block("umber",[-1.219,k*.410,.703],(.362,.474,.120),.065,.017,rm,4)
        if k:block("sienna",[-1.326,k*.410,1.012],(.226,.167,.112),.047,.019,rm,4)

def generate():
    interior_side()
    seats()
    trim_dashboard()
    gauges()
    console()
    steering()
    group("body")

