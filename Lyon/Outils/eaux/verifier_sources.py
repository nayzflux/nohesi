"""Vérification hors ligne des jeux d'entrée, indépendante du chemin de la copie de travail."""
import argparse,hashlib,json,gzip,sys
from pathlib import Path
from sources import ROOT,DATA,DEM,BORDER,PILOT,RGE,LAYERS,read,sha

LOCK=Path(__file__).with_name('reference.json')
TERRAIN=ROOT/'Donnees'/'terrain'
GRID=ROOT/'Cache'/'terrain'/'index.json'

def key(p):
    return p.relative_to(ROOT).as_posix()

def hash256(p,raw=False):
    if not raw:return sha(p)
    with gzip.open(p,'rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()

def manifest():
    entries={}
    def add(p,meta=None,optional=False):
        info=read(meta) if meta else {}
        record={'sha256':hash256(p),'octets':p.stat().st_size}
        if 'sha256' in info and record['sha256']!=info['sha256']:
            raise ValueError(f'Empreinte invalide dans {meta.name}')
        if p.suffix=='.gz':
            record['sha256_decompresse']=hash256(p,True)
        if 'url' in info:record['url']=info['url']
        if 'source' in info:record['fiche']=info['source']
        if 'pages' in info:record['pages']=[v['url']for v in info['pages']]
        if optional:record['facultatif']=True
        entries[key(p)]=record
    for name in LAYERS:add(DATA/(name+'.geojson.gz'),DATA/(name+'.meta.json'))
    laz=sorted((DATA/'lidar').glob('*.laz'))
    if len(laz)!=5:raise ValueError('Attendu cinq dalles LiDAR')
    for path in laz:add(path,path.with_suffix('.laz.json'))
    add(DEM,DEM.with_name('MNT2023.meta.json'))
    add(BORDER,BORDER.with_name('communes.meta.json'))
    add(RGE)
    gpkg=sorted((TERRAIN/'cosia').glob('*.gpkg'))
    if not gpkg:raise ValueError('GPKG absents')
    for path in gpkg:add(path)
    for pattern in ('COSIA_*.json','RGEALTI*.json'):
        meta,=TERRAIN.glob(pattern)
        if meta.with_suffix('.7z').exists():add(meta.with_suffix('.7z'),meta,True)
    add(PILOT/'meshes'/'water_decor.npz')
    add(PILOT/'eau.json')
    return {'version':1,'licence':'Licence Ouverte 2.0 pour les données publiques citées',
            'fichiers':entries,'terrain':terrain()}

def terrain():
    data=read(GRID)
    if not data['complete'] or data['communes']!=58:raise ValueError('Terrain incomplet')
    limits=sorted(t['bbox'] for t in data['tiles'])
    encoded=json.dumps(limits,separators=(',',':')).encode('ascii')
    return {'chemin':key(GRID),'nombre':len(limits),'sha256_bbox':hashlib.sha256(encoded).hexdigest()}

def check():
    ref=read(LOCK)
    changed=[]
    skipped=[]
    n=0
    for name,expected in ref['fichiers'].items():
        p=ROOT/name
        if not p.is_file():
            if expected.get('facultatif'): skipped.append(name)
            else:changed.append(name+' absent')
            continue
        if hash256(p)!=expected['sha256']:
            if 'sha256_decompresse' not in expected or hash256(p,True)!=expected['sha256_decompresse']:
                changed.append(name+' différent')
                continue
        n+=1
    actual={key(p)for p in (TERRAIN/'cosia').glob('*.gpkg')}
    changed.extend(name+' supplémentaire'for name in sorted(actual-set(ref['fichiers'])))
    if terrain()!=ref['terrain']:changed.append(key(GRID)+' emprises modifiées')
    print(n,'sources vérifiées,',len(skipped),'archives facultatives absentes,',len(changed),'écart(s).')
    if changed:
        for msg in changed:print(msg,file=sys.stderr)
        raise SystemExit(1)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--creer',action='store_true',help='Créer la référence initiale seulement si elle est absente.')
    args=parser.parse_args()
    if args.creer:
        if LOCK.exists():raise FileExistsError('Refus de remplacer une référence existante')
        data=manifest()
        with LOCK.open('x',encoding='utf-8')as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
            f.write('\n')
        print(len(data['fichiers']),'entrées,',data['terrain']['nombre'],'dalles.')
    else:check()
