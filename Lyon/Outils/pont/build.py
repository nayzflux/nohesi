"""Reconstruit les fichiers de livraison du pont à partir des profils locaux."""
from level import Surface,CACHE
from measure import extent
from geometry import export
import json
import deck, paint, structure, lighting

def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    extent()
    deck.build()
    paint.build()
    structure.build()
    lighting.build()
    counts=export()
    Surface().seams()
    (CACHE/'bilan.json').write_text(json.dumps(counts,indent=2),encoding='utf-8')
    print('Triangles',sum(i['triangles'] for i in counts.values()))

if __name__=='__main__':main()



