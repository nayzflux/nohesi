"""Téléchargement HTTP reprenable et contrôle des livraisons IGN explicitement retenues."""
from datetime import datetime,timezone
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import shutil
import time

import requests

from relief import ROOT

D=ROOT/'Donnees'/'terrain'
LOCK=Path(__file__).with_name('sources.lock.json')

@lru_cache(maxsize=1)
def signatures():
    doc=json.loads(LOCK.read_bytes())
    return {f['path']:f for f in doc['files']}

def check(path):
    ref=signatures()[path.relative_to(D).as_posix()]
    if path.stat().st_size!=ref['size']:
        raise ValueError(f'Taille incompatible avec la version de référence {path}')
    with path.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=ref['sha256']:
            raise ValueError(f'Intégrité à vérifier {path}')
    return ref

def download(path,url,size):
    """Refuser le téléchargement complet si un serveur ignore la plage demandée."""
    if shutil.disk_usage(D).free<15*2**30:
        raise OSError('Espace libre insuffisant')
    for attempt in range(4):
        start=path.stat().st_size if path.exists() else 0
        if start==size:
            return
        if start>size:
            raise ValueError(f'Fichier de reprise trop grand {path}')
        headers={'User-Agent':'LyonMetropole3D/0.1 (independent geographical study)',
                 'Accept-Encoding':'identity','Range':f'bytes={start}-{size-1}'}
        try:
            with requests.get(url,headers=headers,stream=True,timeout=(15,100)) as response:
                response.raise_for_status()
                if (response.status_code!=206 or int(response.headers['Content-Length'])!=size-start
                    or response.headers.get('Content-Range')!=f'bytes {start}-{size-1}/{size}'):
                    raise ValueError('Longueur de plage inattendue')
                with path.open('ab') as stream:
                    for i,chunk in enumerate(response.iter_content(2**20)):
                        stream.write(chunk)
                        if i%50==0:
                            print(path.stem,round(stream.tell()/1e6),'Mo',flush=True)
            return
        except requests.RequestException as exc:
            if attempt==3 or (exc.response is not None and exc.response.status_code<500):
                raise
            time.sleep(8*(attempt+1))

def archive(path,source,credit,md5,online=False,**extra):
    D.mkdir(parents=True,exist_ok=True)
    name=path.stem
    product=name.split('_')[0]
    info=f'https://data.geopf.fr/telechargement/resource/{product}/{name}'
    url=f'https://data.geopf.fr/telechargement/download/{product}/{name}/{path.name}'
    ref=signatures()[path.name]
    if path.exists():
        check(path)
        return
    if not online:
        raise FileNotFoundError(f'Ajouter --fetch pour récupérer {name}')
    temp=path.with_suffix('.part')
    download(temp,url,ref['size'])
    if temp.stat().st_size!=ref['size']:
        raise ValueError('Archive incomplète')
    with temp.open('rb') as data:
        if hashlib.file_digest(data,'md5').hexdigest()!=md5:
            raise ValueError('Archive différente de la livraison IGN')
    with temp.open('rb') as data:
        if hashlib.file_digest(data,'sha256').hexdigest()!=ref['sha256']:
            raise ValueError('Contrôler la version de référence de la livraison')
    spec=dict(source=source,product=name,url=url,resource=info,md5=md5,sha256=ref['sha256'],
              bytes=ref['size'],date_utc=datetime.now(timezone.utc).isoformat(),
              license='Licence Ouverte 2.0',credit=credit,crs='EPSG:2154',**extra)
    path.with_suffix('.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
    temp.replace(path)
