"""Vérification des métadonnées publiques et constitution des mentions de provenance."""
import argparse,json,time
from datetime import datetime,timezone
import requests
from collecte import D,save

CATALOGUE={
    'bd-topo-r':'IGN',
    'rge-alti-r':'IGN',
    'communes-de-la-metropole-de-lyon-a-partir-de-2024':'Métropole de Lyon',
    'chaussees-et-trottoirs-de-la-metropole-de-lyon':'Métropole de Lyon',
    'modele-numerique-de-terrain-2023-de-la-metropole-de-lyon':'Métropole de Lyon',
    'points-cotes-au-sol-3d-de-la-metropole-de-lyon':'Métropole de Lyon',
    'pcrs-de-la-metropole-de-lyon-limite-de-voirie':'Métropole de Lyon',
    'nuage-de-points-lidar-2023-de-la-metropole-de-lyon':'Métropole de Lyon',
}

def verifier(fetch=False):
    path=D/'sources.json'
    if fetch:
        out={}
        session=requests.Session()
        session.headers['User-Agent']='LyonMetropole3D/0.1 (independent geographical study)'
        for key,author in CATALOGUE.items():
            time.sleep(.65)
            endpoint='https://www.data.gouv.fr/api/1/datasets/'+key+'/'
            response=session.get(endpoint,timeout=(8,30))
            response.raise_for_status()
            f=response.json()
            if f['license']!='lov2':raise RuntimeError('Conditions de diffusion à revoir pour '+key)
            out[key]=dict(author=author,title=f['title'],source=f['page'],catalogue=endpoint,
                         dataset_id=f['id'],license=f['license'],label='Licence Ouverte 2.0',
                         update=f['last_update'],consultation_utc=datetime.now(timezone.utc).isoformat())
            print(author,f['title'],f['license'],flush=True)
        save(path,out)
    catalog=json.loads(path.read_bytes())
    if set(catalog)!=set(CATALOGUE) or not all(f['license']=='lov2' for f in catalog.values()):raise RuntimeError('Attributions à contrôler')
    print(len(catalog),'références publiques')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    verifier(parser.parse_args().fetch)

