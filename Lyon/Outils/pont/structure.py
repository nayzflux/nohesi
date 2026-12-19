"""Travées métalliques, piles doubles et culées. Répartition établie sur les
vues Grand Lyon et le dossier d'inventaire IA69006596, altitudes LiDAR.
"""
from geometry import D,np,deck,mesh,xyz,along,lathe,norm
from level import W,L
from deck import S,PALE

P1=58.70
P2=146.75
STEEL=np.array([160,179,183])
WEB=np.array([160,183,187])
RIM=np.array([184,198,194])
BOTTOM=np.array([146,163,165])
BLOCK=np.array([157,149,136])
DARK=np.array([68,75,73])
BEAMS=[(-14.84,-8.49),(-3.48,3.22),(8.23,14.58)]

def soffit(s):
    """Les trois paraboles ont des valeurs communes au droit de chaque pile.
    Courbes estimées sur les retours du bord de la semelle inférieure."""
    s=np.asarray(s)
    u=s-P2
    return np.select([s<P1,s>P2],[168.963+.0221*s-.000609*s**2,
              168.160+.0471*u-.000556*u**2],168.160+.0007719*(s-P1)*(P2-s))

def cross_section(s):
    h=D.height(s,0)
    return h-.204,soffit(s)

def bearing(part,s,t,zlow,zhigh,width=1.15):
    # Appui à balancier et deux plaques d'assise.
    for h in (zlow+.067,zhigh-.062):
        part.box([s,t,h],[width,1.18,.14],DARK+28)
    part.box([s,t,(zlow+zhigh)*.5],[width*.64,.866,zhigh-zlow-.23],DARK)
    for x in [-1,1]:
        part.box([s+x*width*.43,t,zlow+.176],[.095,.91,.09],DARK+11)

def girders():
    support=mesh('metal','decor')
    # Sous-face de la dalle et bandeaux latéraux de rive.
    ss=np.unique(np.r_[S,P1,P2])
    ztop,z0=cross_section(ss)
    support.grid(xyz(ss[:,None],[-W/2,W/2],ztop[:,None]),BOTTOM-21,True)
    for side in (-1,1):
        t=side*W*.5
        a=xyz(ss,t,ztop)
        b=deck(ss,t,side)
        support.grid(np.stack([a,b],axis=1),PALE,side>0)
        along(support,ss,t-side*.164,ztop-.044,.389,.136,STEEL)
        along(support,ss,t-side*.158,ztop-.128,.478,.032,RIM)
        along(support,ss,t-side*.038,b[:,2]-.047,.127,.089,RIM)
    for lo,hi in BEAMS:
        mid=(lo+hi)*.5
        along(support,ss,mid,(ztop+z0)*.5,hi-lo,ztop-z0,WEB)
        along(support,ss,mid,z0,hi-lo+.094,.048,BOTTOM)
        along(support,ss,mid,ztop-.045,hi-lo+.13,.110,RIM)
        for t in (lo+.17,hi-.17):along(support,ss,t,z0-.039,.138,.049,BOTTOM-4)
        for s in (P1,P2):
            for t in np.linspace(lo+.77,hi-.77,3):
                bearing(support,s,t,167.29,soffit(s)-.016)
    # Deux vides entre les trois poutres-caissons. Traverses selon les panneaux.
    for left,right in [(-8.49,-3.48),(3.22,8.23)]:
        for t in np.linspace(left+.82,right-.82,4):
            along(support,ss,t,ztop-.166,.038,.34,STEEL-19)
            along(support,ss,t,ztop-.328,.15,.029,BOTTOM)
        for j,s in enumerate(np.linspace(1.,L-1.,70)):
            t=(left+right)*.5
            z,lower=cross_section(s)
            h=.51 if j%3 else .96
            support.box([s,t,z-h*.5],[.065,right-left+.036,h],STEEL-20)
            support.box([s,t,z-h+.025],[.214,right-left+.051,.05],STEEL-9)
            if j%3==0:
                for x in [left+.11,right-.11]:
                    support.box([s,x,(z+lower)*.5],[.113,.22,z-lower],STEEL-18)
        for s in [1.32,P1,P2,L-1.6]:
            z,lower=cross_section(s)
            support.box([s,(left+right)*.5,(z+lower)*.5],[.23,right-left+.04,z-lower],STEEL-20)
    # Couvre-joints verticaux et files de têtes de rivets sur les âmes latérales.
    for side in (-1,1):
        t=BEAMS[0][0] if side<0 else BEAMS[2][1]
        for x in np.linspace(3.35,L-3.35,22):
            top,low=cross_section(x)
            h=top-low-.175
            support.box([x,t+side*.012,low+h*.5+.022],[.281,.038,h],STEEL)
            for u in (-.093,-.035,.035,.093):
                zz=np.linspace(low+.121,top-.24,max(7,int(h/.161)))
                for z in zz:
                    # Bossage polygonal au lieu d'une texture de rivets sans volume.
                    q=np.linspace(0,np.pi*2,7)
                    disk=xyz(x+np.sin(q)*.019,t+side*.029,z+np.cos(q)*.019)
                    v=np.vstack([disk,xyz(x+u,t+side*.049,z)])
                    v[:7,0]+=u
                    support.add(v,[[7,k,k+1] for k in range(6)],STEEL-21,side<0)
    # Réseaux secs sous la culée de rive gauche, chemin de câbles et suspentes.
    for sign in (-1,1):
        xs=np.linspace(P2,L-1.16,38)
        t=-8.87 if sign<0 else 8.61
        for dt in (-.09,.09):
            lathe(support,xyz(xs,t+dt,soffit(xs)-.251),.057,DARK,8)
        for x in np.arange(148,L-.92,2.52):
            support.box([x,t,soffit(x)-.163],[.079,.054,.308],STEEL-40)
            support.box([x,t,soffit(x)-.321],[.079,.51,.063],STEEL-37)
        for x in [184.52,197.57]:
            for dx in (-.073,.073):
                lathe(support,xyz(x+dx,[0.,sign*14.75],soffit(x)-.36),.042,DARK,8)
            for t in np.arange(.52,14.7,1.48):
                if 3.24<t<8.5:continue
                support.box([x,t*sign,soffit(x)-.406],[.302,.074,.054],STEEL-46)
                support.box([x+.148,t*sign,soffit(x)-.225],[.049,.074,.424],STEEL-46)

