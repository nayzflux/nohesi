"""Index géographique des empreintes et contrôle du calage indépendant WFS/MNT."""
from collections import Counter
import json, os, time
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
from pyproj import Transformer
import rasterio
from rasterio.windows import Window
from rasterio.enums import Resampling
import shapely as sh
from citydata import ROOT,CACHE,DATA,atomic_json,catalog

STAGE=CACHE/'secteurs'
MNT=ROOT/'Donnees'/'reseau'/'MNT2023_Altitude_50cm.tif'
SOL=ROOT/'Cache'/'releves'/'sol.tif'
TF=Transformer.from_crs(2154,3946,always_xy=True)

def describe(vals):
    v=np.asarray(vals)
    v=v[np.isfinite(v)]
    if not len(v):return {'n':0}
    p=np.percentile(v,[0,1,5,10,50,90,95,99,100])
    return dict(n=len(v),**dict(zip(('min','p01','p05','p10','median','p90','p95','p99','max'),np.round(p,3).tolist())))

def sample(img,geoms,projection=None,scale=1):
    xy,owners=sh.get_coordinates(geoms,return_index=True)
    x,y=xy.T
    if projection:x,y=projection.transform(x,y)
    col,row=~img.transform*(x,y)
    c=np.floor(col/scale).astype(int);r=np.floor(row/scale).astype(int)
    ok=(c>=0)&(r>=0)&(c<img.width//scale)&(r<img.height//scale)
    data=np.full(len(x),np.nan)
    if ok.any():
        i,j=c[ok].min(),r[ok].min()
        w,h=c[ok].max()-i+1,r[ok].max()-j+1
        if w*h>180_000_000:raise ValueError(f'Emprise inattendue {w} {h}')
        values=img.read(1,window=Window(i*scale,j*scale,w*scale,h*scale),out_shape=(h,w),resampling=Resampling.nearest)
        z=values[r[ok]-j,c[ok]-i]
        good=(z>100)&(z<850)
        data[np.flatnonzero(ok)[good]]=z[good]
    series=pd.Series(data)
    gr=series.groupby(owners)
    return np.column_stack((gr.quantile(.1),gr.median(),gr.quantile(.9)))

def main():
    cat=catalog()
    wfs={f['properties']['uid']:sh.geometry.shape(f['geometry']) for f in json.loads((DATA/'index.json').read_bytes())['features']}
    frames=[]
    all_stats=Counter()
    regions=[]
    start=time.monotonic()
    with rasterio.Env(GDAL_CACHEMAX=96*1024*1024),rasterio.open(MNT) as mnt, rasterio.open(SOL) as local:
        assert mnt.crs.to_epsg()==3946 and local.crs.to_epsg()==2154
        for uid,q in cat.items():
            folder=STAGE/uid
            manifest=json.loads((folder/'done.json').read_bytes())
            stats=manifest['stats']
            all_stats.update(stats)
            features=[]
            for tile in sorted(manifest['tiles']):
                features.extend(json.loads((folder/(tile+'.geojson')).read_bytes())['features'])
            if len(features)!=stats['objects']:raise ValueError(f'Perte d’objet {uid}')
            geo=sh.from_geojson([json.dumps(p['geometry'],separators=(',',':')) for p in features])
            if not sh.is_valid(geo).all():raise ValueError(f'Géométrie invalide {uid}')
            df=gpd.GeoDataFrame([p['properties'] for p in features],geometry=geo,crs=2154)
            df['height_m']=np.round(df.z_max-df.z_min,3)
            df['dist_sector_m']=np.round(sh.distance(sh.point_on_surface(geo),wfs[uid]),2)
            bounds=sh.total_bounds(geo)
            # Une fenêtre par commune dans l'aperçu à 2 m du MNT. Le pilote
            # dispose en plus du terrain local à 25 cm dérivé du lidar.
            metrics=sample(mnt,geo,TF,4)
            df['mnt_p10']=np.round(metrics[:,0],3)
            df['mnt_p50']=np.round(metrics[:,1],3)
            df['mnt_p90']=np.round(metrics[:,2],3)
            df['delta_mnt_p10']=np.round(df.z_min-df.mnt_p10,3)
            df['delta_mnt_p50']=np.round(df.z_min-df.mnt_p50,3)
            bbox=sh.box(*local.bounds)
            active=sh.intersects(geo,bbox)
            df['lidar_p10']=np.nan
            df['lidar_p50']=np.nan
            if np.any(active):
                pilot=sample(local,geo[active])
                df.loc[active,'lidar_p10']=np.round(pilot[:,0],3)
                df.loc[active,'lidar_p50']=np.round(pilot[:,1],3)
            df['delta_lidar_p10']=np.round(df.z_min-df.lidar_p10,3)
            df['delta_lidar_p50']=np.round(df.z_min-df.lidar_p50,3)
            frames.append(df)
            regions.append(dict(uid=uid,commune=q['libofficiel'],buildings=len(df),bounds=np.round(bounds,2).tolist(),
                                max_sector_offset_m=float(df['dist_sector_m'].max()),
                                delta_mnt_p10=describe(df.delta_mnt_p10),delta_mnt_p50=describe(df.delta_mnt_p50)))
            print(uid,len(df),regions[-1]['max_sector_offset_m'],regions[-1]['delta_mnt_p10'].get('median'),round(time.monotonic()-start,1),flush=True)
    rows=gpd.GeoDataFrame(pd.concat(frames,ignore_index=True),crs=2154)
    if not rows.building_id.is_unique:raise ValueError('Identifiants physiques dupliqués')
    report=dict(count=len(rows),unique_gml_ids=rows.gml_id.nunique(),stats=all_stats,
                heights=describe(rows.height_m),roof_max=describe(rows.z_max),base_min=describe(rows.z_min),
                distance_sector_m=describe(rows.dist_sector_m),
                delta_mnt_p10=describe(rows.delta_mnt_p10),delta_mnt_p50=describe(rows.delta_mnt_p50),
                delta_lidar_p10=describe(rows.delta_lidar_p10),delta_lidar_p50=describe(rows.delta_lidar_p50),
                above_terrain_p10_gt_30cm=int((rows.delta_mnt_p10>.30).sum()),
                above_terrain_p10_gt_1m=int((rows.delta_mnt_p10>1.).sum()),
                below_terrain_p10_gt_2m=int((rows.delta_mnt_p10< -2.).sum()),
                areas=regions)
    atomic_json(CACHE/'diagnostic.json',report)
    anomaly=rows[(rows.dist_sector_m>20)|(rows.delta_mnt_p10.abs()>2)|(rows.height_m>155)|(rows.height_m<.30)]
    anomaly.drop(columns='geometry').to_csv(CACHE/'batiments-a-verifier.csv',index=False,encoding='utf-8-sig')
    temp=CACHE/'empreintes.tmp.gpkg'
    pyogrio.write_dataframe(rows,temp,driver='GPKG',layer='batiments',promote_to_multi=True,layer_options={'SPATIAL_INDEX':'YES'})
    info=pyogrio.read_info(temp,layer='batiments')
    if info['features']!=len(rows) or info['crs']!='EPSG:2154':raise ValueError('GPKG incomplet')
    temp.replace(CACHE/'empreintes.gpkg')
    print({k:v for k,v in report.items() if k not in ('areas','stats')},flush=True)

if __name__=='__main__':main()

