"""Prépare les quatre prototypes pour le placement dans le graphe PCG."""
from __future__ import annotations

import argparse, json, os, hashlib
import numpy as np
from geometrie import CACHE, DOSSIERS, Surface
from pelouse import graminees, fleurs
from arbuste import arbuste

TYPES={
    'herbe1': ('Pelouse courte',lambda s:graminees(s),5.,8.,28.,[4.,11.]),
    'herbe2': ('Touffe à épis',lambda s:graminees(s,haute=True),1.3,2.6,53.,[6.,16.]),
    'fleurs': ('Pâquerettes et trèfle',fleurs,.1,.45,42.,[6.,15.]),
    'arbuste': ('Arbuste à feuilles opposées',arbuste,.05,.2,130.,[12.,36.]),
}

def construire(nom,lod):
    surface=Surface(lod)
    TYPES[nom][1](surface)
    return surface.exporter()

def verifier(a):
    p,f,uv,n,c=(a[k] for k in ('vertices','faces','uv','normals','color'))
    assert p.dtype==np.dtype('f8') and p.shape==(len(p),3)
    assert f.dtype==np.dtype('i4') and f.shape==(len(f),3)
    assert n.shape==c.shape==p.shape and uv.shape==(len(p),2)
    assert n.dtype==uv.dtype==np.dtype('f4') and c.dtype==np.dtype('u1')
    assert all(np.isfinite(arr).all() for arr in (p,uv,n))
    assert np.min(f)==0 and np.max(f)==len(p)-1 and len(np.unique(f))==len(p)
    assert len(np.unique(np.sort(f,axis=1),axis=0))==len(f)
    assert np.isclose(np.linalg.norm(n,axis=1),1.,atol=.000001).all()
    assert p[:,2].min()<0<p[:,2].max()
    assert 0.<=uv.min() and uv.max()<=1.
    assert np.allclose(uv[:,1],np.clip(p[:,2]/p[:,2].max(),0.,1.),atol=1.e-6)
    assert str(a['material'])=='foliage' and str(a['role'])=='decor'
    u,v,w=p[f].transpose(1,0,2)
    dirs=np.cross(v-u,w-u)
    area=np.linalg.norm(dirs,axis=1)*.5
    align=np.sum(dirs*n[f].mean(axis=1),axis=1)
    assert np.all(area>1.e-10),('face plate',np.min(area))
    assert np.all(align>0),('normale inversée',np.sum(align<=0))
    return dict(vertices=len(p),triangles=len(f),bounds_m=np.round([p.min(0),p.max(0)],6).tolist(),
                size_m=np.round(np.ptp(p,axis=0),6).tolist(),projected_area_m2=round(float(np.abs(dirs[:,2]).sum()/2),6),
                area_m2=round(float(area.sum()),6),min_normal_cos=round(float((align/(area*2)).min()),6))

def publier(nom,lod,cache):
    data=construire(nom,lod)
    bilan=verifier(data)
    chemin=cache/DOSSIERS[lod]/nom/'vegetation.npz'
    chemin.parent.mkdir(parents=True,exist_ok=True)
    tmp=chemin.with_suffix('.tmp')
    with tmp.open('wb') as stream:np.savez_compressed(stream,**data)
    with np.load(tmp,allow_pickle=False) as lecture:
        for k,x in data.items():assert np.array_equal(lecture[k],x)
    tmp.replace(chemin)
    bilan.update(path=chemin.relative_to(cache).as_posix(),sha256=hashlib.sha256(chemin.read_bytes()).hexdigest())
    return bilan

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--verification',action='store_true',help='Relire le cache et son manifeste, sans nouvelle publication.')
    args=parser.parse_args()
    if args.verification:
        index=json.loads((CACHE/'botanique.json').read_text('utf-8'))
    else:
        index=dict(format=1,units='m',basis='ENU',normals='ENU',wind='uv.y',
                   double_sided=True,scale=[.78,1.15],models={})
    for nom,(titre,_,mini,maxi,cull,distances) in TYPES.items():
        result=[]
        for lod in range(3):
            if args.verification:
                old=index['models'][nom]['lods'][lod]
                path=CACHE/old['path']
                assert old['sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
                with np.load(path,allow_pickle=False) as npz:
                    bilan=verifier(npz)
                    assert all(bilan[k]==old[k] for k in bilan)
            else:
                bilan=publier(nom,lod,CACHE)
            result.append(bilan)
            print(nom,lod,bilan['triangles'],bilan['size_m'],bilan['area_m2'],flush=True)
        assert result[0]['triangles']>result[1]['triangles']>result[2]['triangles']
        if not args.verification:
            index['models'][nom]=dict(label=titre,density_m2=[mini,maxi],cull_m=cull,lod_m=distances,
                                      lods=result)
    if not args.verification:
        tmp=CACHE/'botanique.json.tmp'
        tmp.write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf-8')
        tmp.replace(CACHE/'botanique.json')
    print("Géométrie et empreintes vérifiées.")

if __name__=='__main__':main()

