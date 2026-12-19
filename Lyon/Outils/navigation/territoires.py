"""Fonds administratifs de la navigation du jeu, données Métropole de Lyon."""
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
import argparse, gzip, json, os
import requests

ROOT=Path(__file__).resolve().parents[2]
C=ROOT/'Cache'/'navigation'
RESEAU=ROOT/'Cache'/'reseau'
IGN=ROOT/'Donnees'/'reseau'
C.mkdir(parents=True,exist_ok=True)
URL='https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
CATALOG={
    'quartiers':('adrquartier','quartiers-des-communes-de-la-metropole-de-lyon'),
    'communes':('adrcommunes_2024','communes-de-la-metropole-de-lyon-et-ses-alentours-a-partir-de-2024'),
}

def ecrire(path,blob):
    tmp=path.with_suffix(path.suffix+f'.{os.getpid()}.part')
    tmp.write_bytes(blob)
    tmp.replace(path)
def sauvegarder(path,data):
    ecrire(path,json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode())
def territoires(key,fetch=False):
    layer,slug=CATALOG[key]
    path=C/(key+'.geojson.gz')
    meta=C/(key+'.meta.json')
    if not (path.exists() and meta.exists()):
        if not fetch:raise FileNotFoundError('Utiliser territoires.py --fetch pour récupérer '+key)
        catalog=requests.get('https://www.data.gouv.fr/api/1/datasets/'+slug+'/',timeout=(8,30))
        catalog.raise_for_status()
        info=catalog.json()
        if info['license']!='lov2':raise ValueError('Licence à contrôler '+slug)
        params=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='metropole-de-lyon:adr_voie_lieu.'+layer,
                    outputFormat='application/json',srsName='EPSG:2154',count=1000,sortBy='gid')
        response=requests.get(URL,params=params,timeout=(8,60))
        response.raise_for_status()
        data=response.json()
        if not data['crs']['properties']['name'].endswith('EPSG::2154'):raise ValueError('CRS')
        if len(data['features'])!=int(data['numberMatched']):raise ValueError('Réponse incomplète')
        blob=gzip.compress(response.content,compresslevel=5,mtime=0)
        ecrire(path,blob)
        sauvegarder(meta,dict(title=info['title'],source=info['page'],date=info['last_update'],license='Licence Ouverte 2.0',
                              url=response.url,retrieved=datetime.now(timezone.utc).isoformat(),sha256=sha256(blob).hexdigest()))
    blob=path.read_bytes()
    if sha256(blob).hexdigest()!=json.loads(meta.read_bytes())['sha256']:raise ValueError('Source modifiée '+key)
    return json.loads(gzip.decompress(blob))['features']
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    arg=parser.parse_args()
    for k in CATALOG:
        items=territoires(k,arg.fetch)
        print(k,len(items),[f['properties']['nom'] for f in items[:6]],flush=True)

