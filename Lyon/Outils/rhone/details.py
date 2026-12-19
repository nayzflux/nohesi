"""Détails identifiables des berges, positionnés par levé, ortho et contrôle panoramique."""
from parement import *
from altitude import intersect
from inventaire import world

# Blocs relus sur l'ortho Grand Lyon dans les axes de contrôle d'inventaire.py.
# Le dernier terme est le demi-grand axe apparent. Les parties noyées sont restituées.
PEBBLES={
    'est-1':[
        (-.77,47.36,.51),(-.89,57.75,.51),(-.15,58.96,.435),(-1.63,64.54,.425),
        (.01,68.21,.36),(-1.19,69.76,.50),(-.43,71.12,.47),(-2.40,78.52,.535),
        (-.96,79.24,.42),(-1.53,80.62,.35),(-.89,89.15,.47),(.01,90.44,.36),
        (-12.54,93.64,.42),(-12.86,91.4,.51),
    ],
    'est-2':[
        (-5.32,1.42,.42),(-4.22,2.62,.49),(-1.64,6.46,.44),(-4.31,8.14,.41),
        (-3.7,11.83,.34),(-1.67,13.24,.36),(-.6,17.34,.47),(-1.1,22.08,.44),
        (-9.04,21.60,.38),(-5.13,25.43,.41),(-3.62,27.58,.44),(-4.8,29.12,.46),
        (-7.3,33.10,.49),(-3.07,37.26,.46),(-3.59,41.28,.49),(-2.61,43.17,.48),
        (-11.55,3.8,.46),(-10.13,11.55,.46),(-9.45,12.85,.49),(-8.14,18.65,.48),
        (-12.47,23.14,.41),(-9.94,36.16,.41),(-7.12,42.57,.44),(-6.60,45.21,.45),
        (-4.2,47.73,.45),(-2.8,49.46,.47),(-3.7,50.7,.43)
    ]
}
def ground_query(m):
    t=np.concatenate([v[f] for (mat,role),pieces in m.items.items() for v,f,c,uv in pieces if role=='ground'])
    return lambda xy:intersect(t,xy)
def boulders(m,ground):
    rng=np.random.default_rng(69203)
    ps=np.vstack([np.c_[world(k,np.asarray(v)[:,:2]),np.asarray(v)[:,2]] for k,v in PEBBLES.items()])
    # Écarter tout candidat recouvrant la bande asphaltée. Certaines taches claires
    # de l'ortho se trouvent sur le marquage ou au bord des caillebotis.
    path=sh.union_all(np.concatenate([sh.polygons(v[f,:2]) for (mat,role),pieces in m.items.items()
        if mat=='asphalt' for v,f,c,uv in pieces]))
    ps=ps[sh.distance(sh.points(ps[:,:2]),path)>ps[:,2]+.08]
    centers=z3(ps,ground(ps))
    assert np.isfinite(centers).all()
    for c,r in zip(centers,ps[:,2]):
        # Couronne irrégulière plus large à la base. La rugosité vient du matériau pierre.
        sides=12
        angle=2*np.pi*np.arange(sides)/sides+rng.uniform(-.24,.24)
        bearing=rng.uniform(-2.9,2.9)
        major=np.array([np.cos(bearing),np.sin(bearing),0])
        minor=np.cross(Z,major)
        curve=major*np.cos(angle)[:,None]+minor*np.sin(angle)[:,None]*rng.uniform(.68,.95)
        curve*=rng.uniform(.90,1.10,(sides,1))
        lift=rng.uniform(.39,.60)*r/.45
        col=rng.integers(142,182)+np.array([6,1,-7])
        prev=None
        for h,s in [(-.27,.83),(.07,1.),(.35,.957),(.72,.80),(.93,.50),(1.,.12)]:
            v=c+r*curve*s*rng.uniform(.94,1.07,(sides,1))+Z*(h+rng.normal(0,.026,(sides,1)))*lift
            now=np.vstack([v,v[0]])
            if prev is not None:
                m.loft('stone','barrier',prev,now,col*(.78+.22*h),None)
            prev=now
        m.tri('stone','barrier',np.stack([v,np.roll(v,-1,axis=0),np.broadcast_to(v.mean(0),v.shape)],axis=1),col)
    return len(ps)
