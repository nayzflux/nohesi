"""MNT officiel Grand Lyon 50 cm (2023-24), EPSG:3946, NGF-IGN69."""
from pathlib import Path
from datetime import datetime, timezone
import argparse, os, shutil, hashlib, json, time, requests, rasterio
from collecte import D, save
from pyproj import Transformer

NAME='MNT2023_Altitude_50cm.tif'
URL='https://data.grandlyon.com/files/grandlyon/imagerie/mnt2023/relief/'+NAME
CATALOG='https://www.data.gouv.fr/api/1/datasets/modele-numerique-de-terrain-2023-de-la-metropole-de-lyon/'
def fetch():
    D.mkdir(parents=True,exist_ok=True)
    file=D/NAME
    final=D/'MNT2023.meta.json'
    if file.exists() and final.exists():
        print('MNT en cache')
        return
    session=requests.Session()
    session.headers.update({'User-Agent':'LyonMetropole3D/0.1 (independent geographical study)'})
    meta=session.get(CATALOG,timeout=(8,30)).json()
    if meta['license']!='lov2' or URL not in [r['url'] for r in meta['resources']]:raise RuntimeError('Vérifier la licence et le fichier')
    h=session.head(URL,timeout=(8,30)); h.raise_for_status()
    size=int(h.headers['Content-Length'])
    available=(D/(NAME+'.part')).stat().st_size if (D/(NAME+'.part')).exists() else 0
    if size>5_850_000_000 or shutil.disk_usage(D).free<2*2**30+max(0,size-available):
        raise RuntimeError('Lot plus gros que prévu ou réserve insuffisante')
    etag=h.headers['ETag']
    partial=D/(NAME+'.part')
    status=D/'MNT2023.part.json'
    if partial.is_file() and (not status.exists() or json.loads(status.read_bytes())['etag']!=etag):
        raise RuntimeError("Révision de la source modifiée. Conserver l’ancienne édition à part.")
    save(status,dict(size=size,etag=etag,updated=h.headers.get('Last-Modified'),source=meta['page']))
    if not file.exists():
        attempts=0
        while not partial.exists() or partial.stat().st_size<size:
            start=partial.stat().st_size if partial.exists() else 0
            end=min(start+128*2**20,size)-1
            if end<start:break
            try:
                with session.get(URL,headers={'Range':f'bytes={start}-{end}','If-Match':etag},stream=True,timeout=(15,75)) as r:
                    if r.status_code==429:
                        raise RuntimeError('Réessayer après '+str(r.headers.get('Retry-After')))
                    r.raise_for_status()
                    if (r.status_code!=206 or int(r.headers['Content-Length'])!=end-start+1
                        or r.headers.get('Content-Range')!=f'bytes {start}-{end}/{size}' or r.headers.get('ETag')!=etag):
                        raise RuntimeError('Réponse incomplète ou révision distincte')
                    with partial.open('ab') as out:
                        for block in r.iter_content(2**20):
                            out.write(block)
                print(f'MNT {end+1:,} de {size:,} octets',flush=True)
                attempts=0
                time.sleep(.65)
            except requests.RequestException as exc:
                attempts+=1
                print(exc,flush=True)
                if attempts>4:raise
                time.sleep(3**attempts)
        if partial.stat().st_size!=size:raise ValueError(size)
        with rasterio.open(partial) as f:
            if f.crs.to_epsg()!=3946 or f.res!=(.5,.5):raise ValueError(f.crs)
            print(f.profile)
            xy=Transformer.from_crs(2154,3946,always_xy=True).transform(842500,6519200)
            if not (120<next(f.sample([xy]))[0]<250):raise ValueError('Altitude Bellecour')
        partial.replace(file)
    if file.stat().st_size!=size:raise RuntimeError('Taille différente')
    with file.open('rb') as src: digest=hashlib.file_digest(src,'sha256').hexdigest()
    save(final,dict(url=URL,crs='EPSG:3946',vertical='NGF-IGN69',license='Licence Ouverte 2.0',bytes=size,etag=etag,updated=h.headers.get('Last-Modified'),
                    retrieved_utc=datetime.now(timezone.utc).isoformat(),sha256=digest,source=meta['page']))
    print(digest,flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    if parser.parse_args().fetch:fetch()
    else:
        with rasterio.open(D/NAME) as f:print(f.profile,f.bounds)
