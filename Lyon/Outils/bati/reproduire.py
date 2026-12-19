"""Rejouer les traitements du bâti en série sur un seul cœur, depuis la racine du projet."""
import argparse, importlib.util, os, subprocess, sys
from pathlib import Path
from citydata import ROOT,CACHE,DATA

HERE=Path(__file__).resolve().parent
def run(script,*args):
    print('→',script,*args,flush=True)
    subprocess.run([sys.executable,'-u',str(HERE/script),*args],cwd=ROOT,check=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true',help='Autoriser les téléchargements publics si les données manquent')
    parser.add_argument('--pilote',action='store_true',help='Lyon 2, 3 et 7 seulement dans un cache vierge')
    parser.add_argument('--geometrie',action='store_true',help='Exporter les LOD2 + toitures sans atlas ni comparaison')
    args=parser.parse_args()
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    sys.path.insert(0,str(CACHE/'deps'))
    if importlib.util.find_spec('mapbox_earcut') is None:
        raise SystemExit('Installer mapbox-earcut==2.1.0, voir Documentation/bati.md')
    ortho=ROOT/'Donnees'/'terrain'/'Ortho2023_CC46_40cm.tif'
    if not ortho.exists():raise FileNotFoundError(ortho)
    if args.pilote and (CACHE/'index-metropole.json').exists():
        raise SystemExit('Le cache contient déjà les 67 secteurs. Utiliser une publication métropolitaine pour garder les fragments aux limites du pilote.')
    extra=['--fetch'] if args.fetch else []
    group='pilote' if args.pilote else 'metropole'
    uids=['69382','69383','69387'] if args.pilote else []
    run('citydata.py',*extra,*uids)
    run('prepare.py','--workers','1','--groupe',group)
    if not args.geometrie:
        run('photosectors.py',*extra,'--rayon','0')
        run('teintes.py','--workers','1')
    run('export.py','--groupe',group)
    if args.pilote or args.geometrie:return
    run('empreintes.py')
    run('ign.py',*extra)
    run('cadastre.py',*extra)
    run('parvis.py',*extra)
    run('sol_priest.py',*extra)
    run('comparer.py')
    run('ajouts.py')
    run('reprises.py')
    run('to_lyon.py')
    run('glb.py')
    run('audit.py','--corriger')
    run('plan.py')

if __name__=='__main__':main()