def lamps(m,ground):
    # Quatre pieds PCRS ELECECL relevés en avril 2023 et positions complémentaires
    # sur les paliers, déduites des ombres de l'ortho et des coupes du LiDAR.
    pcrs=np.array([[13.289,133.83],[30.87,184.9],[40.22,224.49],[52.77,249.42]])
    n=world('est-1',[(19.86,15.79),(19.64,47.24),(18.01,92.69)])
    s=world('est-sud',[(10.42,25.2),(11.3,67.1),(28.26,36.2),(29.98,64.6)])
    park=np.array([[38.47,280.28],[35.96,322.23],[38.47,324.17],[47.88,396.91],[47.79,401.21],[52.35,401.45]])
    xys=np.vstack([pcrs,n,s,park])
    h=ground(xys)
    assert np.isfinite(h).all()
    c=z3(xys,h)
    ex=unit(z3(np.c_[np.ones(len(c)),np.interp(c[:,1],[0.,60.,140.,220.,340.],[-.52,-.45,-.325,-.20,-.09])],0))
    ey=np.cross(Z,ex)
    he=np.r_[np.full(11,5.29),np.full(6,4.14)][:,None]
    metal=[62,61,57]
    boxes(m,c+Z*.046,ex*.177,ey*.184,Z*.076,[94,89,80])
    boxes(m,c+Z*(he*.5-.04),ex*.066,ey*.065,Z*(he*.5+.09),metal)
    boxes(m,c+Z*.708,ex*.088,ey*.088,Z*.707,[65,62,54])
    boxes(m,c+Z*.89+ex*.093,ex*.01,ey*.060,Z*.165,[91,86,76])
    top=c+Z*he
    bars(m,top-Z*.12,top+Z*.17,.084,[64,64,59])
    face=top-Z*.10-ex*.18
    boxes(m,face,ex*.226,ey*.245,Z*.107,[48,47,45])
    boxes(m,face-Z*.104,ex*.190,ey*.219,Z*.009,[200,194,163],'paint')
    for sgn in (-1,1):
        boxes(m,face+ey*sgn*.249,ex*.20,ey*.01,Z*.084,[81,77,68])
    # Corbeilles à lames métalliques à côté de plusieurs mâts visibles sur l'orthophoto.
    ix=[0,1,2,4,5,6,8,9,10]
    xy=(c[ix]+ey[ix]*.46)[:,:2]
    base=z3(xy,ground(xy))
    bars(m,base-Z*.05,base+Z*.86,.235,[52,52,48],sides=10)
    bars(m,base+Z*.825,base+Z*.886,.272,[82,81,75],sides=10)
    bars(m,base+Z*.885,base+Z*.893,.207,[35,35,34],sides=10)
    for a in range(10):
        spoke=np.array([np.cos(a*np.pi/5),np.sin(a*np.pi/5),0])
        bars(m,base+spoke*.23,base+Z*.82+spoke*.252,.018,[76,74,67],sides=5,caps=False)
    return len(c)
def shore_detail(m,paths):
    p=np.vstack([paths[k][0][:-1] for k in ('S','S1','pont','N0','N','NC','N2')])
    s=chain(p)
    cadence=np.arange(3.2,s[-1]-.5,14.55)
    u=unit(sample(p,cadence+.3)-sample(p,cadence-.3))
    v=unit(np.cross(u,Z))
    # Petits organeaux noirs sur le nez de rive, diamètre estimé au panorama.
    c=sample(p,cadence)+v*.18+Z*.018
    boxes(m,c+.01*Z,v*.043,u*.103,Z*.017,[65,62,55])
    r=c[:,None,:]+.09*(u[:,None,:]*np.cos(np.linspace(0,2*np.pi,13))[None,:,None]+
        v[:,None,:]*np.sin(np.linspace(0,2*np.pi,13))[None,:,None])+Z*.037
    bars(m,r[:,:-1].reshape(-1,3),r[:,1:].reshape(-1,3),.015,[61,61,57],sides=6,caps=False)
    # Joints fins de la bordure et dalles du chemin piéton.
    stations=np.arange(1.2,s[-1]-.5,2.2)
    a=sample(p,stations)
    u=unit(sample(p,stations+.1)-sample(p,stations-.1))
    v=unit(np.cross(u,Z))
    c=a+v*.45+Z*.014
    boxes(m,c,v*.445,u*.007,Z*.002,[105,99,91],'stone')
    # Les joints de pierre encadrant le chemin mixte contrastent avec le béton.
    return len(cadence)
def decorate(m,paths):
    ground=ground_query(m)
    return dict(galets=boulders(m,ground),eclairage=lamps(m,ground),organeaux=shore_detail(m,paths))
if __name__=='__main__':
    import assemblage
    m,banks,parts,paths,lakes=assemblage.make()
    print(decorate(m,paths))


