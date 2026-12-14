"""Screen low vegetation in the Métropole's ODbL 2018 1 m raster.

Arnaud Bellec & Thomas Boutreux (2021), Labex IMU / École Urbaine de Lyon.
Cross-check with the existing CRAIG 2023 ground, surface and laser classes.
Emit only candidate centres; scripts/canopy-fit.mjs checks the final scene.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import pickle
import sys

sys.path.insert(0,'.geo/lib')
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from scipy import ndimage as ndi
import shapely as geo
from canopy_sources import CACHE, RASTER_FILE

LAS=Path(os.environ.get('LYON_LIDAR','F:/lyon-lidar'))
CC46=Transformer.from_crs(2154,3946,always_xy=True)
WGS=Transformer.from_crs(2154,4326,always_xy=True)


def strata(grid,e,n):
    """Nearest classified pixel at each 2023 laser-cell centre.

    Interpolate CC46 from three points of the 500 m tile to avoid hundreds
    of millions of CRS evaluations. This short baseline has mm-scale error.
    """
    a,b=CC46.transform(e+.5,n-.5)
    c,d=CC46.transform(e+499.5,n-.5)
    u,v=CC46.transform(e+.5,n-499.5)
    x=np.arange(500)/499
    s=a+(c-a)*x+(u-a)*x[:,None]
    t=b+(d-b)*x+(v-b)*x[:,None]
    row=(grid.bounds.top-t).astype(int)
    col=(s-grid.bounds.left).astype(int)
    r0,c0=row.min(),col.min()
    win=((r0,row.max()+1),(c0,col.max()+1))
    return grid.read(1,window=win)[row-r0,col-c0]


def candidates(path,grid,terrain,surface,counts):
    e,n=(int(v)*100 for v in path.stem.split('-'))
    layer=strata(grid,e,n)
    low=(layer>=1)&(layer<=3)
    if not low.any():
        return
    win=from_bounds(e,n-500,e+500,n,terrain.transform)
    def raster(src):
        return src.read(1,window=win,boundless=True,out_shape=(500,500),
                        resampling=Resampling.bilinear)
    base=raster(terrain)
    relief=raster(surface)-base
    with np.load(path) as src:
        ground,deck,roof,plants,water=src['layers']
    # Keep only ground-connected vegetation, away from classified roofs,
    # water, steep edges and overhead structures. A car in the surface
    # model is not independent evidence for a shrub.
    plant=plants*.01-base
    valid=(base>130)&(base<480)&(ground>0)&(np.abs(ground*.01-base)<.53)
    valid &= ndi.maximum_filter((roof>0)|(water>0),size=3)==0
    valid &= (deck==0)|(deck*.01-base<.6)
    valid &= ndi.maximum_filter(base,size=3)-ndi.minimum_filter(base,size=3)<1.07
    meadow=valid&(layer==1)&(relief>.1)&(relief<.62)&(plant<.78)
    woody=valid&((layer==2)|(layer==3))&(plant>.42)&(plant<3.65)&(relief>.28)&(relief<3.9)
    # survey-1m contains LAS classes 4/5/8; class 3 low vegetation was
    # dropped. Recover only contiguous low patches already classified
    # as bushes and still elevated in 2023, clear of class 1 objects.
    hedge=(layer==2)&valid&(relief>.44)&(relief<1.38)&(deck==0)&(plant<1.5)
    woody |= hedge&(ndi.uniform_filter(hedge.astype('f'),3)>.42)
    # Require nearby evidence from the same layer. Put herb clumps along
    # rough borders, leaving the middle of mown parks and pitches clear.
    density=ndi.uniform_filter(woody.astype('f'),3)
    shade=ndi.uniform_filter((((layer==4)|(layer==5))&(plant>4)).astype('f'),15)
    edge=ndi.uniform_filter(woody.astype('f'),11)
    herb=meadow&((edge>.045)|(shade>.19))&(ndi.uniform_filter(meadow.astype('f'),3)>.32)
    bush=woody&(density>.43)
    counts['lowPixels']+=int(low.sum())
    counts['herbPixels']+=int(herb.sum())
    counts['woodyPixels']+=int(bush.sum())
    # One well-supported centre per neighbourhood. Break equal scores
    # deterministically and independently of the order tiles are read.
    noise=np.random.default_rng(e+n).random(low.shape,dtype=np.float32)
    score=np.where(bush,1+density*.48+noise*.54,
                   np.where(herb,.26+noise*.62,0))
    rows,cols=np.nonzero((score>0)&(score==ndi.maximum_filter(score,13)))
    if not len(rows):
        return
    select=(rows,cols)
    lon,lat=WGS.transform(e+cols+.5,n-rows-.5)
    x=np.rint((lon-4.83365)*778000)
    z=np.rint((45.7578-lat)*1111400)
    keep=(x>=-57600)&(x<72000)&(z>=-57600)&(z<76800)
    grassy=herb[select]
    laser=np.where(plant[select]>.4,plant[select],relief[select])
    h=np.where(grassy,np.clip(relief[select],.16,.41),
               np.clip(laser*.64+relief[select]*.36,.42,2.85))
    # 1 herb, 2 bush, 3 shrub. The contemporary height decides which
    # woody layer to draw where the sites changed since the 2018 map.
    kind=np.where(grassy,1,np.where(h<1.5,2,3))
    # Principal direction and elongation of a short hedgerow. The data
    # stays discrete and cheap to decode: 8 possible axes, no textures.
    yy,xx=np.mgrid[-2:3,-2:3]
    cover=np.pad(woody,2)[rows[:,None,None]+yy+2,cols[:,None,None]+xx+2]
    c=(cover*(xx*xx-yy*yy)).sum(axis=(1,2))
    s=(cover*(2*xx*yy)).sum(axis=(1,2))
    yaw=np.rint(np.arctan2(s,c)*(4/np.pi)).astype(int)%8
    direction=np.where(np.hypot(s,c)>11,yaw+1,0)
    priority=np.rint(score[select]*100)
    return np.column_stack((x,z,kind,np.rint(h*10),direction,shade[select]>.17,priority,
                            np.rint(base[select]*10)))[keep].astype('<i4')


def exclude(data):
    # Apply one spatial index over the whole scene so neighbouring tile
    # edges and long paths cannot introduce duplicate rows or cut trails.
    lines=[]
    widths=[]
    for kind,line,width,bridge,_ in pickle.loads(Path('.geo/paths.pkl').read_bytes()):
        if bridge:
            continue
        typical={'rail':3.2,'tram':3.2,'cycleway':2.7,'steps':2.45,'pedestrian':4,
                 'retaining_wall':.35,'quay':.35}.get(kind,1.75)
        lines.append(line)
        widths.append((width or typical)/2)
    tree=geo.STRtree(lines)
    widths=np.asarray(widths)
    keep=np.ones(len(data),bool)
    for start in range(0,len(data),10000):
        d=data[start:start+10000]
        pts=geo.points(d[:,:2]*.1)
        i,j=tree.query(pts,predicate='dwithin',distance=9)
        dist=geo.distance(pts[i],tree.geometries[j])
        blocked=dist<widths[j]+np.choose(d[i,2],[0,.79,1.45,1.95])
        keep[start+i[blocked]]=False
    return data[keep]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles', nargs='+')
    args=parser.parse_args()
    paths=sorted((LAS/'survey-1m').glob('*.npz'))
    if args.tiles:
        paths=[p for p in paths if p.stem in args.tiles]
    results=[]
    counts=Counter()
    with rasterio.open(RASTER_FILE) as grid,rasterio.open(LAS/'mnt_1m.tif') as base, \
            rasterio.open(LAS/'mns_1m.tif') as surface:
        if (grid.crs.to_epsg()!=3946 or grid.res!=(1.,1.) or base.crs.to_epsg()!=2154
                or surface.crs!=base.crs or surface.transform!=base.transform):
            raise ValueError('Unexpected elevation or vegetation grid')
        for i,path in enumerate(paths,1):
            group=candidates(path,grid,base,surface,counts)
            if group is not None:
                results.append(group)
            if i%100==0:
                print(i,'/',len(paths),sum(map(len,results)),flush=True)
    if not results:
        raise ValueError('No matching laser tiles')
    table=np.concatenate(results)
    filtered=exclude(table)
    label='strata-partial' if args.tiles else 'strata'
    filtered.tofile(CACHE/(label+'.i32'))
    report=dict(counts,cells=len(paths),candidates=len(table),clearOfPaths=len(filtered),
                kinds=np.bincount(filtered[:,2]).tolist())
    (CACHE/(label+'.json')).write_text(json.dumps(report,indent=2))
    print(report)


if __name__=='__main__':
    main()
