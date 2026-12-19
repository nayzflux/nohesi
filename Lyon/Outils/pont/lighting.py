"""Candélabres métalliques en console et signaux fluviaux du pont."""
import json
import numpy as np
from scipy.interpolate import PchipInterpolator
from geometry import D,mesh,xyz,lathe,pole
from level import CACHE,lift
from structure import BEAMS,STEEL,RIM,DARK
from deck import RAIL

# Axe des fûts issu des retours situés entre 2 et 7,7 m au-dessus des trottoirs.
MASTS={
-1:[(5.876,-16.070),(26.395,-16.086),(46.957,-16.104),(70.448,-16.104),(90.952,-16.087),
    (114.356,-16.109),(134.890,-16.077),(158.394,-16.078),(178.878,-16.061),(199.396,-16.091)],
 1:[(5.906,15.802),(26.394,15.794),(46.970,15.811),(70.401,15.816),(90.930,15.840),
    (114.376,15.829),(134.911,15.832),(158.383,15.820),(178.905,15.815),(199.443,15.794)]}
POLE=np.array([185,191,187])
HOOD=np.array([145,155,150])
ARM=np.array([[.09,7.72],[.29,7.76],[.58,7.81],[.80,7.88],[1.05,8.00],
              [1.32,8.17],[1.60,8.38],[1.87,8.55],[2.12,8.66],[2.35,8.70],[2.58,8.70]])
PROFILE=PchipInterpolator(ARM[:,0],ARM[:,1])

def prism(part,rings,color):
    for i in range(4):part.grid(rings[:,[i,(i+1)%4]],color,True)
    part.quad(*rings[0],color,True)
    part.quad(*rings[-1],color)

def blade(part,s,t,z,side):
    h=np.array([-1.157,-.13,3.98,6.80,8.009])
    w=np.array([.177,.172,.158,.131,.115])*.5
    depth=np.array([.335,.33,.264,.216,.184])*.5
    shell=np.stack([xyz(s+u*w,t+v*depth,z+h) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]],axis=1)
    prism(part,shell,POLE)
    for k in (2,3,4):
        part.box([s,t,z+h[k]],[w[k]*2+.073,depth[k]*2+.08,.047],HOOD)
    part.box([s,t,z+7.61],[.159,.27,.11],HOOD)
    # Deux consoles fixées à l'âme du caisson latéral.
    mount=BEAMS[0][0] if side<0 else BEAMS[2][1]
    part.box([s,mount+side*.019,z-.815],[.438,.069,.921],STEEL-7)
    for dh,depth in [(-.968,.374),(-.302,.115)]:
        part.box([s,(t+mount)*.5,z+dh],[.153,abs(t-mount)+.028,depth],STEEL)
        part.box([s,(t+mount)*.5,z+dh-depth*.5],[.206,abs(t-mount)+.035,.035],STEEL-13)
    # Lame courbe. Le vecteur tangent d'avancement vaut (0,-side,dz/du).
    r=np.linspace(.09,2.58,20)
    depth=.023+.087*np.exp(-1.85*(r-.1))
    w=.021+.023*np.exp(-1.45*r)
    shell=np.stack([xyz(s+u*w,t-side*r,z+PROFILE(r)+side*v*depth)
                    for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]],axis=1)
    prism(part,shell,POLE)
    head=t-side*2.675
    pole(part,s,head,z,[(8.48,.296),(8.542,.304),(8.62,.238),(8.656,.135),(8.689,.055),(8.735,.042)],HOOD,18)
    pole(part,s,head,z,[(8.459,.302),(8.49,.309),(8.518,.306)],DARK,18)
    pole(mesh('glass','decor'),s,head,z,[(8.424,.093),(8.437,.211),(8.462,.271)],(144,147,129),18)
    part.box([s,t-side*2.58,z+8.694],[.07,.26,.062],HOOD)
    return lift(s,head,z+8.424)

def floodlights(part,s,t,z):
    # Petits projecteurs montés dos à dos, visibles depuis les quais.
    part.box([s,t,z+.345],[.948,.152,.128],HOOD)
    for sign in (-1,1):
        u=s+sign*.406
        part.box([u,t,z+.45],[.105,.116,.265],HOOD)
        xs=s+sign*np.array([.23,.32,.49,.79])
        zs=z+np.array([.601,.595,.574,.538])
        lathe(part,xyz(xs,t,zs),[.071,.127,.121,.121],HOOD,10)
        lathe(part,xyz(s+sign*np.array([.792,.819]),t,z+np.array([.538,.534])),.103,DARK,10)

def markers(part,side):
    # A.1 sur la travée de rive gauche, D.1 en losange sur la travée centrale.
    t=RAIL[side]+side*.235
    s=168.55
    h=D.height(s,t,side)
    part.box([s,t,h+.455],[1.436,.072,1.123],HOOD)
    for j in [-1,0,1]:
        part.box([s,t+side*.043,h+.455+j*.352],[1.407,.025,.355],
                 [178,36,39] if j else [218,214,199])
    s=80.69
    h=D.height(s,t,side)
    c=np.sqrt(.5)
    matrix=[[c,0,c],[0,1,0],[-c,0,c]]
    part.box([s,t,h+.436],[.846,.071,.846],DARK,matrix)
    part.box([s,t+side*.044,h+.436],[.79,.026,.79],[229,165,44],matrix)

def build():
    part=mesh('metal','decor')
    lamps=[]
    for side,points in MASTS.items():
        for j,(s,t) in enumerate(points):
            h=float(D.height(s,RAIL[side],side))
            xyz_head=blade(part,s,t,h,side)
            if j in [1,2,3,4,5,6,7,8]:floodlights(part,s,t,h)
            lamps.append(dict(cote='amont' if side>0 else 'aval',source=xyz_head.round(4).tolist(),
                              pied=lift(s,t,h).round(4).tolist()))
        markers(part,side)
    (CACHE/'luminaires.json').write_text(json.dumps(lamps,indent=2),encoding='utf-8')

