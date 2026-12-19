"""Cache borné des limites de voirie PCRS publiques. Aucune connexion par défaut."""
from __future__ import annotations
from pathlib import Path
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
import argparse
import gzip
import json
import time
import hashlib
import shutil
import requests

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT/'Donnees'/'axes'/'pcrs'
URL = 'https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
CAT = 'https://www.data.gouv.fr/api/1/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie/'
LAYER = 'metropole-de-lyon:pub_pcrs.limitevoiriepcrs'
QUERY = {'service':'WFS','version':'2.0.0','request':'GetFeature','typeNames':LAYER}
LIMIT = 920*2**20
PAGE = 10000


def store(p, value):
    tmp = p.with_suffix('.partial')
    tmp.write_bytes(value)
    tmp.replace(p)


def record(p, value):
    store(p,json.dumps(value,ensure_ascii=False,indent=2).encode())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def fetch(online, page_limit=0):
    FOLDER.mkdir(exist_ok=True,parents=True)
    session=requests.Session()
    session.headers.update({'User-Agent':'Atelier-Lyon-3D/0.1 (public urban modelling)'})
    base = FOLDER/'source.json'
    if not base.is_file():
        if not online:
            raise FileNotFoundError('Utiliser --fetch pour constituer le cache public')
        catalogue = session.get(CAT,timeout=(8,30))
        catalogue.raise_for_status()
        meta = catalogue.json()
        if meta['license'] != 'lov2' or LAYER not in {x['title'] for x in meta['resources']}:
            raise ValueError('Revoir la notice de licence')
        hits = session.get(URL,params={**QUERY,'resultType':'hits'},timeout=(8,30))
        hits.raise_for_status()
        count = int(ET.fromstring(hits.content).attrib['numberMatched'])
        if not (0<count<800000):
            raise ValueError('Volume à examiner')
        d = dict(title=meta['title'],source=meta['page'],producer=meta['organization']['name'],
                 updated=meta['last_modified'],retrieved=now(),catalogue=CAT,license=meta['license'],
                 crs='EPSG:2154',height='NGF IGN69',layer=LAYER,rows=count,page_size=PAGE,
                 catalogue_sha256=digest(catalogue.content),wfs=URL)
        store(FOLDER/'catalogue.json',catalogue.content)
        record(base,d)
    src = json.loads(base.read_bytes())
    if src['license']!='lov2' or src['page_size']!=PAGE or src['layer']!=LAYER:
        raise ValueError('Révision ou licence inattendue')
    pages = []
    raw_size = 0
    compressed = 0
    seen = set()
    for start in range(0,src['rows'],PAGE):
        path = FOLDER/f'page_{start:07d}.json.gz'
        meta = FOLDER/f'page_{start:07d}.json'
        if path.exists() and meta.exists():
            row = json.loads(meta.read_bytes())
            stream = path.read_bytes()
            if digest(stream)!=row['sha256']:
                raise ValueError(f'Intégrité {path}')
            raw = gzip.decompress(stream)
            obj = json.loads(raw)
        else:
            if not online:
                raise FileNotFoundError(path)
            if raw_size>=LIMIT or shutil.disk_usage(FOLDER).free<3*2**30:
                raise RuntimeError('Réserve ou budget de collecte atteint')
            params = {**QUERY,'srsName':'EPSG:2154','outputFormat':'application/json',
                      'count':PAGE,'sortBy':'gid','startIndex':start,
                      'propertyName':'gid,geom,idprecisionplanimetrique,idprecisionaltimetrique,dateleve'}
            for i in range(4):
                time.sleep(.65)
                try:
                    r=session.get(URL,params=params,timeout=(12,95))
                    if r.status_code==429:
                        raise ValueError('Service occupé, suspendre la collecte')
                    if r.status_code in [500,502,503,504]:
                        raise requests.Timeout(str(r.status_code))
                    r.raise_for_status()
                    if not r.content.startswith(b'{'):
                        raise ValueError(r.text[:280])
                    raw=r.content
                    obj=r.json()
                    break
                except (requests.Timeout,requests.ConnectionError):
                    if i==3:
                        raise
                    time.sleep(3**(i+1))
            stream=gzip.compress(raw,compresslevel=2,mtime=0)
            row=dict(offset=start,count=len(obj['features']),url=r.url,utc=now(),
                     sha256=digest(stream),source_sha256=digest(raw),bytes=len(stream),raw_bytes=len(raw))
        if digest(raw)!=row['source_sha256']:
            raise ValueError('Empreinte source différente')
        if int(obj['numberMatched'])!=src['rows'] or len(obj['features'])!=min(PAGE,src['rows']-start):
            raise RuntimeError('Mise à jour des données pendant la récupération')
        if not obj['crs']['properties']['name'].endswith('EPSG::2154'):
            raise RuntimeError('Projection inattendue')
        keys = [int(f['properties']['gid']) for f in obj['features']]
        seen.update(keys)
        if len(seen)!=start+len(keys) or keys!=sorted(keys):
            raise RuntimeError('Doublon ou mauvais ordre de pagination')
        if raw_size+len(raw)>LIMIT:
            raise RuntimeError('Budget de collecte atteint')
        if not meta.exists():
            store(path,stream)
            record(meta,row)
        compressed+=len(stream)
        raw_size+=len(raw)
        pages.append(row)
        print(f'{len(seen):,} / {src["rows"]:,} limites PCRS, {compressed/2**20:.1f} Mio en cache',flush=True)
        if page_limit and len(pages)==page_limit:
            return
    record(FOLDER/'index.json',dict(**src,pages=pages,compressed=compressed,size=raw_size))
    if len(seen)!=src['rows']:
        raise RuntimeError('Cache incomplet')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fetch',action='store_true')
    ap.add_argument('--pages',type=int,default=0)
    args=ap.parse_args()
    fetch(args.fetch,args.pages)

