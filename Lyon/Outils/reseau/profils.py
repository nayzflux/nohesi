"""Longitudinal des routes. Appuis communs en Z, profils par niveau et filtrage des ruptures."""
import argparse, json, time, gc
from hashlib import sha256
import numpy as np
from scipy.sparse import csr_matrix,coo_matrix,diags
from scipy.sparse.linalg import spsolve,splu
from scipy.sparse.csgraph import connected_components
import rasterio
from collecte import BASE,C,save
from geometrie import axe,proprietes,write_npz,altitude_valide
from rapprocher import appariements
from echantillons import mnt
from perrache import appuyer

ORIGINES={1:'MNT Grand Lyon',2:'RGE ALTI IGN',3:'BD TOPO IGN avec raccord aux portails',
          4:'Interpolation depuis les portails',5:'LiDAR pilote',6:'Tablier du pilote',7:'Trémie du pilote',
          8:'Perrache interpolation FPC',9:'Perrache repère FPC'}
PILOTE=BASE/'Cache'/'releves'
def niveaux(props):
    return np.array([int(p['position_par_rapport_au_sol']) if p['position_par_rapport_au_sol']!='Gué ou radier'
                     else 0 for p in props],dtype='i1')

def lire_pilote(a,level,owner,props,pvo,z,src):
    # Le sol sous un pont et le tablier ne sont pas interchangeables. Les deux rasters sont indépendants.
    names=['sol','sol_naturel','qualite','tremies']
    paths=[PILOTE/(n+'.tif') for n in names]
    if not all(path.exists() for path in paths):
        raise FileNotFoundError('Rasters du pilote absents. Utiliser --sans-pilote pour une version MNT + IGN autonome.')
    with rasterio.open(paths[0]) as f:
        left,bottom,right,top=f.bounds
    x,y=a['xy'].T
    ids=np.flatnonzero((x>left+.5)&(x<right-.5)&(y>bottom+.5)&(y<top-.5))
    info={}
    raster={}
    for name,path in zip(names,paths):
        info[name]=sha256(path.read_bytes()).hexdigest()
        with rasterio.open(path) as f:
            if f.crs.to_epsg()!=2154:raise ValueError(path)
            if name=='qualite':
                c,r=(~f.transform)*a['xy'][ids].T
                raster[name]=f.read(1)[r.astype('i4'),c.astype('i4')]
            else:raster[name]=mnt(f,a['xy'][ids])
    q=raster['qualite']
    upper=raster['sol']
    lower=raster['tremies']
    natural=raster['sol_naturel']
    low_route=np.array([(pvo[i] or {}).get('code') in ('T34698','T45257','T45260','T4673','T4674') or
                     any(x in (props[i].get('nom_voie_ban_gauche') or '') for x in ('Gailleton','Quai Jules Courmont'))
                     for i in owner[ids]])|(level[ids]<0)
    # Couloir sous l'ouvrage, puis les zones de transition avant et après le profil couplé.
    deck=(q>=6)&~low_route&(level[ids]>=0)
    low=low_route&altitude_valide(lower)
    ground=(level[ids]==0)&((q<=3)|low_route)
    at_portal=(level[ids]>0)&(q<=2)&(abs(upper-a['z'][ids])<5.)
    for valid,obs,s in ((ground|at_portal,natural,5),(deck,upper,6),(low,lower,7)):
        k=valid&altitude_valide(obs)
        z[ids[k]]=obs[k]
        src[ids[k]]=s
    return info

def laplacien_ouvrage(m,ds,z,src,level,ign):
    """Minimise l'intégrale des pentes au carré sur les ouvrages, avec les cotes des approches fixes.
    Le MNT n'est jamais utilisé sous un pont comme mesure du tablier, ni au-dessus d'un tunnel.
    """
    structure=level!=0
    edge=np.flatnonzero(structure&(ds>0))
    u,v=m[edge],m[edge+1]
    ids,compressed=np.unique(np.r_[u,v],return_inverse=True)
    u,v=np.split(compressed,2)
    w=1/ds[edge]
    L=coo_matrix((np.r_[w,w,-w,-w],(np.r_[u,v,u,v],np.r_[u,v,v,u])),shape=(len(ids),len(ids))).tocsr()
    observed=~structure|(src>=5)
    total=np.bincount(m,weights=observed)[ids]
    avg=np.bincount(m,weights=z*observed)[ids]/np.maximum(total,1.)
    # Quelques ponts relient uniquement des accès privés exclus du graphe VL.
    # Dans ces cas, seules les cotes IGN du pont fournissent un appui.
    _,component=connected_components(L,directed=False)
    isolated=np.bincount(component,weights=total)[component]==0
    known=np.isfinite(ign)
    nign=np.bincount(m,weights=known)[ids]
    valid=isolated&(nign>0)
    avg[valid]=np.bincount(m,weights=np.nan_to_num(ign))[ids[valid]]/nign[valid]
    total[valid]=nign[valid]
    unknown=total==0
    if np.any(unknown):
        avg[unknown]=spsolve(L[unknown,:][:,unknown].tocsc(),-(L@avg)[unknown])
    if not np.all(altitude_valide(avg)):raise RuntimeError('Ouvrage isolé sans cote aux portails')
    return avg[np.searchsorted(ids,m[structure])]

