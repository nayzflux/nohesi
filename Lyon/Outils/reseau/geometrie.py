"""Axes de circulation IGN en Lambert 93, ordre légal de parcours et vrais nœuds de carrefours."""
from collections import Counter
import gzip, json, os, math, argparse
from hashlib import sha256
import numpy as np
import shapely as sh
from collecte import C,D,atomic,save,domaine,communes,load

# La résolution longitudinale est indépendante de la machine ou du moteur de rendu.
PAS_MAX=6.
CLASSES=('Route à 1 chaussée','Route à 2 chaussées','Type autoroutier','Bretelle','Rond-point','Route empierrée','Chemin')
DIRECTIONS=('Double sens','Sens direct','Sens inverse')
ELIGIBLE=('Libre','A péage')
def inclusion(p):
    if p['etat_de_l_objet']!='En service':return 'hors_service'
    if p['acces_vehicule_leger'] not in ELIGIBLE:return p['acces_vehicule_leger']
    if p['nature'] not in CLASSES or p['sens_de_circulation'] not in DIRECTIONS:return 'hors_réseau_VL'
    return 'inclus'

def altitude_valide(z):
    # Le WFS place notamment -1000 sur les tronçons dépourvus de profil.
    return np.isfinite(z)&(z>100)&(z<800)

def metropole():
    """Conserve les tronçons entiers quand ils rencontrent la limite, sans couper les ponts."""
    index=json.loads((D/'index.json').read_bytes())
    dom=domaine()
    sh.prepare(dom)
    communes_n=len(communes())
    if not 535e6<dom.area<540e6 or communes_n!=58:raise RuntimeError('Emprise inattendue')
    excl=Counter()
    records={}
    seen=set()
    nreturned=0
    for key in index['keys']:
        meta=json.loads((D/(key+'.meta.json')).read_bytes())
        if meta['matched']!=meta['returned']:raise RuntimeError('Dalle incomplète '+key)
        if sha256((D/(key+'.geojson.gz')).read_bytes()).hexdigest()!=meta['sha256']:raise RuntimeError('Archive altérée '+key)
        candidates=[]
        for f in load(key)['features']:
            nreturned+=1
            id_=f['properties']['cleabs']
            if id_ in seen:continue
            seen.add(id_)
            if f['geometry']['type']!='LineString':raise ValueError(id_)
            candidates.append(f)
        if not candidates:continue
        intersect=sh.intersects(dom,[sh.geometry.shape(f['geometry']) for f in candidates])
        for f,ok in zip(candidates,intersect):
            if not ok:continue
            p=f['properties']
            reason=inclusion(p)
            excl[reason]+=1
            if reason!='inclus':continue
            # Le WFS porte un décalage de reprojection inférieur à 5 mm sur les sommets décimétriques.
            xyz=np.array(f['geometry']['coordinates'],dtype='f8')
            if p['sens_de_circulation']=='Sens inverse':xyz=xyz[::-1]
            if np.max(np.abs(xyz[:,:2]-xyz[:,:2].round(1)))>.01:raise ValueError('Résolution différente '+p['cleabs'])
            xyz[:,:2]=xyz[:,:2].round(1)
            if np.any(np.linalg.norm(np.diff(xyz[:,:2],axis=0),axis=1)<.05):raise ValueError('Doublon géométrique '+p['cleabs'])
            records[p['cleabs']]=(p,xyz)
    stats=dict(wfs_records=nreturned,unique=len(seen),intersecting=sum(excl.values()),
             communes=communes_n,area_km2=round(dom.area*1e-6,4),tiles=len(index['keys']),
             categories=dict(excl),polygon_bounds=dom.bounds)
    print(stats,flush=True)
    return [records[k] for k in sorted(records)],stats

def densifier(records):
    """Les points d'origine sont conservés. Une interpolation linéaire en XY n'invente aucune courbe."""
    xyz=np.concatenate([q for p,q in records])
    bounds=np.cumsum([0]+[len(q) for p,q in records])
    starts=bounds[:-1]
    ends=bounds[1:]-1
    ds=np.r_[np.linalg.norm(np.diff(xyz[:,:2],axis=0),axis=1),0.]
    ds[ends]=0
    count=np.maximum(1,np.ceil(ds/PAS_MAX).astype(np.int32))
    cursor=np.cumsum(count)-count
    src=np.repeat(np.arange(len(count),dtype='i4'),count)
    nxt=np.minimum(src+1,len(count)-1)
    delta=np.arange(len(src))-cursor[src]
    t=delta/count[src]
    dense=xyz[src]+(xyz[nxt]-xyz[src])*t[:,None]
    dense[:,:2]=dense[:,:2].round(3)
    zvalid=altitude_valide(xyz[:,2])
    dense[~zvalid[src]|((delta>0)&~zvalid[nxt]),2]=np.nan
    dense_bounds=np.r_[cursor[starts],len(dense)].astype('i4')
    return dense,dense_bounds,delta==0

