"""Reconstituer la livraison terrain depuis les relevés partagés du projet.

Sans --fetch, aucune connexion réseau. Les sources et les dalles valides sont réutilisées.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys

from relief import ROOT,CACHE,INDEX,MESHES,TEXTURES
from sources_sol import DEM,SURVEY

HERE=Path(__file__).resolve().parent
DATA=ROOT/'Donnees'/'terrain'

def run(script,*flags):
    print(f"\n{script} {' '.join(flags)}",flush=True)
    subprocess.run([sys.executable,'-B','-u',str(HERE/(script+'.py')),*flags],cwd=ROOT,check=True)

def prerequisites():
    missing=[f for f in (DEM,DEM.parent/'communes.geojson.gz',
                         *[SURVEY/name for name in ('sol_naturel.tif','ortho.tif','tremies.tif',
                                                    'points.npz','qualite.tif')]) if not f.is_file()]
    if missing:
        raise FileNotFoundError('Relevés du projet à reprendre avant le terrain\n'+'\n'.join(map(str,missing)))
    if len(list((ROOT/'Donnees'/'releves').glob('*.laz')))<12:
        raise FileNotFoundError('Dalles LAZ du pilote incomplètes')
    if not shutil.which('tar'):
        raise FileNotFoundError('Le programme bsdtar avec support 7-Zip est nécessaire')

def check_files(rebuild=False):
    report=json.loads((CACHE/'controle.json').read_bytes())
    doc=json.loads(INDEX.read_bytes())
    masks=json.loads((CACHE/'masques.json').read_bytes())
    normals=json.loads((CACHE/'normales.json').read_bytes())
    totals=sum(p.stat().st_size for folder in (CACHE,DATA) for p in folder.rglob('*') if p.is_file())
    if not (doc['complete'] and masks['complete'] and report['masks_checked'] and
            len(doc['tiles'])==report['tiles']==normals['count']==masks['count'] and
            report['uncovered_m2']==report['max_seam_error_m']==normals['max_seam_difference']==0 and
            report['rge_nodes']==report['dem_fallback_nodes'] and
            report['bd_ortho_px']==report['ortho_fallback_px'] and totals<=8_000_000_000):
        raise ValueError('Contrôles ou budget de livraison incomplets')
    table={r['id']:r for r in normals['tiles']}
    # Le manifeste voyage avec le cache. Il permet de détecter les altérations à taille constante.
    manifest=CACHE/'empreintes.json'
    signatures={}
    for row in doc['tiles']:
        key=row['id']
        for folder,extension in [(MESHES,'.npz'),(TEXTURES,'.jpg'),(CACHE/'masques','.png'),
                                 (CACHE/'normales','.npy')]:
            path=folder/(key+extension)
            with path.open('rb') as stream:
                digest=hashlib.file_digest(stream,'sha256').hexdigest()
            if extension=='.npy' and digest!=table[key]['sha256']:
                raise ValueError(f'Normales modifiées {key}')
            signatures[path.relative_to(CACHE).as_posix()]=digest
    for name in ['index.json','masques.json','normales.json']:
        signatures[name]=hashlib.sha256((CACHE/name).read_bytes()).hexdigest()
    if rebuild:
        from construire import save
        save(manifest,dict(sha256=signatures))
    recorded=json.loads(manifest.read_bytes())['sha256']
    if recorded!=signatures:
        changed=sorted(k for k in set(recorded)|set(signatures) if recorded.get(k)!=signatures.get(k))
        raise ValueError(f'{len(changed)} fichiers différents du manifeste, dont {changed[:3]}')
    print(len(signatures),'empreintes SHA-256 vérifiées.')
    print(report['tiles'],'dalles et',report['faces'],'triangles,',totals,'octets avec les sources terrain.')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true',help='Autoriser les téléchargements de sources manquantes')
    parser.add_argument('--force',action='store_true',help='Recalculer aussi les maillages et masques existants')
    parser.add_argument('--check',action='store_true',help='Vérifier les rapports et empreintes SHA-256 des livrables sans recalcul')
    parser.add_argument('--falaises',action='store_true',help='Comparer les résolutions sur les deux fenêtres LiDAR de Couzon')
    args=parser.parse_args()
    if args.check:
        check_files()
        return
    prerequisites()
    net=['--fetch'] if args.fetch else []
    force=['--force'] if args.force else []
    run('test_terrain')
    run('pyramide',*net)
    run('complement',*net)
    run('construire',*force)
    # L'index de la première passe limite la BD ORTHO aux cases non couvertes.
    run('orthobords',*net)
    run('construire')
    run('occupation',*net)
    run('herbes')
    run('masques',*force)
    run('normales')
    run('controler','--masks','--pilot')
    run('controler','--masks')
    run('carte')
    if args.falaises:
        run('couzon',*net)
        run('falaises')
    check_files(rebuild=True)

if __name__=='__main__':
    main()
