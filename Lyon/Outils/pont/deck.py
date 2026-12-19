"""Chaussée bombée, trottoirs, deux joints de chaussée et garde-corps du pont."""
from level import W,L,curb,SOUTH,NORTH
import wear
from geometry import D,np,deck,mesh,xyz,along,lathe

ASPHALT=np.array([86,84,82])
PAVEMENT=np.array([158,132,126])
STONE=np.array([169,155,144])
PALE=np.array([185,202,199])
TOP_RAIL=np.array([170,185,179])
S=np.unique(np.clip(np.r_[np.arange(0,L,.85),NORTH[:,0],SOUTH[:,0],L],0,L))
# Niveau de début et fin de chaque segment. La cote ne doit pas dériver aux raccords.
RAIL={-1:-15.135,1:14.94}

def end_caps(t,side):
    # Le joint d'extrémité ferme la coupe sur les deux profils de la voirie.
    part=mesh('metal','decor')
    for s,k in [(0,0),(L,-1)]:
        tt=t[k]
        top=deck(s,tt,side,.007)
        bottom=xyz(s,tt,D.height(s,0)-.186)
        part.grid(np.stack([bottom,top],axis=1),[76,76,72],(s==0)^(side<0))

def road():
    xs=S[:,None]
    t=np.column_stack([curb(S,-1),np.broadcast_to(np.arange(-10.,8.001,.5),(len(S),37)),
                       np.linspace(8,curb(S,1),6,axis=-1)[:,1:]])
    drainage=np.maximum(np.exp(-(t-curb(xs,-1))/.45),np.exp((t-curb(xs,1))/.45))
    # Patine resserrée aux fils d'eau, chaussée centrale de teinte commune à la voirie.
    colors=ASPHALT[None,None,:]-drainage[:,:,None]*11.
    colors+=wear.value(xs,t)[:,:,None]
    mesh('asphalt','road').grid(deck(xs,t),colors)
    end_caps(t,0)
    sidewalk=mesh('concrete','ground')
    curbface=mesh('stone','barrier')
    curbtop=mesh('stone','ground')
    joints=mesh('stone','decor')
    for side in (-1,1):
        tb=curb(S,side)
        te=tb+side*.30
        ext=side*W*.5
        t=np.linspace(te,ext,11,axis=-1)
        sidewalk.grid(deck(xs,t,side),PAVEMENT,side<0)
        end_caps(t,side)
        end_caps(np.column_stack([tb,te]),side)
        q0=deck(S,tb)
        q1=deck(S,tb,side,-.021)
        q2=deck(S,tb+side*.021,side)
        q3=deck(S,te,side)
        curbface.grid(np.stack([q0,q1],axis=1),STONE-24,side<0)
        curbface.grid(np.stack([q1,q2],axis=1),STONE-5,side<0)
        curbtop.grid(np.stack([q2,q3],axis=1),STONE,side<0)
        # Joints fins de la bordure égrenés tous les mètres.
        for x in np.arange(.54,L,1.015):
            ss=np.array([x-.0065,x+.0065])
            tt=curb(ss,side)-side*.0025
            edge=np.stack([deck(ss,tt,0,.002),deck(ss,tt,side,-.021),
                       deck(ss,tt+side*.021,side,.002),deck(ss,tt+side*.302,side,.002)],axis=1)
            joints.grid(edge,STONE-43,side<0)

def dilatation():
    collars=mesh('metal','decor')
    for x in [.32,L-.54]:
        for side in [-1,0,1]:
            if side==0:
                a,b=curb(x,-1),curb(x,1)
            elif side>0:
                a,b=curb(x,1)+.022,W/2-.02
            else:
                a,b=-W/2+.02,curb(x,-1)-.022
            for y0,y1,z,color in [(-.29,.29,.003,[130,122,110]),(-.135,.135,.006,[55,52,47]),
                       (-.091,.091,.008,[37,36,35]),(-.163,-.142,.007,[163,155,146]),(.142,.163,.007,[163,155,146])]:
                t=np.linspace(a,b,int((b-a)*3)+1)
                collars.grid(deck(np.array([x+y0,x+y1])[:,None],t,side,z),color)
            # Peigne d'acier. Les faces sont uniquement visuelles.
            for j,u in enumerate(np.arange(a+.02,b-.055,.085)):
                lo,hi=(-.137,.041) if j%2==0 else (-.041,.137)
                collars.grid(deck(np.array([x+lo,x+hi])[:,None],[u,u+.057],side,.011),[138,134,124])

def railings():
    rails=mesh('metal','barrier')
    small=mesh('metal','decor')
    for side in (-1,1):
        t=RAIL[side]
        z=D.height(S,t,side)
        # La lisse haute restitue une hauteur mesurée voisine de 0,90 m.
        along(rails,S,t,z+.072,.169,.071,PALE-8)
        along(rails,S,t,z+.834,.187,.091,PALE)
        along(rails,S,t,z+.892,.246,.042,TOP_RAIL)
        along(small,S,t+.075*side,z+.782,.042,.036,PALE-14)
        # 70 panneaux sur la longueur, 14 intervalles par panneau. Vérification
        # visuelle sur les deux faces (Panoramax Grand Lyon, vues avril 2023).
        n=70*14
        sx=np.linspace(.075,L-.075,n+1)
        heights=D.height(sx,t,side)
        for k,(s,h) in enumerate(zip(sx,heights)):
            if k%14==0:
                rails.box([s,t,h+.432],[.096,.163,.866],PALE)
                small.box([s,t+side*.138,h+.03],[.086,.1,.76],PALE-8)
                small.box([s,t+side*.1,h-.287],[.108,.343,.066],TOP_RAIL)
            else:
                small.box([s,t,h+.45],[.046,.108,.726],PALE)
            if k%14==7:
                small.box([s,t,h+.034],[.053,.118,.074],PALE-10)

def fixtures():
    metal=mesh('metal','decor')
    for x,t in [(58.33,11.31),(108.35,11.325),(155.50,11.30),(158.31,14.18)]:
        # Regards de trottoir, tailles estimées sur les carrés de l'ortho.
        d=.237 if t<13 else .157
        for width,z,c in [(d+.023,.003,[75,69,65]),(d,.005,[115,105,98])]:
            metal.grid(deck(np.array([x-width,x+width])[:,None],[t-width,t+width],1,z),c)
        for u in (-.68,.68):
            metal.grid(deck(np.array([x-.041,x+.041])[:,None],[t+u*d-.009,t+u*d+.009],1,.007),[48,46,43])
    for side in (-1,1):
        for x in [22.65,56.45,87.30,134.15,149.90,166.35,182.55]:
            # Petites ouvertures en pied de bordure. Le côté opposé est estimé par symétrie.
            xs=np.array([x-.085,x+.085])
            tt=curb(xs,side)-side*.003
            panel=np.stack([deck(xs,tt,0,.002),deck(xs,tt,0,.069)],axis=1)
            metal.grid(panel,[47,48,46],side<0)
            plate=np.stack([deck(xs,tt,0,.004),deck(xs,tt-side*.119,0,.004)],axis=1)
            metal.grid(plate,[62,62,60],side>0)
            for sx in np.linspace(x-.079,x+.079,6):
                xs=np.array([sx-.005,sx+.005])
                tt=curb(xs,side)-side*.004
                metal.grid(np.stack([deck(xs,tt,0,.006),deck(xs,tt-side*.114,0,.006)],axis=1),
                           [96,93,88],side>0)

def build():
    road()
    dilatation()
    railings()
    fixtures()