def noeuds(xy,bounds,base_count=None):
    """Seules les extrémités IGN forment des nœuds. Aucun raccord XY artificiel à un croisement étagé."""
    ends=np.column_stack((bounds[:-1],bounds[1:]-1)).ravel()
    nodes,inv=np.unique(xy[ends],axis=0,return_inverse=True)
    if base_count is not None:
        # Les identifiants des nœuds initiaux restent inchangés après adjonction des liaisons.
        interior_node=np.zeros(len(nodes),bool)
        interior_node[inv[:2*base_count]]=True
        order=np.argsort(~interior_node,kind='stable')
        lookup=np.empty(len(order),dtype='i4')
        lookup[order]=np.arange(len(order),dtype='i4')
        nodes=nodes[order]
        inv=lookup[inv]
    m=np.empty(len(xy),'i4')
    inside=np.ones(len(xy),bool)
    inside[ends]=False
    m[ends]=inv
    m[inside]=np.arange(len(nodes),len(nodes)+inside.sum(),dtype='i4')
    return nodes,m

def preparation(liaisons=False):
    C.mkdir(parents=True,exist_ok=True)
    records,stats=metropole()
    base_count=len(records)
    if liaisons:
        from liaisons import exterieurs
        extra=json.loads((C/'liaisons.json').read_bytes())['roads']
        others=exterieurs({p['cleabs'] for p,x in records})
        for k in sorted(extra):
            p,x=others[k]
            p['liaison_hors_metropole']=True
            records.append((p,x))
        del others
    stats.update(metropolitan_records=base_count,external_records=len(records)-base_count)
    q,bounds,original=densifier(records)
    nodes,m=noeuds(q[:,:2],bounds,base_count)
    ds=np.r_[np.linalg.norm(np.diff(q[:,:2],axis=0),axis=1),0.]
    ends=bounds[1:]-1
    ds[ends]=0.
    if np.count_nonzero(ds==0)!=len(records) or ds.max()>PAS_MAX+.002:raise ValueError('Pas de densification')
    stats.update(vertices=len(q),original_vertices=int(original.sum()),nodes=len(nodes),
                 original_z=int((original&np.isfinite(q[:,2])).sum()),longueur_km=round(float(ds.sum()/1000),3),
                 pas_max_m=PAS_MAX,level_missing_z=int(sum(p['position_par_rapport_au_sol'] not in ('0','Gué ou radier')
                 and not altitude_valide(x[:,2]).all() for p,x in records)))
    print('Géométrie',stats,flush=True)
    attrs=json.dumps([p for p,x in records],ensure_ascii=False,separators=(',',':')).encode()
    atomic(C/'troncons.json.gz',gzip.compress(attrs,compresslevel=3,mtime=0))
    write_npz('axe',xy=q[:,:2],z=q[:,2],original=original,nodes=nodes,m=m,bounds=bounds,ds=ds)
    save(C/'inventaire.json',stats)

def write_npz(key,**values):
    path=C/(key+'.npz')
    tmp=C/(key+'.'+str(os.getpid())+'.npz')
    np.savez(tmp,**values)
    tmp.replace(path)
def axe():
    with np.load(C/'axe.npz',allow_pickle=False) as f:return {k:f[k] for k in f.files}
def proprietes():
    return json.loads(gzip.decompress((C/'troncons.json.gz').read_bytes()))
def liste_lignes(a,origine=False):
    idx=np.repeat(np.arange(len(a['bounds'])-1,dtype='i4'),np.diff(a['bounds']))
    if origine:return sh.linestrings(a['xy'][a['original']],indices=idx[a['original']])
    return sh.linestrings(a['xy'],indices=idx)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--liaisons',action='store_true')
    preparation(parser.parse_args().liaisons)
