"""Reduce only vegetation returns to a local canopy raster, in Lambert 93 / IGN69.

Requires the unaltered 2023 survey tiles already acquired by Outils/releves.
Writes height ASL, not relative canopy height, at 0.25 m per cell.
"""
import numpy as np
import laspy
from pyproj import Transformer
import rasterio
from rasterio.transform import from_origin
from sources import ROOT, BBOX, BUFFER, CACHE, save_json

def build(cell=.25):
    CACHE.mkdir(parents=True,exist_ok=True)
    out=CACHE/'cime.tif'
    lo,bot,hi,top=np.asarray(BBOX)+np.array([-1,-1,1,1])*BUFFER
    shape=(round((top-bot)/cell),round((hi-lo)/cell))
    m=np.zeros(shape,dtype=np.float32)
    tf=Transformer.from_crs(3946,2154,always_xy=True)
    records=[]
    for src in sorted((ROOT/'Donnees'/'releves').glob('*.laz')):
        count=total=0
        with laspy.open(src,laz_backend=laspy.LazBackend.Lazrs) as f:
            if f.header.parse_crs().to_epsg()!=3946: raise ValueError(f'Unexpected tile CRS {src}')
            xmin,ymin,xmax,ymax=tf.transform_bounds(*f.header.mins[:2],*f.header.maxs[:2])
            if xmin>hi or ymin>top or xmax<lo or ymax<bot: continue
            for cloud in f.chunk_iterator(1_000_000):
                total+=len(cloud)
                c=np.asarray(cloud.classification)
                # Grand Lyon 2023 classification is specific. Class 8 is high canopy.
                select=(c==4)|(c==5)|(c==8)
                if not select.any(): continue
                x,y=tf.transform(np.asarray(cloud.x[select]),np.asarray(cloud.y[select]))
                z=np.asarray(cloud.z[select],dtype=np.float32)
                yy=np.floor((top-y)/cell).astype(np.int32)
                xx=np.floor((x-lo)/cell).astype(np.int32)
                valid=(yy>=0)&(xx>=0)&(yy<shape[0])&(xx<shape[1])&(z>140)&(z<600)
                np.maximum.at(m,(yy[valid],xx[valid]),z[valid])
                count+=int(valid.sum())
            if total!=f.header.point_count: raise ValueError('incomplete LAZ')
        records.append(dict(name=src.name,raw_points=total,selected=count))
        print(src.name,count,flush=True)
    if not records or np.count_nonzero(m)<10000: raise ValueError('Missing source cloud or empty canopy')
    tmp=out.with_suffix('.tmp.tif')
    with rasterio.open(tmp,'w',driver='GTiff',width=shape[1],height=shape[0],count=1,
          dtype='float32',crs='EPSG:2154',transform=from_origin(lo,top,cell,cell),nodata=0,
          tiled=True,compress='deflate',predictor=3) as f:
        f.write(m,1)
        f.update_tags(SOURCE='Métropole de Lyon – LiDAR 2023',VERTICAL='NGF IGN69',CLASSES='4 5 8')
    tmp.replace(out)
    save_json(CACHE/'cime.json',dict(tiles=records,cell_m=cell,bounds=[int(lo),int(bot),int(hi),int(top)],
        points=sum(r['selected'] for r in records),covered_cells=int(np.count_nonzero(m))),indent=2)
    print(out,m.shape,int(np.count_nonzero(m)),float(m.max()))
if __name__=='__main__': build()