def stonework(poly,levels,base,rng):
    core=mesh('stone','barrier')
    skin=mesh('stone','decor')
    p=np.asarray(poly,float)
    assert np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))>0.
    z0=levels[0]
    z1=levels[-1]
    lo=xyz(*p.T,z0)
    hi=xyz(*p.T,z1)
    fan=np.array([[0,k,k+1] for k in range(1,len(p)-1)])
    core.add(hi,fan,base+6)
    core.add(lo,fan,base-36,True)
    for i,(a,b) in enumerate(zip(p,np.roll(p,-1,axis=0))):
        core.quad(lo[i],lo[(i+1)%len(p)],hi[(i+1)%len(p)],hi[i],base-38)
        length=np.linalg.norm(b-a)
        direction=norm(b-a)
        outer=np.array([direction[1],-direction[0]])
        # Décalage des joints d'une assise à l'autre. Teintes assombries au niveau d'eau.
        for j,(z,z2) in enumerate(zip(levels,levels[1:])):
            n=max(1,int(round(length/(1.32 if j%3 else 1.86))))
            div=np.linspace(0,length,n+1)
            div[1:-1]+=rng.uniform(-.255,.255,n-1)
            for u,v in zip(div,div[1:]):
                c=base+int(rng.integers(-9,10))
                c=c-(22 if z<162.78 else 0)
                c=c+(-9 if j%4==2 else 4 if j==(len(levels)-2) else 0)
                q=a+direction*(u+.009)+outer*.004
                r=a+direction*(v-.009)+outer*.004
                d=outer*(.014 if j%4!=2 else .033)
                p0=np.array([xyz(*q,z+.008),xyz(*r,z+.008),xyz(*r,z2-.008),xyz(*q,z2-.008)])
                inset=np.array([xyz(*(q+d+direction*.016),z+.025),xyz(*(r+d-direction*.016),z+.025),
                                xyz(*(r+d-direction*.016),z2-.025),xyz(*(q+d+direction*.016),z2-.025)])
                skin.quad(*inset,c)
                for k in range(4):skin.quad(p0[k],p0[(k+1)%4],inset[(k+1)%4],inset[k],c-7)

def supports():
    rng=np.random.default_rng(1958)
    for x in (P1-.05,P2-.11):
        # Deux becs en plan, ouverture centrale au-dessus de l'eau.
        nose_s=[(x,-17.98),(x+1.62,-15.31)]
        nose_n=[(x+1.62,15.07),(x,17.74),(x-1.62,15.07)]
        left=(x-1.62,-15.31)
        low=[161.0,162.33,162.78,163.32,163.90,164.52]
        stonework(nose_s+[(x+1.62,-5.01),(x-1.62,-5.01),left],low,BLOCK,rng)
        stonework([(x+1.62,4.77)]+nose_n+[(x-1.62,4.77)],low,BLOCK,rng)
        stonework(nose_s+nose_n+[left],[164.52,165.09,165.62,166.21,166.76,167.29],BLOCK,rng)
    for lo,hi in [(0,.79),(L-1.08,L)]:
        t=W*.5-.026
        poly=[(lo,-t),(hi,-t),(hi,t),(lo,t)]
        levels=[161.56,162.34,163.07,163.57,164.09,164.65,165.16,165.55,
                166.03,166.57,166.93,167.45,168.25,168.97]
        stonework(poly,levels,BLOCK+4,rng)
        x=(lo+hi)*.5
        a=mesh('stone','barrier')
        top=D.height(x,0)-.177
        a.box([x,0,(168.97+top)*.5],[hi-lo-.024,W-.08,top-168.97],BLOCK-10)

def build():
    girders()
    supports()

