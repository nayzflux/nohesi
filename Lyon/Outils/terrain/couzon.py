"""Contrôle du terrain sur deux fronts de taille à partir de retours LiDAR de classe 2."""
import argparse
import json
from pathlib import Path
import sys
import laspy
import numpy as np
from pyproj import Transformer

from relief import ROOT,CACHE
from construire import save

D=ROOT/'Donnees'/'terrain'
DEST=D/'couzon'
INDEX=D/'couzon.wfs.json'
LOCK=Path(__file__).with_name('couzon.lock.json')
NAMES=('18410_51845','18420_51855')
EXTENT='841200,6529100,842050,6530200,EPSG:2154'
WFS_LAYER='ima_gestion_images.imamnt2023laz500mcc46'
BOXES=[(841327.,6529241.),(841901.,6530073.)]

def acquire(online=False):
    sys.path.insert(0,str(ROOT/'Outils'/'releves'))
    from collecte import WFS,client,get_json,telecharger,valide_entete,somme
    pinned=json.loads(LOCK.read_bytes()) if LOCK.exists() else {}
    DEST.mkdir(parents=True,exist_ok=True)
    total=0
    with client() as http:
        if not INDEX.exists():
            if not online:
                raise FileNotFoundError('Index local des fronts de taille absent')
            req=dict(SERVICE='WFS', VERSION='2.0.0', request='GetFeature',
                     typename='metropole-de-lyon:'+WFS_LAYER,outputFormat='application/json',
                     SRSNAME='EPSG:2154',bbox=EXTENT,count=32)
            save(INDEX,get_json(http,WFS,req))
        doc=json.loads(INDEX.read_bytes())
        features={f['properties']['nom']:f for f in doc['features']}
        for name in NAMES:
            feat=features[name]
            path=DEST/(name+'.laz')
            ij=tuple(map(int,name.split('_')))
            props=feat['properties']
            addr=props['url'].strip()
            if addr!='https://data.grandlyon.com/files/grandlyon/imagerie/mnt2023/lidar/laz/'+path.name:
                raise ValueError(f'URL inattendue {name}')
            if not path.exists():
                if not online:
                    raise FileNotFoundError(f'Utiliser --fetch pour récupérer {name}')
                info=telecharger(http,path,dict(url=addr,feature_id=feat['id']),'nuage',ij,
                                 pinned,450_000_000-total)
                if info is None:
                    raise RuntimeError('Volume des dalles LiDAR supérieur au plafond')
            record=json.loads(path.with_suffix('.laz.json').read_bytes())
            if (somme(path)!=record['sha256'] or
                (path.name in pinned and record['sha256']!=pinned[path.name]['sha256'])):
                raise ValueError(f'Fichier modifié {name}')
            valide_entete(path,'nuage',ij)
            total+=path.stat().st_size
            print(path.name,path.stat().st_size,props.get('campagne_releve'),flush=True)

def samples():
    project=Transformer.from_crs(3946,2154,always_xy=True)
    for name,(x0,y0) in zip(NAMES,BOXES):
        with laspy.open(DEST/(name+'.laz'),laz_backend=laspy.LazBackend.Lazrs) as cloud:
            parts=[]
            for block in cloud.chunk_iterator(600000):
                select=np.asarray(block.classification)==2
                if not select.any():
                    continue
                x,y=project.transform(np.asarray(block.x)[select],np.asarray(block.y)[select])
                z=np.asarray(block.z)[select]
                inside=(abs(x-x0)<50)&(abs(y-y0)<50)&(z>100)&(z<800)
                if inside.any():
                    parts.append(np.column_stack([x[inside],y[inside],z[inside]]))
        if not parts:
            raise ValueError('Aucune mesure classe 2')
        yield name,np.vstack(parts)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--fetch',action='store_true')
    acquire(args.parse_args().fetch)
    for key,p in samples():
        print(key,len(p),'points sol',p.min(0),p.max(0),flush=True)
