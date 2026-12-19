"""Mesures distribuées par composante de surface d'eau. Lambert 93, hauteurs NGF IGN69."""
import os
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','GDAL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
from pathlib import Path
import math
import argparse
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.windows import Window
from rasterio.features import rasterize
from rasterio.transform import from_origin
import pyogrio.raw as ogr
import shapely as sh
from sources import ROOT,DATA,OUT,DEM,RGE,BORDER,PILOT,read,save,write,sha,fetch

CC=Transformer.from_crs(2154,3946,always_xy=True)
REFERENCE=OUT/'contours.json'
SEEDS=OUT/'echantillons.npz'

def regions():
    raw=read(REFERENCE)
    return [(v,sh.from_wkb(bytes.fromhex(v['wkb']))) for v in raw]

def geoms():
    meta,_,wkb,values=ogr.read('/vsigzip/'+(DATA/'surfaces.geojson.gz').as_posix(),columns=['gid','type_surface','typesurfdet'])
    if meta['crs']!='EPSG:2154':raise ValueError(meta['crs'])
    geoms=sh.force_2d(sh.from_wkb(wkb))
    count=0
    areas=0
    for g,gid,kind,detail in zip(geoms,*values):
        if not g.is_valid:raise ValueError(gid)
        for i,part in enumerate(sh.get_parts(g)):
            # Le WFS densifie les segments droits à une vingtaine de cm. Garder les courbes et les îles.
            tol=min(.07,math.sqrt(part.area)*.002)
            simple=part.simplify(tol,preserve_topology=True)
            count+=1
            areas+=part.area
            yield dict(gid=int(gid),piece=i,id=f'{gid}-{i}',type=kind,detail=detail,
                       aire=part.area,aire_reduite=simple.area,points=len(sh.get_coordinates(part)),
                       wkb=sh.to_wkb(simple,hex=True)),simple
    print(count,'composantes',areas,'m²',flush=True)

def points(g):
    a,b,c,d=g.bounds
    step=5. if g.area>270000 else 2. if g.area>15000 else 1. if g.area>2500 else .5
    # Entiers à multiples fixes pour la reproductibilité, coins sud-ouest en mètres projetés.
    sample=[]
    for y0 in np.arange(math.floor(b/step)*step,d,step*700):
        nrows=min(700,math.ceil((d-y0)/step))
        y1=y0+step*nrows
        x0=math.floor(a/step)*step
        ncols=math.ceil((c-x0)/step)
        r,cx=np.nonzero(rasterize([(g,1)],out_shape=(nrows,ncols),transform=from_origin(x0,y1,step,step),dtype='uint8'))
        sample.append(np.c_[x0+(cx+.5)*step,y1-(r+.5)*step])
    xy=np.concatenate(sample)
    if len(xy)<5:
        pt=g.representative_point()
        xy=np.vstack([xy,[[pt.x,pt.y]]])
    if step==5.:
        # L'Yzeron et plusieurs petits affluents appartiennent au même polygone que le fleuve.
        # Densifier leurs tronçons étroits, qui passeraient entre les mailles de 5 m.
        from scipy.spatial import cKDTree
        tree=cKDTree(xy)
        edge=sh.orient_polygons(g)
        sh.prepare(edge)
        extra=[]
        for ring in [edge.exterior,*edge.interiors]:
            p=sh.get_coordinates(sh.segmentize(ring,1.5))
            tangent=np.diff(p,axis=0)
            center=(p[1:]+p[:-1])*.5
            length=np.linalg.norm(tangent,axis=1)
            need=(tree.query(center,workers=1)[0]>3.7)&(length>.05)
            if not np.any(need):continue
            tangent=tangent[need]/length[need,None]
            loc=center[need]+np.c_[-tangent[:,1],tangent[:,0]]*.7
            valid=sh.contains_xy(edge,*loc.T)
            if np.any(valid):extra.append(loc[valid])
        if extra:xy=np.vstack([xy,*extra])
    # La densité d'échantillonnage reste indépendante des limites du maillage.
    return xy

def sample_grid(ds,xy,proj=False):
    x,y=CC.transform(*xy.T) if proj else xy.T
    i,j=(~ds.transform)*(x,y)
    i,j=np.floor(i).astype('int32'),np.floor(j).astype('int32')
    valid=(i>=0)&(j>=0)&(i<ds.width)&(j<ds.height)
    heights=np.full(len(x),np.nan,dtype='float32')
    wh,ww=ds.block_shapes[0]
    nx=math.ceil(ds.width/ww)
    idx=(j//wh)*nx+i//ww
    order=np.where(valid)[0]
    order=order[np.argsort(idx[order])]
    if not len(order):return heights
    for ks in np.split(order,np.where(np.diff(idx[order]))[0]+1):
        block=idx[ks[0]]
        left=int(block%nx)*ww
        top=int(block//nx)*wh
        data=ds.read(1,window=Window(left,top,min(ww,ds.width-left),min(wh,ds.height-top)))
        heights[ks]=data[j[ks]-top,i[ks]-left]
    heights[(heights<=100)|(heights>800)]=np.nan
    return heights

def mesure():
    fetch('surfaces',False)
    rows=[]
    samples=[]
    for item,g in geoms():
        xy=points(g)
        rows.append(item)
        samples.append(xy)
    save(REFERENCE,rows)
    offsets=np.cumsum([0]+[len(x) for x in samples])
    xy=np.concatenate(samples)
    del samples
    print('Échantillons',xy.shape,flush=True)
    with rasterio.Env(GDAL_CACHEMAX=100_000_000),rasterio.open(DEM)as ds,rasterio.open(RGE)as coarse:
        if ds.crs.to_epsg()!=3946 or ds.res!=(.5,.5) or coarse.crs.to_epsg()!=2154:raise ValueError('SCR')
        z=sample_grid(ds,xy,True)
        z_rge=sample_grid(coarse,xy,False)
    tmp=SEEDS.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,offsets=offsets,xy=xy,z=z,z_rge=z_rge)
    tmp.replace(SEEDS)
    stats=[]
    for row,start,end in zip(rows,offsets[:-1],offsets[1:]):
        z1=z[start:end];z2=z_rge[start:end]
        item={k:v for k,v in row.items()if k not in ('wkb','points')}
        def summary(h):
            valid=h[np.isfinite(h)]
            q=[float(x)for x in np.round(np.percentile(valid,[1,5,20,50,80,95,99]),3)] if len(valid) else []
            return dict(valid=len(valid),count=len(h),p01_p05_p20_p50_p80_p95_p99=q)
        item['mnt']=summary(z1);item['ign']=summary(z2)
        stats.append(item)
        if row['aire']>45000:
            print(row['id'],int(row['aire']),item['mnt'],item['ign'],flush=True)
    save(OUT/'mesures.json',stats)

if __name__=='__main__':mesure()
