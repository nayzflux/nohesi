"""Reproduire l'hydrographie régionale sur la grille et les sources installées."""
import argparse,subprocess,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent

def run(name,*options):
    print(f'\n{name}.py',*options,flush=True)
    subprocess.run([sys.executable,'-B','-u',str(HERE/(name+'.py')),*options],check=True,cwd=HERE.parents[1])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--fetch',action='store_true',help='Télécharger les fichiers publics manquants de la couche eau.')
    mode.add_argument('--controle',action='store_true',help='Vérifier le lot existant et actualiser les rapports, sans modifier les maillages.')
    opts=parser.parse_args()
    network=['--fetch']if opts.fetch else []
    run('sources',*network)
    run('reperes',*network)
    run('verifier_sources')
    if not opts.controle:
        for name in ('mesurer','complements','construire'):run(name)
    for name in ('controle','limites','carte'):run(name)

if __name__=='__main__':main()
