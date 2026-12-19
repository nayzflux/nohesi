"""Raccords réels hors limites administratives. Aucune arête rectiligne synthétique."""
import json
from collections import Counter
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components,dijkstra
from collecte import C,D,load,save
from geometrie import axe,proprietes,inclusion

def exterieurs(exclude):
    keys=json.loads((D/'index.json').read_bytes())['keys']
    if (D/'index_liaisons.json').exists():keys+=json.loads((D/'index_liaisons.json').read_bytes())['keys']
    roads={}
    for key in keys:
        for f in load(key)['features']:
            p=f['properties']
            k=p['cleabs']
            if k in exclude or k in roads:continue
            if inclusion(p)!='inclus' or p['prive'] or p['nature'] in ('Chemin','Route empierrée'):continue
            q=np.array(f['geometry']['coordinates'],dtype='f8')
            if p['sens_de_circulation']=='Sens inverse':q=q[::-1]
            q[:,:2]=q[:,:2].round(1)
            roads[k]=(p,q)
    return roads

def cout(p,ds):
    if p['nature']=='Type autoroutier':return ds
    if p['nature']=='Bretelle':return 1.15*ds
    return (1.+.22*int(p['importance']))*ds

def calcul():
    a=axe()
    props=proprietes()
    count=sum(1 for p in props if not p.get('liaison_hors_metropole'))
    props=props[:count]
    xy=a['nodes']
    b,m=a['bounds'],a['m']
    u,v=m[b[:count]],m[b[1:count+1]-1]
    ds=np.add.reduceat(a['ds'],b[:-1])[:count]
    size=int(max(u.max(),v.max()))+1
    nodes={tuple(x):i for i,x in enumerate(xy[:size])}
    arcs={}
    def add(i,j,r,c):
        if (i,j) not in arcs or arcs[i,j][0]>c:arcs[i,j]=(float(c),r)
    for i,p in enumerate(props):
        add(int(u[i]),int(v[i]),None,ds[i])
        if p['sens_de_circulation']=='Double sens':add(int(v[i]),int(u[i]),None,ds[i])
    def graph():
        row,col=np.array(list(arcs),dtype='i4').T
        return csr_matrix(([e[0] for e in arcs.values()],(row,col)),shape=(len(nodes),len(nodes)))
    base=graph()
    nc,weak=connected_components(base,connection='weak')
    _,strong=connected_components(base,connection='strong')
    core=np.flatnonzero(strong==np.argmax(np.bincount(strong)))
    local_main=weak[core[0]]
    external=exterieurs({p['cleabs'] for p in props})
    for key,(p,q) in sorted(external.items()):
        x=tuple(q[0,:2]);y=tuple(q[-1,:2])
        i=nodes.setdefault(x,len(nodes))
        j=nodes.setdefault(y,len(nodes))
        d=float(np.linalg.norm(np.diff(q[:,:2],axis=0),axis=1).sum())
        c=cout(p,d)
        add(i,j,key,c)
        if p['sens_de_circulation']=='Double sens':add(j,i,key,c)
    print('Candidates',len(external),'Composantes avant raccord',nc,flush=True)
    full=graph()
    result=[]
    chosen=set()
    # Recherche dans les deux sens, y compris les échangeurs à bretelles unidirectionnelles.
    for direction,G in [('aller',full),('retour',full.T.tocsr())]:
        dist,pred,_=dijkstra(G,directed=True,indices=core,min_only=True,return_predecessors=True)
        for ic in range(nc):
            if ic==local_main:continue
            ids=np.flatnonzero(weak[u]==ic)
            lengths=ds[ids].sum()
            if not any(props[i]['nature'] not in ('Chemin','Route empierrée') for i in ids):continue
            lane=np.flatnonzero(weak==ic)
            motorway=any(props[i]['nature'] in ('Type autoroutier','Bretelle') for i in ids)
            cap=30000. if motorway or lengths>30000. else (4000. if lengths>=300. else 1200.)
            # Les voies des plus grands ensembles peuvent aussi être raccordées par une autoroute plus rapide.
            node=int(lane[np.argmin(dist[lane])])
            if not np.isfinite(dist[node]) or dist[node]>cap:
                if lengths>2500.:print('Composante hors portée',ic,direction,round(float(lengths),1),xy[node],flush=True)
                continue
            initial=node
            links=[]
            while pred[node]>=0:
                prev=int(pred[node])
                _,key=arcs[prev,node] if direction=='aller' else arcs[node,prev]
                if key:links.append(key)
                node=prev
            if direction=='aller':links.reverse()
            if links:
                chosen.update(links)
                result.append(dict(component=int(ic),direction=direction,internal_km=round(float(lengths)/1000,3),
                                   cost=round(float(dist[initial]),2),roads=links))
    lengths={k:float(np.linalg.norm(np.diff(external[k][1][:,:2],axis=0),axis=1).sum()) for k in chosen}
    print('Axes à rattacher',len(chosen),'km',round(sum(lengths.values())/1000.,3),flush=True)
    print(Counter(external[k][0]['insee_commune_gauche'] for k in chosen).most_common(10),flush=True)
    save(C/'liaisons.json',dict(roads=sorted(chosen),total_m=round(sum(lengths.values()),3),proof=result))
if __name__=='__main__':calcul()