def observations(a,props,pvo,owner,level,pilote):
    with np.load(C/'sol.npz') as data:z=data['z'].copy()
    src=np.ones(len(z),dtype='i1')
    with np.load(C/'bordures.npz') as data:
        if not np.array_equal(data['indices'],np.flatnonzero(~np.isfinite(z))):raise ValueError('Recalculer bordures.py')
        z[data['indices']]=data['z']
        src[data['indices']]=2
    if not altitude_valide(z).all():raise ValueError('MNT incomplet')
    meta=lire_pilote(a,level,owner,props,pvo,z,src) if pilote else {}
    ll=level!=0
    ref=laplacien_ouvrage(a['m'],a['ds'],z,src,level,a['z'])
    original=a['z'][ll]
    complete=np.array([p['precision_altimetrique']<999 for p in props])[owner[ll]]
    # Certains Z absents sont remplacés ponctuellement par la surface de la colline, jusqu'à 88 m au-dessus.
    # Un tunnel peut traverser le relief loin de la corde joignant ses deux portails.
    # Si l'IGN est bien du côté attendu du sol, son profil a priorité sur cette simple corde.
    signed=np.sign(level[ll])*(original-z[ll])
    consistent=(signed>=-.60)&(abs(original-ref)<35.)
    reliable=complete&np.isfinite(original)&(consistent|(abs(original-ref)<3.5))
    new=np.where(reliable,.985*original+.015*ref,ref)
    low_confidence=src[ll]<5
    k=np.flatnonzero(ll)[low_confidence]
    z[k]=new[low_confidence]
    src[k]=np.where(reliable[low_confidence],3,4)
    appuyer(a,props,z,src)
    if not altitude_valide(z).all():raise RuntimeError('Altitude invalide')
    return z,src,meta

def lignes(points,weights,size):
    n=len(points[0])
    indices=np.column_stack(points).astype('i4',copy=False).ravel()
    values=np.column_stack(weights).astype('f8',copy=False).ravel()
    return csr_matrix((values,indices,np.arange(0,len(indices)+1,len(points),dtype='i4')),shape=(n,size))

def profils_matrice(a,owner,regularity):
    m=a['m']
    n=int(m.max())+1
    ds=a['ds']
    e=np.flatnonzero(ds>0)
    u,v=m[e],m[e+1]
    # Premier terme faible pour stabiliser les interpolations dans les longues sections sans cote.
    w=np.sqrt(.22/ds[e])
    G=lignes((u,v),(-w,w),n)
    H=G.T@G
    del G,w
    # Second terme sur la variation de pente en m/m. Le pas variable de la source est conservé.
    interior=e[ds[e-1]>0]
    prev=interior-1
    left=m[prev]
    right=m[interior+1]
    center=m[interior]
    d0=ds[prev];d1=ds[interior]
    smooth=regularity[owner[interior]]
    # Un point qui ne fait que scinder un tronçon ne doit pas introduire une cassure.
    b=a['bounds']
    ends=np.r_[b[:-1],b[1:]-1]
    pole=np.r_[b[:-1]+1,b[1:]-2]
    base=np.minimum(ends,pole)
    nid=m[ends]
    deg=np.bincount(nid)
    pair=np.flatnonzero(deg[nid]==2)
    i,j=pair[np.argsort(nid[pair],kind='stable')].reshape(-1,2).T
    left=np.r_[left,m[pole[i]]]
    right=np.r_[right,m[pole[j]]]
    center=np.r_[center,nid[i]]
    d0=np.r_[d0,ds[base[i]]]
    d1=np.r_[d1,ds[base[j]]]
    smooth=np.r_[smooth,np.maximum(regularity[owner[base[i]]],regularity[owner[base[j]]])]
    factor=np.sqrt(smooth/np.maximum((d0+d1)/2.,1.))
    a0=factor/d0
    a1=factor/d1
    K=lignes((left,center,right),(a0,-a0-a1,a1),n)
    H=H+K.T@K
    return H.tocsc(),u,v,e

