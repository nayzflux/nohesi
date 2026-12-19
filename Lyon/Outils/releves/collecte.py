"""Dalles du Grand Lyon, limites progressives et vérification. Sans option, plan local sans réseau."""
import argparse
import datetime as dt
import hashlib
import os
from pathlib import Path
import shutil
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from domaine import (AUTEUR, CACHE, DONNEES, SOURCES, ZONE, CC46, dossier, fichier,
                     grille, lire, sauvegarder, secteur, somme, source)

PIN = Path(__file__).with_name('guillotiere.lock.json')
WFS = 'https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
BASE = 'https://data.grandlyon.com/files/grandlyon/imagerie/'
PREFIX = {'nuage': 'mnt2023/lidar/laz/', 'dalles': 'ortho2023/ortho/tiff/500m_5cm_cc46/'}
LAYERS = {'nuage':'ima_gestion_images.imamnt2023laz500mcc46',
          'dalles':'ima_gestion_images.imaortho2023tif500m5cmcc46'}
IDS = {'nuage':'67f59d2966c82acad240a1cb', 'dalles':'67dc9ed1876883f59f11d83e'}
MAX_MB = 5000
RESERVE = 3_000_000_000    # Espace libre minimal, y compris calculs intermédiaires.
T_MAX = {'nuage': 260_000_000, 'dalles': 340_000_000}

def verif(condition, message):
    if not condition: raise ValueError(message)

def client():
    session = requests.Session()
    session.headers.update({'User-Agent':'Lyon-Releves/1.0', 'Accept-Encoding':'identity'})
    session.mount('https://', HTTPAdapter(max_retries=Retry(total=3, backoff_factor=1.,
        allowed_methods={'GET','HEAD'},status_forcelist=[429,500,502,503,504])))
    return session

def get_json(session, url, params=None):
    with session.get(url, params=params, timeout=(10,35), allow_redirects=False) as resp:
        verif(resp.status_code==200, f"HTTP {resp.status_code} sur {resp.url}")
        verif(len(resp.content)<2_000_000, "Index anormalement grand")
        return resp.json()

