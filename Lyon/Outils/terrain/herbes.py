"""Appuis proches de végétation basse réellement classés dans les LAZ 2023."""
import json
from pathlib import Path
import numpy as np
import rasterio as rio
from rasterio.transform import from_origin
import laspy
from pyproj import Transformer
from relief import ROOT,CACHE
from sources_sol import PILOT
from construire import save

OUTPUT=CACHE/'vegetation_basse.tif'
def build():
    if OUTPUT.exists():
        return
    x,y,x1,y1=PILOT
    count=np.zeros(((y1-y)*4,(x1-x)*4),'uint32')
    project=Transformer.from_crs(3946,2154,always_xy=True)
    records=[]
    for src in sorted((ROOT/'Donnees'/'releves').glob('*.laz')):
        with laspy.open(src,laz_backend=laspy.LazBackend.Lazrs) as cloud:
            if cloud.header.parse_crs().to_epsg()!=3946:
                raise ValueError(f'Projection inattendue {src}')
            xmin,ymin,xmax,ymax=project.transform_bounds(*cloud.header.mins[:2],*cloud.header.maxs[:2])
            if xmin>=x1 or xmax<=x or ymin>=y1 or ymax<=y:
                continue
            n=0
            samples=0
            for batch in cloud.chunk_iterator(700_000):
                n+=len(batch)
                subset=np.asarray(batch.classification)==3
                if not subset.any():
                    continue
                east,north=project.transform(np.asarray(batch.x)[subset],np.asarray(batch.y)[subset])
                col=np.floor((east-x)*4).astype('int32')
                row=np.floor((y1-north)*4).astype('int32')
                valid=(col>=0)&(row>=0)&(col<count.shape[1])&(row<count.shape[0])
                np.add.at(count,(row[valid],col[valid]),1)
                samples+=int(valid.sum())
            if cloud.header.point_count!=n:
                raise ValueError(f'Lecture LAZ incomplète {src}')
        records.append(dict(name=src.name,total=n,selected=samples))
        print(src.name,samples,flush=True)
    if len(records)<12 or count.sum()<5000 or count.max()>65535:
        raise ValueError('Contrôler le contenu des relevés de végétation')
    tmp=OUTPUT.with_suffix('.partial.tif')
    with rio.open(tmp,'w',driver='GTiff',width=count.shape[1],height=count.shape[0],count=1,
                  dtype='uint16',crs='EPSG:2154',transform=from_origin(x,y1,.25,.25),
                  tiled=True,compress='ZSTD',zstd_level=3) as ds:
        ds.write(count.astype('uint16'),1)
        ds.update_tags(source='Métropole de Lyon / CRAIG, LiDAR 2023, Licence Ouverte 2.0',
                       unit='nombre de retours de classe 3 dans la cellule de 25 cm')
    tmp.replace(OUTPUT)
    save(OUTPUT.with_suffix('.json'),dict(bbox=PILOT,tiles=records,pixels=int((count>0).sum()),
        points=int(count.sum()),source='https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon'))
    print('Retours de végétation basse',int(count.sum()))

if __name__=='__main__':
    build()
