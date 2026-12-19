"""Exécute les étapes d'éditeur demandées dans le même processus Unreal."""
from pathlib import Path
import runpy,os,unreal as u
HERE=Path(__file__).parent
scripts={'matiere':'matieres_ue.py','objets':'editeur.py','pcg':'../pcg/graphe.py','paysage':'paysage_ue.py','carte':'carte.py'}
for etape in os.getenv('LYON_ETAPES','matiere,objets,pcg').split(','):
    u.log('LYON_ATELIER Début '+etape)
    runpy.run_path(str((HERE/scripts[etape]).resolve()),run_name='__main__')
    u.log('LYON_ATELIER Fin '+etape)