def index(session, kind, zone, online, refresh):
    out = dossier(zone)
    meta = CACHE/(SOURCES[kind]+'.meta.json')
    wfs = out/(kind+'.wfs.json')
    if not online and (not meta.exists() or not wfs.exists()): return {}
    if refresh or not meta.exists():
        d = get_json(session, f'https://www.data.gouv.fr/api/1/datasets/{SOURCES[kind]}/')
    else:
        d = lire(meta)
    verif(d['id']==IDS[kind] and d['license']=='lov2', 'Jeu ou licence à requalifier')
    layer=LAYERS[kind]
    verif(any(r['url'].startswith(WFS+'?') and layer in r['url'] and 'application/json' in r['url']
              for r in d['resources']), 'Vérifier la ressource WFS officielle')
    if refresh or not wfs.exists():
        # L'index de certaines photos ne coïncide pas exactement avec leur en-tête CC46.
        a,b,c,e=zone
        data = get_json(session, WFS, dict(SERVICE='WFS', VERSION='2.0.0', request='GetFeature',
            typename='metropole-de-lyon:'+layer, outputFormat='application/json', SRSNAME='EPSG:2154',
            bbox=f'{a-3},{b-3},{c+3},{e+3},EPSG:2154', count=80))
    else:
        data=lire(wfs)
    verif(data['type']=='FeatureCollection' and data['numberMatched']==len(data['features'])
          and data['crs']['properties']['name'].endswith('::2154'), 'Réponse WFS incomplète ou mauvais SCR')
    files = {}
    for feat in data['features']:
        p=feat['properties']
        i,j=int(p['x_min']//100),int(p['y_min']//100)
        if (i,j) not in grille(zone): continue
        path = fichier(kind, (i,j))
        url = p['url'].strip()
        verif(p['nom']==path.stem and url==BASE+PREFIX[kind]+path.name and
              feat['id']==f"{layer}.{p['gid']}", f"Lien de dalle inattendu, vérifier {path.name}")
        verif((p['x_min'],p['y_min'],p['x_max'],p['y_max'])==(i*100,j*100,i*100+500,j*100+500),
              f"Emprise incorrecte {path.name}")
        verif(path.name not in files, f"Doublon WFS {path.name}")
        files[path.name]=dict(feature_id=feat['id'],url=url,
                              campagne=p.get('campagne_releve','2023' if tuple(zone)==ZONE else '2023 ou 2024'))
    missing=[fichier(kind,ij).name for ij in grille(zone) if fichier(kind,ij).name not in files]
    verif(not missing, f"Dalles absentes du catalogue {missing}. Vérifier la couverture.")
    if refresh or not meta.exists(): sauvegarder(meta,d)
    if refresh or not wfs.exists(): sauvegarder(wfs,data)
    return files

def valide_entete(path, kind, ij):
    x,y=[i*100 for i in ij]
    if kind=='nuage':
        import laspy
        with laspy.open(path) as f:
            h=f.header
            verif(h.point_count>0 and h.are_points_compressed and h.parse_crs().to_epsg()==CC46
                  and x-.01<=h.x_min<=h.x_max<=x+500.01 and y-.01<=h.y_min<=h.y_max<=y+500.01,
                  'Fichier LAZ incorrect '+path.name)
    else:
        import rasterio
        from rasterio.transform import from_origin
        with rasterio.open(path) as f:
            verif(f.crs.to_epsg()==CC46 and f.shape==(10_000,10_000) and f.dtypes==('uint8',)*3 and
                  f.transform.almost_equals(from_origin(x,y+500,.05,.05), precision=1e-6),
                  'Fichier GeoTIFF incorrect '+path.name)

def controle_pin(path, data, pinned):
    if path.name in pinned:
        ref=pinned[path.name]
        verif(all(data[k]==ref[k] for k in ('url','sha256','size')),
              f"Dalle différente de la version de référence {path.name}, contrôler le millésime")

def telecharger(session, path, item, kind, ij, pinned, budget):
    tmp=path.with_name(f'{path.stem}.{os.getpid()}.part{path.suffix}')
    verif(not path.exists(), "Le téléchargement n'écrase jamais une dalle existante")
    try:
        with session.get(item['url'], stream=True, allow_redirects=False, timeout=(12,90)) as resp:
            verif(resp.status_code==200, f"HTTP {resp.status_code} sur {item['url']}")
            size=int(resp.headers.get('Content-Length',0))
            verif(0<size<=T_MAX[kind], 'Taille HTTP absente ou inattendue')
            if size>budget: return None
            if path.name in pinned:
                verif(size==pinned[path.name]['size'], 'Nouvelle taille de référence à examiner')
            verif(shutil.disk_usage(DONNEES).free>RESERVE+size, 'Espace disque insuffisant')
            with tmp.open('xb') as f:
                sha=hashlib.sha256()
                for bloc in resp.iter_content(2**20):
                    verif(f.tell()+len(bloc)<=size, 'Flux trop long')
                    f.write(bloc)
                    sha.update(bloc)
                verif(f.tell()==size, f"Fin prématurée {path.name}")
            data=dict(url=item['url'],size=size,etag=resp.headers.get('ETag'),
                      last_modified=resp.headers.get('Last-Modified'),sha256=sha.hexdigest(),
                      downloaded=dt.datetime.now(dt.timezone.utc).isoformat(),feature_id=item['feature_id'])
        controle_pin(path,data,pinned)
        valide_entete(tmp,kind,ij)
        # Données et provenance sont remplacées séparément. Un état incomplet est toujours détecté.
        sauvegarder(path.with_suffix(path.suffix+'.json'), data)
        tmp.replace(path)
        return data
    finally:
        if tmp.exists(): tmp.unlink()

def run(args):
    zone=secteur(args.zone)
    kinds=tuple(SOURCES) if args.type=='tout' else (args.type,)
    tiles=grille(zone)
    paths=[(k,ij,fichier(k,ij)) for ij in tiles for k in kinds]
    with client() as session:
        indexes={k:index(session,k,zone,args.fetch or args.index,args.index) for k in kinds}
        pins=lire(PIN)['fichiers'] if PIN.exists() else {}
        if zone==ZONE and pins:
            verif(all(path.name in pins for _,_,path in paths),'Manifeste pilote incomplet')
        enregistrements={}
        missing=[]
        count=total=0
        total_by_kind={k:0 for k in kinds}
        if args.fetch: DONNEES.mkdir(exist_ok=True,parents=True)
        for k,ij,path in paths:
            item=indexes[k].get(path.name) or pins.get(path.name)
            budget=args.max_mb*1_000_000-total
            if path.exists():
                sidecar=path.with_suffix(path.suffix+'.json')
                verif(sidecar.is_file(), f"Provenance manquante {sidecar}")
                data=lire(sidecar)
                verif(data['url']==BASE+PREFIX[k]+path.name and data['size']==path.stat().st_size,
                      f"Taille ou origine incohérente {path.name}")
                if item: verif(data['url']==item['url'], f"URL divergente {path.name}")
                if args.verify:
                    verif(data['sha256']==somme(path), f"Empreinte invalide {path.name}")
                    valide_entete(path,k,ij)
                controle_pin(path,data,pins)
            elif (args.fetch and count<args.limit and budget>0 and
                  (path.name not in pins or pins[path.name]['size']<=budget)):
                print(f"Acquisition {path.name}, budget restant {budget:,} octets", flush=True)
                data=telecharger(session,path,item,k,ij,pins,budget)
                if data:
                    count+=1
                    total+=data['size']
            else:
                data=None
            if not data:
                missing.append(path.name)
                continue
            total_by_kind[k]+=data['size']
            enregistrements[path.name]=dict(url=data['url'],sha256=data['sha256'],size=data['size'],
                feature_id=data['feature_id'],campagne=(item or {}).get('campagne','voir index du lot'))
            print('Contrôlé' if args.verify else 'Disponible',path.name,data['size'],flush=True)
        inventory=dict(bbox_epsg2154=zone,sources={k:source(k) for k in kinds},licence=AUTEUR,
                       fichiers=enregistrements,octets=total_by_kind,manquants=missing)
        print(f"{len(tiles)} carrés CC46, {len(enregistrements)}/{len(paths)} fichiers, "
              f"{sum(total_by_kind.values()):,} octets locaux, {total:,} acquis. Manquants",missing)
        if args.verify:
            verif(not missing, 'Toutes les dalles demandées doivent être présentes pour la vérification')
            if args.type=='tout': sauvegarder(dossier(zone)/'inventaire.json',inventory)
        if args.pin:
            verif(not PIN.exists() and args.verify and not missing and zone==ZONE and args.type=='tout'
                  and all(indexes.values()), "Création initiale réservée au lot pilote complet et vérifié")
            sauvegarder(PIN,inventory)
        return inventory

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--zone',nargs=4,type=int,default=ZONE,metavar=('EST_MIN','NORD_MIN','EST_MAX','NORD_MAX'))
    p.add_argument('--type',choices=('tout','nuage','dalles'),default='tout')
    p.add_argument('--fetch',action='store_true',help='Récupérer les dalles manquantes sous plafonds')
    p.add_argument('--limit',type=int,default=24,help='Nombre maximal de nouveaux fichiers')
    p.add_argument('--max-mb',type=int,default=4200,help='Millions d’octets de nouveaux fichiers, maximum 5000')
    p.add_argument('--index',action='store_true',help='Relire en ligne le catalogue et les index')
    p.add_argument('--verify',action='store_true',help='Valider SHA-256, tailles, en-têtes et complétude')
    p.add_argument('--pin',action='store_true',help='Créer la référence initiale du pilote, sans écrasement')
    args=p.parse_args()
    if not 0<=args.limit<=64 or not 1<=args.max_mb<=MAX_MB: p.error('Limites attendues de 0 à 64 fichiers et 1 à 5000 Mo')
    run(args)
