"""Obtenir uniquement l'appoint de la BD ORTHO® publique pour les dalles RVB incomplètes."""
import argparse
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import shutil
import time

from PIL import Image
import requests
from relief import ROOT,CACHE,INDEX
from archives_ign import LOCK

STORE=ROOT/'Donnees'/'terrain'/'bd_ortho'
SOURCE='https://www.data.gouv.fr/datasets/bd-ortho-r'
URL='https://data.geopf.fr/wms-r/wms'
LAYER='ORTHOIMAGERY.ORTHOPHOTOS2021-2023'
SIZE=1024

def location(bounds):
    x,y,x1,y1=bounds
    return STORE/f'IGN_{x}_{y}_{x1-x}.jpg'

def acquire(online=False):
    STORE.mkdir(exist_ok=True,parents=True)
    records=json.loads(INDEX.read_bytes())['tiles']
    wanted=[t for t in records if t['rgb_fallback_px']>0]
    if len(wanted)>150:
        raise ValueError('Emprise inattendue')
    known=json.loads(LOCK.read_bytes())['wms']
    amount=0
    last=0
    with requests.Session() as session:
        session.headers['User-Agent']='LyonMetropole3D/0.1 (independent geographical study)'
        for i,row in enumerate(wanted):
            bounds=row['bbox']
            params=dict(LAYERS=LAYER,FORMAT='image/jpeg',SERVICE='WMS',VERSION='1.3.0',
                        REQUEST='GetMap',STYLES='',CRS='EPSG:2154',
                        BBOX=','.join(map(str,bounds)),WIDTH=SIZE,HEIGHT=SIZE)
            path=location(bounds)
            meta=path.with_suffix('.json')
            if not (path.exists() and meta.exists()):
                if not online:
                    raise FileNotFoundError(f'{path} absent. Utiliser --fetch')
                if amount>180_000_000 or shutil.disk_usage(ROOT).free<15*2**30:
                    raise OSError('Budget de l’appoint orthophoto dépassé')
                for attempt in range(4):
                    time.sleep(max(0,last+.5-time.monotonic()))
                    last=time.monotonic()
                    try:
                        with session.get(URL,params=params,timeout=(15,60)) as r:
                            r.raise_for_status()
                            data=r.content
                            if not data.startswith(b'\xff\xd8') or len(data)>4_000_000:
                                raise ValueError(f'Réponse WMS inattendue {data[:160]}')
                            with Image.open(io.BytesIO(data)) as img:
                                if img.size!=(SIZE,SIZE) or img.mode!='RGB':
                                    raise ValueError('Dimensions ou mode inattendus')
                                img.verify()
                            info=dict(credit='IGN, BD ORTHO® 2021–2023, Licence Ouverte 2.0',
                                      source=SOURCE,url=r.url,query=params,bytes=len(data),
                                      utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                                      sha256=hashlib.sha256(data).hexdigest())
                            path.write_bytes(data)
                            meta.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
                            break
                    except requests.RequestException as exc:
                        if attempt==3 or (exc.response is not None and exc.response.status_code<500):
                            raise
                        time.sleep(3*2**attempt)
            saved=json.loads(meta.read_bytes())
            if saved['query']!=params or saved['sha256']!=hashlib.sha256(path.read_bytes()).hexdigest():
                raise ValueError(f'Cache incohérent {path}')
            if path.stem not in known:
                print(f'Nouvelle emprise hors manifeste {path.name}.',flush=True)
            elif saved['sha256']!=known.get(path.stem):
                print(f'Attention, la mosaïque IGN a changé depuis la livraison de référence pour {path.name}.',flush=True)
            amount+=saved['bytes']
            print(i+1,'/',len(wanted),row['id'],round(amount*1e-6,2),'Mo',flush=True)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--fetch',action='store_true')
    acquire(args.parse_args().fetch)
