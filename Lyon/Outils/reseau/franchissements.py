"""Ajustement local des franchissements. Respect des niveaux IGN aux croisements d'axes."""
import json,os
import numpy as np
from scipy import sparse as sp
from scipy.sparse.csgraph import dijkstra
import osqp
from collecte import C,save
from geometrie import axe,proprietes,write_npz
from profils import courbes,lignes

def cibles(rows):
    # Le gabarit indiqué sur l'axe inférieur prime. En l'absence de mesure, le quantile 10 %
    # des séparations cohérentes entre axes de cette extraction donne un a priori conservateur.
    samples=[r['delta'] for r in rows if r['top']['level']!=r['bottom']['level'] and 3.8<r['delta']<9.]
    estimate=round(float(np.percentile(samples,10)),2)
    result=[]
    for r in rows:
        height=r['bottom']['height']
        # La réserve de 45 cm modélise le tablier entre l'axe roulant et le gabarit.
        if height and 1.5<=height<=5.4:result.append(height+.45)
        else:result.append(estimate)
    return np.array(result),estimate

def appui(a,rows,side,n):
    j=np.array([r[side]['k'] for r in rows])
    t=np.array([r[side]['u'] for r in rows])
    return lignes((a['m'][j],a['m'][j+1]),(1.-t,t),n)
def ajuster():
    rows=json.loads((C/'appuis.json').read_bytes())
    a=axe()
    props=proprietes()
    with np.load(C/'profils-v2.npz') as data:
        raw=data['z'];src=data['src'];delta=data['delta'];obs=data['obs']
    m=a['m']
    n=int(m.max())+1
    xyz=np.empty(n)
    xyz[m]=raw
    target,estimate=cibles(rows)
    top=appui(a,rows,'top',n)
    low=appui(a,rows,'bottom',n)
    diff=top-low
    gap=diff@xyz
    if np.max(abs(gap-np.array([r['delta'] for r in rows])))>.001:raise ValueError('Recalculer les appuis')
    issue=gap<target-.0001
    print(len(rows),'croisements dont',int(issue.sum()),'à ajuster, estimation de séparation',estimate,'m',flush=True)
    seed=diff[issue].indices
    k=np.flatnonzero(a['ds']>0)
    ds=a['ds'][k]
    u,v=m[k],m[k+1]
    # Les observations au-delà de 220 m de distance routière restent fixes.
    graph=sp.csr_matrix((ds,(u,v)),shape=(n,n))
    distance=dijkstra(graph,directed=False,indices=np.unique(seed),min_only=True,limit=220.)
    active=np.isfinite(distance)
    local=np.flatnonzero(active)
    size=len(local)
    lookup=np.full(n,size,'i4')
    lookup[local]=np.arange(size,dtype='i4')
    focus=active[u]|active[v]
    k,ds,u,v=[x[focus] for x in (k,ds,u,v)]
    G=lignes((lookup[u],lookup[v]),(-1./ds,1./ds),size+1)[:,:size]
    current=(xyz[v]-xyz[u])/ds
    _,limit=courbes(props)
    owner=np.searchsorted(a['bounds'],k,side='right')-1
    toler=limit[owner]
    # Pénaliser aussi la variation de pente pour éviter les pointes aux raccords de tablier.
    consecutive=np.flatnonzero(np.diff(k)==1)
    K=G[consecutive+1]-G[consecutive]
    weights=np.array([0.,1.,.72,.27,.12,18.,25.,28.,.88,16.])[src]
    anchor=np.bincount(m,weights=weights)[local]
    factor=1.+np.square(distance[local]/145.)
    smooth=K.T@sp.diags(3200./np.maximum(1.,ds[consecutive]))@K
    P=sp.diags(anchor*factor)+G.T@sp.diags(180.*ds)@G+smooth
    q=np.zeros(size)
    # Repères PCRS indépendants utilisés seulement avec deux bordures opposées et cohérentes.
    n_pcrs=0
    for side,M in [('top',top),('bottom',low)]:
        ids=[i for i,r in enumerate(rows) if r[side]['pcrs'] and issue[i]]
        if not ids:continue
        L=M[ids][:,local]
        zref=np.array([rows[i][side]['pcrs']['z'] for i in ids])
        offset=zref-M[ids]@xyz
        P=P+8.*(L.T@L)
        q-=8.*(L.T@offset)
        n_pcrs+=len(ids)
    D=diff[:,local].tocsr()
    relevant=np.flatnonzero(np.diff(D.indptr))
    D=D[relevant]
    needed=target[relevant]-gap[relevant]
    # Les observations externes restent fixes, les différences de niveau ne sont imposées
    # qu'aux croisements avérés, jamais aux extrémités en relation topologique.
    A=sp.vstack((G,D),format='csc')
    lb=np.r_[-toler-current,needed]
    ub=np.r_[toler-current,np.full(len(needed),np.inf)]
    print(size,'sommets à portée de correction,',len(relevant),'croisements contraints et',n_pcrs,'couples PCRS',flush=True)
    model=osqp.OSQP()
    model.setup(P=sp.triu(P,format='csc'),q=q,A=A,l=lb,u=ub,verbose=False,eps_abs=1e-5,eps_rel=1e-6,
                polishing=True,max_iter=15000,adaptive_rho=True)
    result=model.solve(raise_error=False)
    print(result.info.status,result.info.iter,flush=True)
    if result.info.status_val not in (1,2):raise RuntimeError('Ajustement des niveaux à réexaminer')
    dz=result.x
    if not np.all(np.isfinite(dz)):raise ValueError('Solution non finie')
    if np.max(abs(G@dz+current)-toler)>.00025:raise ValueError('Pente finale')
    correction=np.zeros(n)
    correction[local]=dz
    final=xyz+correction
    observed=diff@final
    if np.any(observed<target-.002):raise ValueError('Franchissement incohérent')
    for r,d,new in zip(rows,target,observed):
        r.update(separation_min_m=round(float(d),3),separation_finale_m=round(float(new),3))
    stats=dict(axes_croises=len(rows),corrections=int(issue.sum()),pcrs=n_pcrs,echantillon_p10_m=estimate,
               separation_min_m=round(float(observed.min()),3),sommets_deplaces_plus_10cm=int((abs(dz)>.1).sum()),
               mouvement_max_m=round(float(abs(dz).max()),3))
    print(stats,flush=True)
    save(C/'franchissements.json',rows)
    save(C/'statistiques-franchissements.json',stats)
    write_npz('profils-finaux',z=final[m],obs=obs,src=src,delta=delta,franchissement=correction[m])

if __name__=='__main__':ajuster()

