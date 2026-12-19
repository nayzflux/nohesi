"""Vérification lidar des bâtiments recoupant la surface souterraine 69290CX45."""
import argparse, datetime as dt, hashlib, os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import laspy,requests
import numpy as np
from pyproj import Transformer
from citydata import DATA,CACHE,atomic_json
from parvis import CREDIT

TILE='18505_51685.laz'
URL='https://data.grandlyon.com/files/grandlyon/imagerie/mnt2023/lidar/laz/'+TILE

def acquire(fetch):
    path=DATA/TILE
    if not path.exists():
        if not fetch:raise FileNotFoundError(path)
        with requests.get(URL,headers={'Accept-Encoding':'identity','If-Match':'"67dabab9-5f3e3d8"'},stream=True,timeout=(15,120)) as response:
            response.raise_for_status()
            if int(response.headers.get('Content-Length',0))!=99869656:raise ValueError('Fichier LAZ modifié')
            sha=hashlib.sha256()
            tmp=path.with_suffix('.partial')
            with tmp.open('wb') as out:
                for chunk in response.iter_content(2**20):
                    out.write(chunk)
                    sha.update(chunk)
            if tmp.stat().st_size!=99869656:raise ValueError('LAZ incomplet')
            tmp.replace(path)
        atomic_json(DATA/(TILE+'.source.json'),dict(credit='Métropole de Lyon, 2023',source=CREDIT,url=URL,
                         retrieved=dt.datetime.now(dt.timezone.utc).isoformat(),license='etalab-2.0',
                         size=path.stat().st_size,sha256=sha.hexdigest()))
    pos=[]
    with laspy.open(path,laz_backend=laspy.LazBackend.Lazrs) as f:
        if f.header.parse_crs().to_epsg()!=3946:raise ValueError('Fichier LAZ non CC46')
        for q in f.chunk_iterator(200000):
            mask=q.classification==6
            if mask.any():
                pos.append(np.column_stack((np.asarray(q.x)[mask],np.asarray(q.y)[mask],np.asarray(q.z)[mask])))
    p=np.concatenate(pos)
    p[:,0],p[:,1]=Transformer.from_crs(3946,2154,always_xy=True).transform(p[:,0],p[:,1])
    keep=(p[:,0]>850450)&(p[:,0]<850800)&(p[:,1]>6512950)&(p[:,1]<6513300)
    np.savez_compressed(CACHE/'saint-priest.npz',xyz=p[keep])
    print(keep.sum(),p[keep].min(axis=0),p[keep].max(axis=0),flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true')
    acquire(a.parse_args().fetch)

