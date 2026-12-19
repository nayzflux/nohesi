"""Contrôle du terrain sous les deux rampes du parking LPA à Courmont."""
from grilles import *
import shapely as sh
from quais import altitude
from couches import geometries,selection

def verifier():
    g=PILOTE
    vis=g.mem('Visibility.r8')
    sol=g.mem('relief.r16')
    with np.load(CACHE/'courmont'/'meshes'/'courmont_barrier_concrete.npz') as ds:
        tris=ds['vertices'][ds['faces']]
    traces=[]
    total=0
    for geom,props in geometries(CACHE/'courmont'/'ouvertures.geojson'):
        if not sh.contains(sh.box(*g.emprise),geom):raise ValueError('Rampe hors pilote')
        # La totalité d'une cellule ne peut être retirée par l'interpolation
        # de Visibility que si l'un de ses quatre sommets est marqué.
        j,i=selection(g,geom)
        if not len(j) or np.any(vis[j,i]!=255):raise ValueError('Ouverture incomplète')
        coins=np.unique(np.vstack([np.column_stack([i+x,j+y]) for x in (-1,0,1) for y in (-1,0,1)]),axis=0)
        e,n=g.xy(*coins.T)
        debord=sh.distance(geom,sh.points(e,n))
        if np.max(debord)>.95:raise ValueError('Débordement hors des supports latéraux')
        # Les sommets, les centres et les milieux des trois arêtes donnent des
        # contrôles indépendants des abaques de projection utilisés à la génération.
        a=tris.mean(1)
        keep=sh.intersects_xy(sh.buffer(geom,.08),*a[:,:2].T)
        t=tris[keep]
        total+=len(t)
        if not len(t):raise ValueError('Plan de roulement absent')
        p=np.vstack([t.reshape(-1,3),t.mean(1),((t+np.roll(t,1,axis=1))*.5).reshape(-1,3)])
        d=p[:,2]-np.maximum(*altitude(g,sol,*p[:,:2].T))
        if np.min(d)<.03999:raise ValueError('Terrain obstruant la rampe')
        traces.append(dict(side=props['cote'],triangles=len(t),probes=len(p),min_air_gap_m=round(float(d.min()),5),
            visibility_vertices=len(j),max_possible_visibility_spill_m=round(float(debord.max()),5),
            side_support_m=.95))
    if len(traces)!=2 or total!=len(tris):raise ValueError('Une rampe a changé ou n’a pas été testée')
    ecrire(g.racine/'controle-rampes.json',traces)
    return traces

if __name__=='__main__':print(verifier())
