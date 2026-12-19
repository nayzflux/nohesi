"""Relever les hauteurs de l’ensemble To-Lyon dans la campagne lidar métropolitaine."""
import argparse, datetime as dt, hashlib, os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import laspy
import requests
import numpy as np
from pyproj import Transformer
from citydata import DATA,CACHE,atomic_json

TILE='18445_51745.laz'
URL='https://data.grandlyon.com/files/grandlyon/imagerie/mnt2023/lidar/laz/'+TILE
CREDIT='https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon'

def acquire(fetch):
    path=DATA/TILE
    if not path.exists():
        if not fetch:raise FileNotFoundError(path)
        with requests.get(URL,headers={'Accept-Encoding':'identity','If-Match':'"67dab587-5e404a4"'},stream=True,timeout=(15,120)) as response:
            response.raise_for_status()
            if int(response.headers.get('Content-Length',0))!=98829476:raise ValueError('Fichier LAZ modifié')
            sha=hashlib.sha256()
            tmp=path.with_suffix('.partial')
            with tmp.open('wb') as out:
                for chunk in response.iter_content(2**20):
                    out.write(chunk)
                    sha.update(chunk)
            if tmp.stat().st_size!=98829476:raise ValueError('LAZ incomplet')
            tmp.replace(path)
        atomic_json(DATA/(TILE+'.source.json'),dict(credit='Métropole de Lyon, 2023',source=CREDIT,url=URL,
                         retrieved=dt.datetime.now(dt.timezone.utc).isoformat(),license='etalab-2.0',
                         size=path.stat().st_size,sha256=sha.hexdigest()))
    pos=[]
    with laspy.open(path,laz_backend=laspy.LazBackend.Lazrs) as f:
        if f.header.parse_crs().to_epsg()!=3946:raise ValueError('Fichier LAZ non CC46')
        for q in f.chunk_iterator(200000):
            x,y=np.asarray(q.x),np.asarray(q.y)
            mask=(x>1844530)&(x<1844660)&(y>5174840)&(y<5175000)
            if mask.any():
                pos.append(np.column_stack((x[mask],y[mask],np.asarray(q.z)[mask],q.classification[mask])))
    p=np.concatenate(pos)
    p[:,0],p[:,1]=Transformer.from_crs(3946,2154,always_xy=True).transform(p[:,0],p[:,1])
    np.savez_compressed(CACHE/'part-dieu.npz',xyz=p[:,:3],classification=p[:,3].astype(np.uint8))
    print(len(p),p.min(axis=0),p.max(axis=0),np.unique(p[:,3],return_counts=True),flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true')
    acquire(a.parse_args().fetch)

