"""Projection conservative vers le support Landscape de chaque chaussée extérieure."""
from grilles import *
from couches import chevauche

def cellules_recouvertes(g,tri):
    """Associe chaque carré fermé touché par un triangle à une limite de hauteur.
    Critère de recouvrement par axes séparateurs, test valable aussi au voisinage
    des coins. Le calcul borne les deux diagonales sans modifier les chaussées.
    """
    if not len(tri):return
    xy=tri[:,:,:2].copy()
    xy[:,:,0]=(xy[:,:,0]-g.ouest)/g.pas
    xy[:,:,1]=(g.nord-xy[:,:,1])/g.pas
    z=tri[:,:,2]
    low=np.maximum(np.floor(xy.min(axis=1)-1.e-7).astype('int32'),0)
    high=np.minimum(np.floor(xy.max(axis=1)+1.e-7).astype('int32'),[g.largeur-2,g.hauteur-2])
    lengths=np.maximum(high-low+1,0)
    counts=lengths[:,0]*lengths[:,1]
    positions=np.cumsum(counts)
    total=positions[-1]
    if total==0:return
    if total>220000 and len(tri)>1:
        for branch in np.array_split(tri,2):yield from cellules_recouvertes(g,branch)
        return
    q=np.repeat(np.arange(len(tri)),counts)
    c=np.arange(total)+counts[q]-positions[q]
    i=low[q,0]+c%lengths[q,0]
    j=low[q,1]+c//lengths[q,0]
    center=np.stack([i,j],axis=1)+.5
    edges=np.roll(xy,-1,axis=1)-xy
    det=edges[:,0,0]*edges[:,1,1]-edges[:,0,1]*edges[:,1,0]
    valid=np.abs(det[q])>1.e-10
    sign=np.sign(det[q])
    for k in range(3):
        vec=edges[q,k]
        off=center-xy[q,k]
        projected=sign*(vec[:,0]*off[:,1]-vec[:,1]*off[:,0])
        radius=.5*(np.abs(vec[:,0])+np.abs(vec[:,1]))
        valid&=projected>=-radius-1.e-7
    if not valid.any():return
    q=q[valid]
    i=i[valid].astype('int32')
    j=j[valid].astype('int32')
    v=center[valid]-xy[q,0]
    a,b=edges[:,0],xy[:,2]-xy[:,0]
    delta_a=z[:,1]-z[:,0]
    delta_b=z[:,2]-z[:,0]
    det=np.where(np.abs(det)>1.e-10,det,1.)
    sx=((delta_a*b[:,1]-delta_b*a[:,1])/det)[q]
    sy=((delta_b*a[:,0]-delta_a*b[:,0])/det)[q]
    # Min du plan sur le carré, borné par le min de la face.
    h=z[q,0]+v[:,0]*sx+v[:,1]*sy-.5*(np.abs(sx)+np.abs(sy))
    h=np.maximum(h,z.min(1)[q])
    yield i,j,h

def nues(g,regional=True):
    for dossier,noms in [('voirie',['chaussees','trottoirs','tremies','marches-hotel-dieu']),
                         ('courmont',['courmont_barrier_concrete']),('rhone',None)]:
        path=CACHE/dossier/'meshes'
        paths=[path/(k+'.npz') for k in noms] if noms else sorted(path.glob('*_ground.npz'))
        for fichier in paths:
            with np.load(fichier,allow_pickle=False) as ds:
                tri=ds['vertices'][ds['faces']]
                n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
                # Une contremarche ou mur vertical n'est pas un plan de roulement.
                yield fichier.name,tri[np.abs(n[:,2])>1.e-10*g.pas*g.pas]
    if regional:
        for dalle in lire(CACHE/'axes'/'index.json')['tiles']:
            if not chevauche(g,dalle['bbox']):continue
            # Les faces sont sérialisées par niveau croissant (Outils/axes/generer.py).
            # Les tunnels profonds et les tabliers ne recouvrent jamais le terrain.
            levels=dalle['levels']
            for record in dalle['files']:
                k=record['file']
                if not k.endswith('_road.npz'):continue
                mat=k.rsplit('_',2)[-2]
                counts={int(i):int(row['materials'].get(mat,0)) for i,row in levels.items()}
                target=counts.get(0,0)
                if not target:continue
                start=sum(n for i,n in counts.items() if i<0)
                with np.load(CACHE/'axes'/'meshes'/k,allow_pickle=False) as ds:
                    v=ds['vertices']
                    f=ds['faces']
                    if len(f)!=sum(counts.values()):
                        raise ValueError(f'Index de niveaux désynchronisé pour {k}')
                    yield k,v[f[start:start+target]]

def projeter(g,h,sol,trace,regional=True,verifier=False):
    support=np.full(g.forme,65535,'<u2')
    mesures=0
    pieces=0
    for fichier,triangles in nues(g,regional=regional):
        pieces+=1
        for a in range(0,len(triangles),4096):
            for i,j,z in cellules_recouvertes(g,triangles[a:a+4096]):
                # Garde de 4 cm quelle que soit la diagonale.
                plafond=np.floor(100*(z-.04-REFERENCE_Z)+32768)
                if not np.all((plafond>=0)&(plafond<65535)):raise ValueError(f'Projection hors plage {fichier}')
                plafond=plafond.astype('<u2')
                for dx,dy in [(0,0),(1,0),(0,1),(1,1)]:
                    np.minimum.at(support,(j+dy,i+dx),plafond)
                mesures+=len(i)
    corrections,impacts,ecart=0,0,0
    for a in range(0,g.hauteur,200):
        b=a+200
        t=support[a:b]
        delta=h[a:b].astype('int32')-t.astype('int32')
        corrections+=int((delta>0).sum())
        ecart=max(ecart,int(delta.max()))
        impacts+=int((t!=65535).sum())
        if not verifier:
            np.minimum(h[a:b],t,out=h[a:b])
            trace[a:b][t!=65535]|=32
            sol[a:b][t!=65535]=0
    if verifier and corrections:raise ValueError(f'{corrections} coins au-dessus des sols, max {ecart} cm')
    return dict(blocks=pieces,triangle_quad_overlaps=mesures,vertices=impacts,
                lowered_vertices=corrections,lowering_max_cm=ecart,includes_regional_roads=regional)
