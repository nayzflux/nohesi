"""Générer le lot Palais de la Mutualité et place Antonin-Jutard avec un seul cœur."""
from structure import *
from portail import portail,retour
from campanile import tour,toiture
from pierre import aile,CALCAIRE,PIERRE,SABLE,tige,Soup
from parvis import parvis
from immeubles import cheminees
from alignement import ajuste
from collections import defaultdict

def verriere(scene,b):
    # La verrière sur cour est lisible sur onze pans de la couverture AL83.
    zinc=Soup(False)
    done=set()
    for ring in b['Roof'][:11]:
        for a,b1 in zip(ring[0],ring[0][1:]):
            key=tuple(sorted((tuple(a),tuple(b1))))
            if key in done:continue
            done.add(key)
            tige(zinc,np.array(a)+[.0,.0,.043],np.array(b1)+[.0,.0,.043],.054,'d5d7cf',6)
    scene.extend(('metal','decor',''),*zinc.arrays())

def modeliser(data,walls,sol,regions,original=None,revision=False):
    original=original or data
    scene=Scene()
    tags=defaultdict(set)
    for tag,w in walls.items():
        tags[w['id']].update(w['indices'])
        m=Wall(scene,w,data[w['id']],float(np.median(sol.profil(w))))
        if tag in PLAN:maison(m,sol,revision)
        elif tag=='portail':portail(m)
        else:aile(m,revision)
        m.publish()
    for id_ in BATIMENTS:
        b=data[id_]
        if id_==PALAIS:
            sommet=np.array(b['Roof'][0][0][0],dtype='d')
            scene.roofs(dict(b,Roof=b['Roof'][8:]),regions,dict(original[id_],Roof=original[id_]['Roof'][8:]))
            toiture(scene,b)
        else:
            scene.roofs(b,regions,original[id_])
            if id_==ANG:verriere(scene,b)
        for w in planes(b):
            i=w['index']
            if i in tags[id_]:continue
            profil_portail=id_==PALAIS and (37<=i<=41 or 43<=i<=49)
            level=170.513 if profil_portail else w['base']
            m=Wall(scene,w,b,level)
            if id_==PALAIS and i<=7:
                tour(m,sommet[:2])
            elif profil_portail:retour(m)
            else:m.closure(tone(CALCAIRE if id_==PALAIS else CREME,.94+.015*(i%4)))
            m.publish()
        scene.counter['immeubles']+=1
    if revision:cheminees(scene,data)
    parvis(scene,sol)
    return scene

def assembler(revision=False):
    data=index();walls=wallset(data,FACES)
    (TARGET/'mesures.json').write_text(json.dumps(mesure(walls),indent=2))
    regions=textures(data)
    cales,facades=ajuste(data,walls) if revision else (data,walls)
    scene=modeliser(cales,facades,Sol(),regions,original=data,revision=revision)
    rapport=scene.export(TARGET/'meshes')
    emprise(cales,facades,original=data if revision else None)
    print(rapport['triangles'],rapport['compteurs'])
    return rapport

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--revision',action='store_true',help='Version de travail avec ajustement PCRS et détails supplémentaires.')
    assembler(p.parse_args().revision)
