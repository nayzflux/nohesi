"""Vérification indépendante par sondages le long des axes d'origine.

Les échantillons sont pris aux milieux des segments et pondérés par leur
longueur planimétrique. Cherche les faces roulables couvrant la verticale,
toutes couches distinguées par leur altitude et sans interpolation entre
un tablier et une voie en dessous.
"""
from __future__ import annotations
from maillage import *
from controler import load_tile
import argparse
import time


def segments(src):
    roads=json.loads(src.read_bytes())['roads']
    rows=[]
    for i,r in enumerate(roads):
        p=np.asarray(r['points'],float)
        a,b=p[:-1],p[1:]
        ds=np.linalg.norm(b[:,:2]-a[:,:2],axis=1)
        rows.append(np.column_stack([.5*(a+b),ds,np.full(len(a),i)]))
    samples=np.vstack(rows)
    info=[(r['id'],r['name'],r['level'],r['kind'],r.get('main',True)) for r in roads]
    good=samples[:,3]>.0001
    return samples[good],info


def pilot():
    data=[]
    for sub in ('voirie','pont'):
        for src in (ROOT/'Cache'/sub/'meshes').glob('*.npz'):
            with np.load(src,allow_pickle=False) as rec:
                if str(rec['role'])=='road':
                    data.append(rec['vertices'][rec['faces']])
    if not data:
        return np.empty((0,3,3))
    return np.vstack(data)


def probe(q,facets):
    match=np.full(len(q),np.inf)
    grade=np.full(len(q),np.nan)
    if not len(facets):
        return match,grade
    # Une tolérance de 0,7 mm couvre l'arrondi au millimètre des booléens XY.
    faces=sh.polygons(facets[:,:,:2])
    ix,j=sh.STRtree(faces).query(sh.points(q[:,:2]),predicate='dwithin',distance=.0007)
    if not len(ix):
        return match,grade
    support=facets[j]
    normal=np.cross(support[:,1]-support[:,0],support[:,2]-support[:,0])
    valid=np.abs(normal[:,2])>1e-8
    normal=normal[valid]
    ix,support=ix[valid],support[valid]
    delta=q[ix,:3]-support[:,0]
    dist=np.einsum('ij,ij->i',normal,delta)/normal[:,2]
    first=np.lexsort((np.abs(dist),ix))
    use=first[np.r_[True,np.diff(ix[first])!=0]]
    match[ix[use]]=dist[use]
    grade[ix[use]]=np.linalg.norm(normal[use,:2],axis=1)/np.abs(normal[use,2])
    return match,grade


def summary(p,err,grade):
    dist=p[:,3]
    good=np.isfinite(err)
    q=np.abs(err[good])
    s=dist[good]
    ordered=np.argsort(q)
    cum=s[ordered].cumsum()
    quantiles=np.interp(np.array([.50,.90,.95,.99,.999])*s.sum(),cum,q[ordered]) if len(q) else np.zeros(5)
    return dict(samples=len(p),distance_km=round(float(dist.sum()/1000),4),
                missing_m=round(float(dist[~good].sum()),3),
                covered_pct=round(float(100*s.sum()/max(1.,dist.sum())),5),
                dz_quantiles_m=[round(float(t),4) for t in quantiles],
                above_25cm_m=round(float(s[q>.25].sum()),2),above_50cm_m=round(float(s[q>.5].sum()),2),
                above_1m_m=round(float(s[q>1.].sum()),2),
                grade_over_20m=round(float(dist[grade>.20].sum()),2),
                grade_over_40m=round(float(dist[grade>.40].sum()),2))


def verify(folder):
    start=time.monotonic()
    index=json.loads((folder/'index.json').read_bytes())
    rows={t['id']:t for t in index['tiles']}
    p,info=segments(ROOT/'Cache/reseau/reseau.json')
    b=pilot()
    cells=np.floor(p[:,:2]/TILE).astype(int)
    key=cells[:,0]*100000+cells[:,1]
    order=np.argsort(key,kind='stable')
    groups=np.split(order,np.flatnonzero(np.diff(key[order]))+1)
    missing=[]
    delta,grade=np.full(len(p),np.inf),np.full(len(p),np.nan)
    for i,ids in enumerate(groups,1):
        x,y=cells[ids[0]]*TILE
        parent=f'E{x}_N{y}'
        if parent not in rows:
            missing.append(parent)
            continue
        v,f=load_tile(folder,rows[parent])
        surfaces=v[f]
        if abs(x+250-O[0])<1000 and abs(y+250-O[1])<800 and len(b):
            sel=((b[:,:,0].max(axis=1)>=x)&(b[:,:,0].min(axis=1)<=x+TILE)&
                 (b[:,:,1].max(axis=1)>=y)&(b[:,:,1].min(axis=1)<=y+TILE))
            surfaces=np.concatenate([surfaces,b[sel]])
        delta[ids],grade[ids]=probe(p[ids],surfaces)
        if i%100==1:
            print(f'{i}/{len(groups)} dalles interrogées, {time.monotonic()-start:.1f} s',flush=True)
    total=summary(p,delta,grade)
    lv=np.array([r[2] for r in info])[p[:,4].astype(int)]
    main=np.array([r[4] for r in info],bool)[p[:,4].astype(int)]
    center=(np.abs(p[:,0]-O[0])<650)&(np.abs(p[:,1]-O[1]-100)<450)
    by={}
    for name,mask in [('coeur',center),('reseau_principal',main),('sol',lv==0),('ouvrages',lv>0),('tunnels',lv<0)]:
        by[name]=summary(p[mask],delta[mask],grade[mask])
    errors=[]
    flagged=(np.abs(delta)>.25)|(grade>.23)
    for i in np.flatnonzero(flagged):
        r=info[int(p[i,4])]
        errors.append(dict(id=r[0],name=r[1],level=r[2],kind=r[3],pos=np.round(p[i,:3],3).tolist(),
                           length=round(float(p[i,3]),3),dz=round(float(delta[i]),4) if np.isfinite(delta[i]) else None,
                           slope=round(float(grade[i]),4) if np.isfinite(grade[i]) else None))
    json_out(folder/'controle-axes.json',dict(total=total,groups=by,missing_tiles=missing,flagged=len(errors),
                                             survey='Milieux des segments IGN profilés, pondérés par longueur'))
    json_out(folder/'anomalies.json',errors)
    print(total,by['coeur'],len(errors),'écarts signalés',f'{time.monotonic()-start:.1f} s',flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--folder',type=Path,default=CACHE)
    verify(ap.parse_args().folder)

