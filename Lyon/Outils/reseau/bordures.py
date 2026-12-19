"""Complément RGE ALTI® sur les seules extrémités hors couverture du MNT Grand Lyon."""
from datetime import datetime,timezone
from hashlib import sha256
import argparse, gzip,json,time
import requests
import numpy as np
from pyproj import Transformer
from collecte import C,D,atomic,save
from geometrie import axe, write_npz, altitude_valide

API='https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json'
RESOURCE='ign_rge_alti_wld'
def bordures(fetch=False):
    a=axe()
    with np.load(C/'sol.npz') as data:mnt=data['z']
    ids=np.flatnonzero(~np.isfinite(mnt))
    coords,inv=np.unique(a['xy'][ids],axis=0,return_inverse=True)
    tx=Transformer.from_crs(2154,4326,always_xy=True)
    lon,lat=tx.transform(*coords.T)
    print('Hors couverture',len(ids),'sommets dont',len(coords),'positions distinctes',flush=True)
    if len(coords)>20000:raise ValueError('Couverture insuffisante, vérifier le MNT avant nouvelle requête')
    client=requests.Session()
    client.headers['User-Agent']='LyonMetropole3D/0.1 (independent geographical study)'
    parts=[]
    for start in range(0,len(coords),750):
        sample=slice(start,start+750)
        body=dict(lon='|'.join(f'{v:.8f}' for v in lon[sample]),lat='|'.join(f'{v:.8f}' for v in lat[sample]),
                  resource=RESOURCE,delimiter='|',indent='false',measures='false',zonly='false')
        signature=sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
        file=D/('rge_'+signature[:16]+'.json.gz')
        meta=file.with_suffix('.meta.json')
        if not (file.exists() and meta.exists()):
            if not fetch:raise FileNotFoundError('Complément manquant '+file.name+' (option --fetch)')
            time.sleep(.65)
            response=client.post(API,json=body,timeout=(10,60))
            if not response.ok:raise RuntimeError(response.status_code,response.text[:300])
            values=response.json()['elevations']
            if len(values)!=len(lon[sample]):raise RuntimeError('Réponse incomplète')
            blob=gzip.compress(response.content,mtime=0)
            atomic(file,blob)
            save(meta,dict(endpoint=API,resource=RESOURCE,license='Licence Ouverte 2.0',
                retrieved_utc=datetime.now(timezone.utc).isoformat(),parameters=body,request_sha256=signature,
                response_sha256=sha256(blob).hexdigest()))
        blob=file.read_bytes()
        stamp=json.loads(meta.read_bytes())
        if stamp['request_sha256']!=signature or stamp['response_sha256']!=sha256(blob).hexdigest():raise RuntimeError(file)
        rows=json.loads(gzip.decompress(blob))['elevations']
        ll=np.array([(r['lon'],r['lat']) for r in rows])
        if np.max(abs(ll-np.column_stack((lon[sample],lat[sample]))))>.000002:raise RuntimeError('Ordre différent')
        parts.extend(r['z'] for r in rows)
        print(len(parts),'altitudes chargées',flush=True)
    z=np.array(parts)
    if not altitude_valide(z).all():raise ValueError('Altitude RGE ALTI non renseignée')
    write_npz('bordures',indices=ids,z=z[inv])
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    bordures(parser.parse_args().fetch)