def adoucir(H,obs,src,a):
    # Ajustement robuste avec des variables communes pour les carrefours, y compris les boucles.
    n=H.shape[0]
    m=a['m']
    target=obs-200.
    weights=np.array([0.,1.,.55,.18,.042,4.,7.,6.,1.5,9.])[src]
    measure=np.maximum(.35,np.minimum(1.,(a['ds']+np.roll(a['ds'],1))/8.))
    weights*=measure
    w=weights
    for run in range(2):
        diag=np.bincount(m,weights=w,minlength=n)
        rhs=np.bincount(m,weights=w*target,minlength=n)
        print('Résolution',run+1,n,'cotes,',H.nnz,'coefficients',flush=True)
        # SPD par appui physique dans chaque composante. Empêcher les pivots dispendieux de SuperLU.
        matrix=H+diags(diag,format='csc')
        solution=splu(matrix,permc_spec='COLAMD',diag_pivot_thresh=0.,
                      options={'SymmetricMode':True}).solve(rhs)
        resid=np.max(abs(matrix@solution-rhs))
        if resid>1e-4:raise RuntimeError('Résidu algébrique '+str(resid))
        if not np.all(np.isfinite(solution)):raise ValueError('Profils sans appui')
        # Réduction de la confiance des observations isolées plutôt que propagation aux points voisins.
        err=abs(solution[m]-target)
        w=weights*np.maximum(.025,np.minimum(1.,.24/np.maximum(err,1e-6)))
        print('Résidus absolus m',np.percentile(err,[50,90,95,99,99.9,100]),flush=True)
    return solution+200.

def enveloppe(z,u,v,g):
    """Enveloppe min-plus sur le graphe non orienté. Aucun lien n'est créé entre routes superposées."""
    # Chaque propagation abaisse la borne supérieure d'un sommet.
    def passe(x):
        for run in range(512):
            diff=x[v]-x[u]
            higher=diff>g+1e-8
            lower=diff<-g-1e-8
            if not (higher.any() or lower.any()):return x
            np.minimum.at(x,v[higher],x[u[higher]]+g[higher])
            np.minimum.at(x,u[lower],x[v[lower]]+g[lower])
        raise RuntimeError('Convergence du profil vertical')
    return (passe(z.copy())-passe(-z))*.5

def courbes(props):
    reg=[]; limits=[]
    for p in props:
        kind=p['nature']
        if kind=='Type autoroutier':r,s=1850.,.095
        elif kind=='Bretelle':r,s=680.,.133
        elif p['position_par_rapport_au_sol'] not in ('0','Gué ou radier'):r,s=1150.,.135
        elif kind in ('Chemin','Route empierrée'):r,s=95.,.35
        elif p['importance'] in ('1','2','3'):r,s=590.,.165
        else:r,s=260.,.225
        reg.append(r);limits.append(s)
    return np.array(reg),np.array(limits)

def construire(pilote=True):
    start=time.monotonic()
    a=axe()
    props=proprietes()
    pvo=appariements() if pilote else []
    b=a['bounds']
    owner=np.repeat(np.arange(len(props),dtype='i4'),np.diff(b))
    level=niveaux(props)[owner]
    z,src,meta=observations(a,props,pvo,owner,level,pilote)
    regularity,limits=courbes(props)
    stats=dict(origine={label:int((src==n).sum()) for n,label in ORIGINES.items()},pilote_sha256=meta)
    print(stats['origine'],flush=True)
    del props,pvo,level
    gc.collect()
    H,u,v,e=profils_matrice(a,owner,regularity)
    raw=adoucir(H,z,src,a)
    del H
    grade=limits[owner[e]]*a['ds'][e]
    result=enveloppe(raw,u,v,grade)
    if np.any(abs(result[v]-result[u])>grade+1e-6):raise RuntimeError('Pente excessive')
    m=a['m']
    q=result[m]
    dz=abs(q-z)
    slopes=abs(result[v]-result[u])/a['ds'][e]
    stats.update(altered_vertices=int((abs(result-raw)>.001).sum()),range_m=[float(q.min()),float(q.max())],
                 max_grade=float(slopes.max()),pente_p99=float(np.percentile(slopes,99)),
                 erreur_absolue_m={name:[round(float(x),4) for x in np.percentile(dz[src==s],[50,95,99,100])]
                                 for s,name in ORIGINES.items() if (src==s).any()})
    print('Profil',stats,round(time.monotonic()-start,1),'s',flush=True)
    write_npz('profils-v2',z=q,obs=z,src=src,delta=q-raw[m])
    save(C/'statistiques-profils-v2.json',stats)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sans-pilote',action='store_true')
    construire(not parser.parse_args().sans_pilote)
