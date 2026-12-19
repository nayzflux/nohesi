"""Complément sémantique du terrain. CoSIA 2023 Rhône, prédictions de couverture du sol IGN."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from archives_ign import D,archive,check
from relief import CACHE

PRODUCT='COSIA_1-0__GPKG_LAMB93_D069_2023-01-01'
ARCHIVE=D/(PRODUCT+'.7z')
MD5='b7674349a834929dbe1279ff4d4d5868'

def acquire(online=False):
    archive(ARCHIVE,'https://www.data.gouv.fr/datasets/cosia',
            'IGN CoSIA 2023, Rhône, livraison 26 juin 2025',MD5,online)

GPKG=D/'cosia'
def sector(bounds):
    x,y,x1,y1=bounds
    if x//10000!=(x1-1)//10000 or y//10000!=(y1-1)//10000:
        raise ValueError('Dalle à cheval sur deux secteurs CoSIA')
    return f'D069_2023_{x//10000*10}_{y//10000*10+10}_vecto.gpkg'

def extract():
    plan=json.loads((CACHE/'plan.json').read_bytes())['tiles']
    names=sorted({sector(t['bbox']) for t in plan})
    GPKG.mkdir(parents=True,exist_ok=True)
    missing=[n for n in names if not (GPKG/n).is_file()]
    if missing:
        # Dossiers et membres nommés explicitement, dans l'archive IGN vérifiée.
        if len(missing)>20 or shutil.disk_usage(GPKG).free<15*2**30:
            raise OSError('Vérifier l’espace libre ou l’emprise')
        print('Secteurs CoSIA',missing,flush=True)
        subprocess.run(['tar','-x','-f',str(ARCHIVE),'-C',str(GPKG),'--strip-components=1',
                        *[f'{PRODUCT}/{n}' for n in missing]],check=True)
    for n in names:
        check(GPKG/n)
        with (GPKG/n).open('rb') as stream:
            if stream.read(16)!=b'SQLite format 3\x00':
                raise ValueError(f'Secteur CoSIA invalide {n}')
    print('Secteurs vérifiés',len(names),sum((GPKG/n).stat().st_size for n in names),'octets',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    args=parser.parse_args()
    acquire(args.fetch)
    print('Archive CoSIA vérifiée.')
    extract()
