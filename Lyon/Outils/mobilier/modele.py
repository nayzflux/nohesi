"""Génération locale de la scène de mobilier de la Guillotière.

Exécuter depuis l'environnement géospatial une fois la voirie produite.
Aucun accès réseau. Une révision du levé nécessite un rapprochement des
identifiants de repère avant de réutiliser les orientations interprétées.
"""
import json
from sources import R,T,C,D,sha,dump
from survey import street,O
from emplacements import Site,V
import panneaux,feux,lampes,manege,tremies,rue,cycles,abri,afficheurs
ETAPES=(panneaux.directions,feux.signals,lampes.lamps,manege.carousel,
        tremies.walls,rue.furniture,cycles.stations,abri.furniture)
def check():
    known=json.loads((T/'reperes.json').read_bytes())
    for k,data in known['reperes'].items():
        name,gid,x,y,_=street().get(k,(None,)*5)
        if name!=data[0] or gid!=data[1] or abs(data[2]-O[0]-x)>.0001 or abs(data[3]-O[1]-y)>.0001:
            raise RuntimeError(f'Repère {k} incohérent. Comparer les GID et positions dans reperes.json.')
    for layer,meta in known['sources'].items():
        if meta['license']!='lov2':raise ValueError('Revoir la fiche de la couche '+layer)
    return known
def build():
    known=check()
    site=Site()
    parts={}
    for step in ETAPES:
        n=len(site.items);f=site.scene.tally
        step(site)
        parts[step.__module__]=dict(ancrages=len(site.items)-n,triangles=site.scene.tally-f)
        print(step.__module__,parts[step.__module__],flush=True)
    total,number=site.save()
    afficheurs.export()
    files=[V/'meshes'/(layer+'.npz') for layer in ['chaussees','trottoirs']]
    files.extend([V/'ouvertures.geojson',T/'reperes.json',T/'vues.json',R/'Cache'/'releves'/'sol.tif'])
    files.extend([R/'Donnees'/'voirie'/(k+'.geojson')for k in ['fpcplandeau','adraxevoie']])
    provenance={file.relative_to(R).as_posix():sha(file.read_bytes())for file in files}
    inputs={k:meta['sha256'] for k,meta in known['sources'].items()}
    dump(C/'generation.json',dict(crs='EPSG:2154',z='IGN69',elements=parts,
        total=dict(lots=number,triangles=total,ancrages=len(site.items)),entrees_sha256=provenance,wfs_sha256=inputs))
    print(len(site.items),'ancrages,',total,'triangles,',number,'lots')
    return site
if __name__=='__main__':build()
