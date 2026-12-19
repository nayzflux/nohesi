"""Prépare le plan d'import de géométrie native pour l'éditeur et les cuissons autonomes."""
import argparse,sys,re,hashlib
from pathlib import Path
from collections import defaultdict
from assembler import GAME,ROOT,CACHE,paquet,ecrire,lire
import numpy as np
from repere import readmesh
BASE='/Game/Rives/'
ZONE=('pont','rhone','hotel','facades','mobilier','voirie','mutualite','tolyon','courmont')
def materiau(item):
    mat=item['m']
    if 'atlas' in item:return 'M_Atlas'
    if (ROOT/'Jeu/Content/Rives'/('MI_'+mat+'.uasset')).exists():return 'MI_'+mat
    return {'leaf':'M_Feuilles','foliage':'M_Botanique','water':'M_Fleuve','fenetre':'M_Fenetre','facade':'M_Facade',
       'vitre':'M_Vitre','carpaint':'M_Carrosserie','ardoise':'MI_ardoise'}.get(mat,'M_Couleur')
def piece(item):
    return {'f':item['f'],'parent':materiau(item),'matiere':item['m'],'role':item['r']}
def biome(layer):
    root=CACHE/layer
    out=[]
    for group in sorted((root/'modeles').glob('*')):
        if not group.is_dir():continue
        model=group.name
        fiches=[]
        for lod in ['modeles','lod1','lod2']:
            ll=[]
            for src in sorted((root/lod/model).glob('*.npz')):
                dest=GAME/layer/model/(src.stem+'.riv') if lod=='modeles' else GAME/'lod'/layer/lod/model/(src.stem+'.riv')
                row=paquet(layer,src,dest,model)
                ll.append(piece(row))
                if layer=='botanique':ll[-1]['parent']='MI_'+model
            fiches.append(ll)
        if not fiches[0]:continue
        assert [f['matiere'] for f in fiches[0]]==[f['matiere'] for f in fiches[1]]==[f['matiere'] for f in fiches[2]],fiches
        yield dict(asset=BASE+'Botanique/SM_'+model,nom=model,layer=layer,lods=fiches,nanite=False,foliage=True,origin=[0.,0.,0.])
def ouvrages(layer):
    path=GAME/(layer+'.json')
    if not path.exists():return
    for row in lire(path)['lots']:
        if row['t']<600 or row['m']=='water' or row['r']=='decal':continue
        stem=re.sub('[^A-Za-z0-9_]','_',Path(row['f']).stem)
        origin=(((np.array(row['b'][3:])+row['b'][:3])*.5).round(2)).tolist()
        nanite=row['t']>2000 and row['m'] not in ['water','vitre','glass','fenetre','light','redlight','screen','greenlight','amberlight']
        yield dict(asset=BASE+'Ouvrages/'+layer+'/SM_'+stem,nom=stem,layer=layer,lods=[[piece(row)]],nanite=nanite,foliage=False,origin=origin)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('layers',nargs='*')
    args=parser.parse_args()
    assets=[]
    for layer in args.layers or ['botanique','arbres',*ZONE]:
        for spec in (biome(layer) if layer in ('botanique','arbres') else ouvrages(layer)):
            h=hashlib.sha256()
            for lod in spec['lods']:
                for block in lod:
                    h.update((GAME/block['f']).read_bytes())
            spec['sha256']=h.hexdigest()
            assets.append(spec)
    assert len(set(m['asset'] for m in assets))==len(assets)
    ecrire(GAME/'preparer.json',{'objets':assets})
    print(len(assets),'mesh(es) dont',sum(a['nanite'] for a in assets),'Nanite,',sum(a['foliage'] for a in assets),'types de végétation à 3 niveaux')
if __name__=='__main__':main()
