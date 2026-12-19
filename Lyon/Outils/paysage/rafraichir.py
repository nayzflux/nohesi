"""Mise à jour des poids CoSIA seuls, sans remplacer le relief déjà utilisé dans Unreal."""
from grilles import *
import argparse
from couches import panneaux,pcg
from produire import mosaïque

def materiaux(g):
    m=lire(g.manifeste)
    terrain=lire(CACHE/'terrain'/'masques.json')
    work=g.racine/'preparation'
    sol=panneaux(g)
    trace=g.mem('traitements.r8')
    vis=g.mem('Visibility.r8')
    sol[trace!=0]=0
    pc=pcg(g,sol,vis,trace,work)
    noms=['DensitePCG.r8']
    poids={}
    for i,k in enumerate(LAYER_NAMES[:-1]):
        name=k+'.r8'
        dest=work/name
        layer=(sol==i).astype('uint8')*255
        poids[k]=int(np.count_nonzero(layer))
        layer.tofile(dest)
        noms.append(name)
    del layer
    changements=[]
    for name in noms:
        tmp=work/name
        des=g.racine/name
        if digest(tmp)!=digest(des):changements.append(name)
        tmp.replace(des)
    dalles=[k for k in changements if k!='DensitePCG.r8']
    if dalles:
        tuiles=g.racine/'tuiles.json'
        index=lire(tuiles)
        patch=mosaïque(g,g.racine/'tuiles',{name:g.mem(name) for name in dalles})
        for i,j in zip(index['tiles'],patch):
            if (i['x'],i['y'])!=(j['x'],j['y']):raise ValueError('Ordre des tuiles incohérent')
            i['files'].update(j['files'])
        ecrire(tuiles,index)
        m['tiled']=livrable(tuiles)
    m['files']=[livrable(OUT/k['file']) for k in m['files']]
    m['observations']['masques_terrain']=terrain['count']
    m['observations']['poids']=poids
    m['observations']['pcg']=pc
    ecrire(g.manifeste,m)
    print(g.nom,terrain['count'],'tuiles CoSIA, changements',changements,poids,pc,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domaine',choices=[*GRILLES,'tout'])
    opt=p.parse_args()
    for nom,g in GRILLES.items():
        if opt.domaine in ('tout',nom):materiaux(g)
