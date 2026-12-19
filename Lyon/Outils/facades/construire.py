"""Construit le lot des immeubles de la rue de la Barre et du cours Gambetta.

Lancer sans argument une fois les données de travail présentes. --fetch acquiert
uniquement les données d'architecture de référence nécessaires aux textures.
Les rasters orthophoto et terrain sont fournis séparément par le module releves.
"""
import argparse,json
from collections import defaultdict
import numpy as np
from batie import index, planes, CACHE
from sources import city
from panoramas import gather
from implantation import emprises,Sol
from reperes import wallset
from façades_data import FACES,SECONDAIRES
from atlas import compute,read
from maillage import Scene, Wall, tone
from plans import PLAN
from menuiseries import fenetres
from devantures import devantures
from modenature import modenature
from recaler import aligned,align_atlas

def construire(fetch=False,recalage=False,optim=False):
    if fetch:city(True);gather(True)
    data=index(recalage)
    walls=wallset(data,{**FACES,**SECONDAIRES})
    assert set(walls)==set(PLAN)
    sol=Sol();scene=Scene()
    if optim:pierre,toit=read()
    else:pierre,toit=compute(walls,data,sol,fetch)
    original=data
    data,walls=aligned(original,walls,write=True)
    pierre=align_atlas(pierre,walls,sol)
    structure=defaultdict(set); palette={}
    for tag,w in walls.items():
        structure[w['id']].update(w['indices'])
        s=sol.profil(w)
        m=Wall(scene,w,data[w['id']],float(np.median(s)),pierre.get(tag))
        p=PLAN[tag]
        palette.setdefault(w['id'],p['stone'])
        fenetres(m,p)
        devantures(m,p,s-m.base)
        modenature(m,p)
        if m.cuts:raise ValueError((tag,m.cuts))
        m.closure(p['stone']);m.publish()
    for id_,done in sorted(structure.items()):
        b=data[id_]
        scene.roofs(b,toit,original[id_])
        for w in planes(b):
            if w['index'] in done:continue
            m=Wall(scene,w,b,w['base'])
            m.closure(tone(palette[id_],.905+(w['index']%4)*.018));m.publish()
        scene.counter['immeubles']+=1
    stats=scene.export()
    emprises(walls,data,original=original)
    print(stats['triangles'],'triangles',stats['compteurs'],flush=True)
    return stats

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true',help='Activer les acquisitions de référence.')
    p.add_argument('--index',action='store_true',help='Réindexer le CityGML.')
    p.add_argument('--atlas-local',action='store_true',help='Réutiliser les deux atlas existants tels quels.')
    args=p.parse_args()
    construire(args.fetch,args.index,args.atlas_local)
