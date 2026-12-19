"""Génération native des dalles Landscape de Lyon, sans appel réseau."""
from grilles import *
import argparse
import time
from altitudes import mesures,verifier_sources
from couches import panneaux,contour_fleuve,corriger_voies,trame_eau,pcg
from appuis import projeter

def mosaïque(g,dossier,srcs):
    index=[]
    for x,y,win in g.tuiles():
        e,n=g.xy(win[1].start,win[0].start)
        t=dict(x=x,y=y,location_cm=[round(float((e-PROJECT_ORIGIN[0])*100)),round(float((PROJECT_ORIGIN[1]-n)*100)),g.origine[2]],
               bounds_ij=[win[1].start,win[0].start,win[1].stop-1,win[0].stop-1],files={})
        for name,data in srcs.items():
            f=Path(name)
            destination=dossier/f.stem/(f'{f.stem}_x{x}_y{y}{f.suffix}')
            view=np.ascontiguousarray(data[win])
            if view.shape!=(g.dim_tuile,g.dim_tuile):raise ValueError('Sous-grille invalide')
            ecrire(destination,view.tobytes())
            t['files'][f.stem]=livrable(destination)
        index.append(t)
    return index

def produire(g,reprise=False):
    depart=time.perf_counter()
    if not reprise:mesures(g)
    base=verifier_sources(g)
    print(g.nom,'masques de sol',flush=True)
    work=g.racine/'preparation'
    work.mkdir(parents=True,exist_ok=True)
    h=g.mem('preparation/relief.r16','w+')
    h[:]=g.mem('base.r16')
    sol=panneaux(g)
    trace=np.zeros(g.forme,'uint8')
    vis=(g.mem('source.r8')==0).astype('uint8')*255
    origine=int(np.count_nonzero(vis))
    print(g.nom,'voirie',flush=True)
    routes=corriger_voies(g,h,sol,vis,trace)
    print(g.nom,'maillages de support',flush=True)
    appuis=projeter(g,h,sol,trace)
    eaux=trame_eau(g,h,sol,trace)
    rhone=contour_fleuve(g,h,sol,trace)
    print(g.nom,'densité de végétation',flush=True)
    plantes=pcg(g,sol,vis,trace,work)
    noms=['relief.r16','traitements.r8','DensitePCG.r8','Visibility.r8']
    vis.tofile(work/'Visibility.r8')
    trace.tofile(work/'traitements.r8')
    poids={}
    for i,nom in enumerate(LAYER_NAMES[:-1]):
        fichier=nom+'.r8'
        noms.append(fichier)
        valeurs=(sol==i).astype('uint8')*255
        poids[nom]=int(np.count_nonzero(valeurs))
        valeurs.tofile(work/fichier)
        del valeurs
    print(g.nom,'contrôles et mosaïque',flush=True)
    modifs=np.zeros(6,'int64')
    delta_max=0
    for i in range(6):modifs[i]=int(np.count_nonzero(trace&(1<<i)))
    brut=g.mem('base.r16')
    for a in range(0,g.hauteur,200):
        dz=brut[a:a+200].astype('int32')-h[a:a+200].astype('int32')
        if np.min(dz)<0:raise ValueError('Le support empiète sur la surface mesurée')
        delta_max=max(delta_max,int(dz.max()))
    if sum(poids.values())!=g.largeur*g.hauteur:raise ValueError('Poids incomplets')
    bilan=dict(masques_terrain=lire(CACHE/'terrain'/'masques.json')['count'],voies=routes,appuis=appuis,eaux=eaux,rhone=rhone,pcg=plantes,poids=poids,
               absent_hors_metropole=origine,trous_ouvrages=int(np.count_nonzero(vis))-origine,
               z_min_m=float(decode(h.min())),z_max_m=float(decode(h.max())),
               z_lowering_max_cm=delta_max,modifications_par_bit=modifs.tolist())
    h.flush()
    del h,trace,sol,vis,brut
    for name in noms:(work/name).replace(g.racine/name)
    fichiers=[livrable(g.racine/name) for name in noms]
    à_découper=['relief.r16']+[name+'.r8' for name in LAYER_NAMES]
    tuiles=mosaïque(g,g.racine/'tuiles',{name:g.mem(name) for name in à_découper})
    index=g.racine/'tuiles.json'
    ecrire(index,{'tile_size':g.dim_tuile,'tile_components':g.tuile,
        'overlap_vertices':1,'width_tiles':g.cx//g.tuile,'height_tiles':g.cy//g.tuile,
        'order':'x east, y south','tiles':tuiles})
    manifeste={'schema':'lyon.landscape.v1',**g.format(),
        'heightmap':g.nom+'/relief.r16','layers':{k:f'{g.nom}/{k}.r8' for k in LAYER_NAMES},
        'visibility_hole_value':255,'base':g.nom+'/base.r16','source':g.nom+'/source.r8',
        'communes':g.nom+'/communes.r8','pcg':g.nom+'/DensitePCG.r8',
        'treatment_bits':g.nom+'/traitements.r8','tiled':livrable(index),
        'files':fichiers,'observations':bilan,'dem_quality':{
            k:base[k] for k in ['in_metropole','quantization_abs_max_m','h_min_m','h_max_m']}}
    ecrire(g.manifeste,manifeste)
    print('Terminé',g.nom,round(time.perf_counter()-depart,2),'s',json.dumps(bilan,ensure_ascii=False),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('domaine',choices=[*GRILLES,'tout'])
    parser.add_argument('--recomposer',action='store_true',help='Réutilise les altitudes contrôlées dans base.r16 et régénère les autres couches')
    opt=parser.parse_args()
    for nom,g in GRILLES.items():
        if opt.domaine in ('tout',nom):produire(g,opt.recomposer)
