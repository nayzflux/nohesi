"""Inventaire minimal du lot réseau pour une autre machine. Vérification avec la bibliothèque standard."""
import argparse,hashlib,json
from pathlib import Path

BASE=Path(__file__).resolve().parents[2]
TOOLS=BASE/'Outils'/'reseau'
D=BASE/'Donnees'/'reseau'
C=BASE/'Cache'/'reseau'
PILOT=BASE/'Cache'/'releves'
LOCK=TOOLS/'transfert.lock.json'

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def entries():
    for path in sorted(TOOLS.iterdir()):
        if path.suffix=='.py' or path.name in ('requirements.txt','secteurs-pcrs.json'):
            yield 'outils',path
    for path in sorted(D.iterdir()):
        if path.is_file() and not path.name.endswith(('.part','.part.json')) and path.name!='index_pilote.json':
            yield 'donnees',path
    for key in ('sol','sol_naturel','qualite','tremies'):
        yield 'pilote',PILOT/(key+'.tif')
def inventaire():
    data=[]
    for group,path in entries():
        data.append(dict(group=group,path=path.relative_to(BASE).as_posix(),sha256=sha(path),bytes=path.stat().st_size))
    ref=sha(C/'reseau.json')
    expected=json.loads((C/'statistiques.json').read_bytes())['sha256']
    if ref!=expected:raise RuntimeError('Le réseau a changé')
    payload=dict(version=1,delivery_sha256=ref,files=data)
    raw=json.dumps(payload,ensure_ascii=False,indent=2).encode()
    tmp=LOCK.with_suffix('.tmp')
    tmp.write_bytes(raw)
    tmp.replace(LOCK)
def verifier(sans_pilote=False):
    spec=json.loads(LOCK.read_bytes())
    files=[f for f in spec['files'] if not sans_pilote or f['group']!='pilote']
    failures=[]
    for f in files:
        p=(BASE/f['path']).resolve()
        if not any(p.is_relative_to(base) for base in (TOOLS,D,PILOT)):raise ValueError('Chemin inattendu')
        if not p.is_file() or p.stat().st_size!=f['bytes'] or sha(p)!=f['sha256']:failures.append(f['path'])
    if failures:raise RuntimeError('Fichiers incomplets ou modifiés\n'+'\n'.join(failures))
    print(len(files),'fichiers validés,',sum(f['bytes'] for f in files),'octets à conserver avec leur arborescence.')
    if (C/'reseau.json').is_file() and not sans_pilote:
        if sha(C/'reseau.json')!=spec['delivery_sha256']:raise RuntimeError('Sortie différente du lot transféré')
        print('Empreinte de la sortie vérifiée',spec['delivery_sha256'])
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventorier',action='store_true',help='Réécrire le manifeste pour une nouvelle édition locale complète')
    parser.add_argument('--sans-pilote',action='store_true')
    args=parser.parse_args()
    if args.inventorier:inventaire()
    else:verifier(args.sans_pilote)

