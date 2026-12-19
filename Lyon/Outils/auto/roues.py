"""Roues indépendantes. Les axes et les centres sont ceux du modèle livré."""
from forme import *
from coque import AF, HALFTRACK, R
from marques import text_curved

WHEEL_PIVOTS={f"wheel{end}{side}":[xx,yy,R] for end,xx in (("F",AF),("R",-AF)) for side,yy in (("L",HALFTRACK),("R",-HALFTRACK))}
def spoke(style,orig,theta,shapes,reverse):
    # Local positions are radius, offset normal to the spoke, distance from rim centre.
    v=[]
    for r,wd,off,depth in shapes:
        v.extend([(r,off-wd*.5,depth),(r,off+wd*.5,depth),(r,off+wd*.5,depth-.025),(r,off-wd*.5,depth-.025)])
    av=np.asarray(v)
    u=unit([cos(theta),0,sin(theta)])
    w=unit([-sin(theta),0,cos(theta)])
    n=Y*reverse
    q=orig+av[:,0,None]*u+av[:,1,None]*w+av[:,2,None]*n
    p=q.reshape(-1,4,3)
    for k,direction in enumerate([n,w,-n,-w]):
        grid(style if k!=0 else "rim",[p[:,k],p[:,(k+1)%4]],direction)
    panel(style,p[0],-u)
    panel(style,p[-1],u)
def generate():
    for name,pivot in WHEEL_PIVOTS.items():
        group(name)
        s=1 if name.endswith("L") else -1
        c=a(pivot)
        n=s*Y
        # The outer roll-over is continuous across the tyre crown.
        lathe("rubber",c,n,[(-.095,.252),(-.117,.261),(-.122,.284),(-.121,.310),(-.113,.336),(-.098,.348),(-.087,.351),(-.064,R),(-.062,R-.0008),(-.061,R-.0045),(-.056,R-.0045),(-.055,R),(-.026,R),(-.024,R-.0045),(-.018,R-.0045),(-.016,R),(.016,R),(.018,R-.0045),(.024,R-.0045),(.026,R),(.055,R),(.056,R-.0045),(.061,R-.0045),(.062,R-.0008),(.064,R),(.087,.351),(.098,.348),(.113,.336),(.121,.310),(.122,.284),(.117,.261),(.095,.252)],64)
        # Grooves, bevelled shoulder, two fine moulded rings.
        for w in (-.059,-.021,.021,.059):
            lathe("seal",c,n,[(w-.0025,R-.0042),(w+.0025,R-.0042)],64)
        for radius,axial in [(.288,.1223),(.322,.1186)]:
            lathe("tread",c,n,[(axial,radius-.0015),(axial+.0005,radius+.0015)],64,reverse=True)
        # Moulded size on the sidewall follows its radius and bulge.
        def embossed(x,y):
            t=x/.302
            radius=.302+y
            offset=.123-(radius-.284)*.0385
            return c+offset*n+radius*(-s*sin(t)*X+cos(t)*Z)
        text_curved("tread","245/40 R20",embossed,n,.01765,.958,.14)
        # Shallow chevron blocks on the tread. The tyre itself is the scale reference.
        for i in range(34):
            t=TAU*i/34
            for sign in (-1,1):
                surface("seal",lambda j,u:c+n*sign*j+a([(R+.0-4.45*max(0,j-.068)**2)*cos(t+u+.55*j*sign),0,(R+.0-4.45*max(0,j-.068)**2)*sin(t+u+.55*j*sign)]),[.013,.06,.098],[-.006,.006],lambda xyz:xyz-c)
        # Barrel and rolled polished lip of the 20 inch wheel.
        lathe("blade",c,n,[(-.101,.253),(-.100,.260),(.098,.260),(.111,.253),(.110,.238),(.101,.229),(-.082,.229),(-.102,.242),(-.101,.253)],56)
        lathe("rim",c,n,[(.108,.258),(.116,.254),(.116,.247),(.106,.246)],64)
        lathe("graphite",c,n,[(.103,.244),(.109,.242),(.104,.232)],60)
        # Ventilated brake rotor and bright hub.
        cyl("carbon",c+n*.018,n,.191,.021,54,.005)
        cyl("disc",c+n*.032,n,.188,.009,54,.002)
        cyl("gunmetal",c+n*.042,n,.101,.027,48,.003)
        cyl("blade",c+n*.052,n,.089,.025,34,.002)
        for i in range(16):
            for r,t in ((.172,.026),(.153,.105),(.131,.153)):
                angle=TAU*i/16+t
                d=unit([cos(angle),0,sin(angle)])
                tang=unit([-sin(angle),0,cos(angle)])
                center=c+n*.0367+r*d
                poly=[center+.0035*(cos(ti)*d+sin(ti)*tang) for ti in lin(0,TAU,7,endpoint=False)]
                panel("seal",poly,n)
        front=name.startswith("wheelF")
        group(name.replace("wheel","brake"))
        caliper=c+(-1 if front else 1)*X*.151+n*.021
        block("brake",caliper,(.094,.202,.048),.027,.007,frame(X,Z),4)
        block("garnet",caliper+n*.026,(.054,.116,.008),.013,.002,frame(X,Z))
        for dz in (-.055,.055):
            cyl("graphite",caliper+n*.026+dz*Z,n,.009,.009,9)
        group(name)
        # Five tapered, Y-split spokes, never painted on a flat disk.
        for k in range(5):
            angle=TAU*k/5+.155*s
            spoke("blade",c,angle,[(.035,.051,.002*s,.102),(.066,.043,.005*s,.094),(.093,.047,.005*s,.089),(.127,.055,.003*s,.092)],s)
            for sign in (-1,1):
                spoke("blade",c,angle,[(.115,.030,sign*.013+s*.005,.091),(.134,.025,sign*.020+s*.005,.093),(.197,.021,sign*.048+s*.011,.102),(.235,.024,sign*.070+s*.008,.110)],s)
            spoke("blade",c,angle+pi/5,[(.061,.012,0,.080),(.178,.012,s*.007,.086),(.242,.022,s*.004,.097)],s)
            point=c+.040*(cos(angle+.57)*X+sin(angle+.57)*Z)
            cyl("grille",point+n*.102,n,.011,.008,10)
            cyl("graphite",point+n*.106,n,.007,.006,6)
        cyl("blade",c+n*.076,n,.058,.052,42,.004)
        cyl("silver",c+n*.103,n,.029,.006,30,.0014)
        cyl("piano",c+n*.108,n,.025,.005,26,.001)
        cyl("gunmetal",c+n*.111,n,.019,.004,20,.001)
    group("body")

