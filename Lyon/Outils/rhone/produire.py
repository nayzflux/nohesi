"""Construction hors ligne des éléments du Rhône. Aucune dépendance au moteur."""
from pathlib import Path
import argparse,hashlib,json
import numpy as np
from nuage import ROOT,OUT,LAS,SRC,relevant,scan_inputs,level,points
import controle,altitude,ajuste,hautes,assemblage,details

def fingerprint(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def inputs():
    bounded=ROOT/'Donnees/rhone'
    files=[LAS/(name+'.laz') for name in relevant()]
    files+=[SRC/f'{k}.geojson' for k in ('fpclignerupture','fpcplandeau')]
    files+=[bounded/f'{k}.geojson' for k in ('fpcpont','marcheescalierpcrs')]
    files+=[ROOT/'Cache/releves/ortho.tif']
    missing=[str(p.relative_to(ROOT)) for p in files if not p.exists()]
    if missing:raise FileNotFoundError('Sources manquantes : '+', '.join(missing))
    for f in files:
        if f.suffix=='.geojson':
            meta=f.with_suffix('.meta.json')
            if not meta.exists():continue
            expected=json.loads(meta.read_text('utf-8-sig')).get('sha256')
            if expected and fingerprint(f)!=expected:
                raise RuntimeError(f'Empreinte incohérente du jeu de données {f}')
    return files

def build(measure=True):
    files=inputs()
    OUT.mkdir(parents=True,exist_ok=True)
    scan_inputs()
    if measure:
        summary=level(points())
        (OUT/'eau.json').write_text(json.dumps(summary,indent=2))
        hautes.write(hautes.fix(hautes.approaches()))
        np.savez_compressed(OUT/'marches.npz',**ajuste.adjust())
    else:
        for name in ('eau.json','limites-hautes.geojson','marches.npz'):
            assert (OUT/name).exists(),f'Refaire la mesure avant le réassemblage, {name} manque.'
    m,banks,parts,paths,lakes=assemblage.make()
    assets=details.decorate(m,paths)
    assemblage.publish(m,banks,assets)
    del m
    controle.audit()
    if (ROOT/'Cache/pont/masque.geojson').exists():
        altitude.measure()
    else:
        print('Comparaison des hauteurs non exécutée, masque du pont absent.')
    dst=list(sorted((OUT/'meshes').glob('*.npz')))
    dst.extend(OUT/name for name in ('masque.geojson','masque-eau.geojson','limites-hautes.geojson','eau.json','marches.npz'))
    fingerprint_data={
        'input':{f.relative_to(ROOT).as_posix():dict(bytes=f.stat().st_size,sha256=fingerprint(f)) for f in files},
        'output':{f.relative_to(ROOT).as_posix():dict(bytes=f.stat().st_size,sha256=fingerprint(f)) for f in dst}}
    (OUT/'integrite.json').write_text(json.dumps(fingerprint_data,indent=2))
if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--reuse',action='store_true',help='Réutiliser les profils, les limites et le niveau déjà mesurés.')
    build(not args.parse_args().reuse)
