"""Conditionne les arbres aux emplacements issus de levés et les massifs PCG."""
from pathlib import Path
import numpy as np
from collections import defaultdict, Counter
import struct,argparse,math
from assembler import GAME,CACHE,lire,ecrire,copier,publier

def importer_arbres():
    src=CACHE/'arbres'
    meta=lire(src/'metropole.json')
    assert meta['complete']
    liste=lire(GAME/'preparer.json')['objets']
    refs=sorted((o['nom'],o['asset']) for o in liste if o['layer']=='arbres')
    mod={m:i for i,(m,_) in enumerate(refs)}
    dossier=GAME/'forets'
    dossier.mkdir(parents=True,exist_ok=True)
    rep=defaultdict(list)
    pilote=lire(src/'instances.json')
    for o in pilote:rep['E%d_N%d'%(o['e']//500*500,o['n']//500*500)].append(o)
    lr={p.stem:p for p in (src/'metropole').glob('E*_N*.json')}
    compte=Counter()
    lots=[]
    fiches=[]
    bloc=struct.Struct('<7fHH')
    for k in sorted(set(rep)|set(lr)):
        people=rep[k]+(lire(lr[k]) if k in lr else [])
        if not people:continue
        p=dossier/(k+'.arb')
        raw=bytearray(struct.pack('<4sI',b'ARB1',len(people)))
        for o in sorted(people,key=lambda v:mod[v['id']]):
            x=o['e']-843000;y=6519000-o['n'];z=o['h']-160
            # Le dernier champ est un rayon de tronc estimé (millimètres).
            r=int(round(1000*max(.055,min(.67,.032*o['rayon']+.006*o['hauteur']))))
            raw.extend(bloc.pack(x,y,z,*o['scale'],-o['yaw'],mod[o['id']],r))
            compte[o['origine']]+=1
        xyz=np.ndarray((len(people),7),dtype='<f4',buffer=raw,offset=8,strides=(32,4))
        assert np.isfinite(xyz).all() and (xyz[:,3:6]>0).all()
        limits=[*xyz[:,:3].min(0).tolist(),*xyz[:,:3].max(0).tolist()]
        if not p.exists() or p.read_bytes()!=raw:
            t=p.with_suffix('.partial');t.write_bytes(raw);publier(t,p)
        lots.append(dict(f=p.relative_to(GAME).as_posix(),b=limits,n=len(people)))
    assert sum(compte.values())==meta['count']+len(pilote)
    ecrire(GAME/'forets.json',dict(format='ARB1',modeles=[r[1] for r in refs],lots=lots,origines=compte,total=sum(compte.values()),pilote=len(pilote)))
    print('Arbres',sum(compte.values()),'dont',len(pilote),'avec données fines,',len(lots),'lots et',len(refs),'modèles',flush=True)

def importer_pcg():
    src=CACHE/'pcg'/'cuit';dest=GAME/'pcg'
    n=0
    for p in sorted(src.glob('V_*_*.bgv')):
        copier(p,dest/p.name)
        n+=1
    copier(src/'territoire.json',dest/'territoire.json')
    print(n,'tuiles végétation basse PCG')

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--pcg',action='store_true')
    a.add_argument('--arbres',action='store_true')
    o=a.parse_args()
    if o.arbres or not o.pcg:importer_arbres()
    if o.pcg or not o.arbres:importer_pcg()
