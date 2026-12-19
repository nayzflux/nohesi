"""Réutilisation des dalles du projet ou restauration bornée des sources originales.

Le maillage courant n'a besoin d'aucune donnée distante. Les options réseau sont
destinées à la reproduction des mesures sur un autre ordinateur.
"""
from pathlib import Path
from urllib.parse import urlparse
import argparse,hashlib,json,subprocess
from acquire import CACHE,DATA,ROOT

SOURCES=json.loads(Path(__file__).with_name('sources.json').read_bytes())

def survey(name):
    if name not in SOURCES['releves']:raise ValueError(name)
    shared=ROOT/'Donnees'/'releves'/name
    if shared.exists():return shared
    return DATA/'releves'/name

def verified(path,item):
    if not path.exists():return False
    if 'size' in item and path.stat().st_size!=item['size']:return False
    with path.open('rb') as src:
        return hashlib.file_digest(src,'sha256').hexdigest()==item['sha256']

def restore(kind,download=False):
    for name,item in SOURCES[kind].items():
        if Path(name).name!=name:raise ValueError(name)
        path=survey(name) if kind=='releves' else CACHE/name
        if verified(path,item):
            print('Conforme',path)
            continue
        if path.exists():raise RuntimeError('Fichier différent, conservé sans modification. '+str(path))
        if not download:
            print('Absent',path)
            continue
        domain='data.grandlyon.com' if kind=='releves' else 'panoramax.ign.fr'
        parsed=urlparse(item['url'])
        if parsed.scheme!='https' or parsed.netloc!=domain:raise ValueError(item['url'])
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(path.suffix+'.part')
        command=['curl.exe','-fsSL','--proto','=https','--max-time','420','--retry','2',
                 '--max-filesize',str(item.get('size',50_000_000)),'-o',str(tmp),item['url']]
        subprocess.run(command,check=True)
        if not verified(tmp,item):raise RuntimeError('Empreinte différente. '+str(tmp))
        tmp.replace(path)
        print('Restauré',path)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--releves',action='store_true',help='Télécharger les quatre dalles manquantes')
    args.add_argument('--panoramax',action='store_true',help='Télécharger les dix vues de contrôle manquantes')
    options=args.parse_args()
    restore('releves',options.releves)
    restore('panoramax',options.panoramax)

