"""Import UE des maillages et types de végétation. Lancer dans l'éditeur ou par commandlet."""
from pathlib import Path
import json,os,unreal as u
root=Path(__file__).resolve().parents[2]
game=root/'Jeu/Content/Territoire'
plan=json.loads((game/'preparer.json').read_text(encoding='utf-8-sig'))['objets']
debut=int(os.environ.get('LYON_DEBUT','0'))
nombre=int(os.environ.get('LYON_NOMBRE','0'))
fin=min(debut+nombre,len(plan)) if nombre>0 else len(plan)
# Si un maillage change, ne jamais le réutiliser avec le pivot ou le matériau du nouveau.
cible=game/'natifs.json'
avant={o['asset']:o for o in json.loads(cible.read_text(encoding='utf-8-sig'))['objets']} if cible.is_file() else {}
def actualiser(o):
    return os.getenv('LYON_REFAIRE')=='1' or avant.get(o['asset'])!=o
def regrouper():
    if debut==fin:return
    i=debut;modif=actualiser(plan[i])
    for j in range(debut+1,fin):
        if modif!=actualiser(plan[j]):
            yield i,j-i,modif
            i=j;modif=not modif
    yield i,fin-i,modif
res=sum(u.FabriqueRives.importer_geometrie('preparer',i,n,rebuild) for i,n,rebuild in regrouper())
assert res==fin-debut,(res,fin-debut)
u.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(['/Game/Rives/Botanique','/Game/Rives/Ouvrages'], True)
def present(objet):
    p=objet['asset']
    return u.EditorAssetLibrary.does_asset_exist(p) or (p.startswith('/Game/') and (game.parent/(p[6:]+'.uasset')).is_file() and bool(u.load_asset(p)))
absents=[o['asset'] for o in plan[debut:fin] if not present(o)]
assert not absents,absents
liste=[o for i,o in enumerate(plan) if (debut<=i<fin or o==avant.get(o['asset'])) and present(o)]
cible=game/'natifs.json'
tmp=cible.with_suffix('.partial')
tmp.write_text(json.dumps({'objets':liste},separators=(',',':'),ensure_ascii=False),encoding='utf-8')
tmp.replace(cible)
u.log('LYON_GEOMETRIE_OK %d/%d'%(len(liste),len(plan)))
