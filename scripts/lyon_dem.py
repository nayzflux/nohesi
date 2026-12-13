"""Sample IGN terrain and refine central Lyon with the Métropole's LiDAR grids."""
from lyon_sources import *
import numpy as np
import os
import rasterio
from scipy.ndimage import map_coordinates
to_l93=Transformer.from_crs(4326,2154,always_xy=True)

def read_grid(filename):
    cache=filename.with_suffix('.npy')
    if not cache.exists():
        a=np.loadtxt(filename,skiprows=6,dtype=np.float32)
        assert a.shape==(1000,1000)
        np.save(cache,a)
    return np.load(cache)

shared=Path(os.environ.get('LYON_LIDAR','F:/lyon-lidar'))
def terrain():
    fn=root/'terrain-shared.npy'
    if not fn.exists():
        # Mosaic in Lambert 93 at 5m. Sample the shared CRAIG raster where available.
        low=np.zeros((4000,5000),dtype=np.float32)
        for f in root.glob('RGEALTI_FXX*.asc'):
            x,y=map(int,f.stem.split('_')[2:4])
            i,j=(6530-y)*200,(x-830)*200
            if 0<=i<4000 and 0<=j<5000: low[i:i+1000,j:j+1000]=read_grid(f)
        with rasterio.open(shared/'mnt_1m.tif') as dataset:
            high=dataset.read(1)
            box=dataset.bounds
            assert dataset.res==(1,1)
        grid=np.empty((6721,6481),dtype=np.float32)
        for row in range(0,len(grid),64):
            z,x=np.mgrid[row:min(row+64,len(grid)),:6481]*2-5760
            east,north=to_l93.transform(4.83365+x/77800,45.7578-z/111140)
            base=map_coordinates(low,[(6530000-north)/5,(east-830000)/5],order=1)
            fine=map_coordinates(high,[box.top-north-.5,east-box.left-.5],order=1)
            grid[row:row+64]=np.where(fine>150,fine,base)
        assert grid.min()>140 and grid.max()<500,(grid.min(),grid.max())
        np.save(fn,grid)
    return np.load(fn)


def surveyed_terrain():
    """Reconcile the MNT with class 2, especially outside its 1m coverage.

    The laser samples below trees, beside a bridge or on a sharp bank may
    reflect a different surface. Require a coherent neighbourhood. Never
    overwrite a metre-scale step just because the scan disagrees with it.
    """
    from lyon_profiles import cloud_blocks,window
    import warnings
    source=shared/'survey-1m'
    files=list(source.glob('????-?????.npz'))
    if not files:
        return terrain()
    cache=root/'survey-accepted.npy'
    newest=max(p.stat().st_mtime for p in [*files,Path(__file__),root/'terrain-shared.npy'])
    if cache.exists() and cache.stat().st_mtime>=newest:
        return np.load(cache)
    with rasterio.open(shared/'mnt_1m.tif') as ds:
        box=ds.bounds
    g=terrain()
    checked=updated=outliers=0
    for row in range(0,6721,384):
        z,x=np.mgrid[row:min(row+384,6721):2,0:6481:2].reshape(2,-1)
        a,b=x*2-5760,z*2-5760
        for pos,cloud,i,j in cloud_blocks(a,b):
            samples=window(cloud[0],i,j)
            with warnings.catch_warnings():
                warnings.filterwarnings('ignore','All-NaN slice encountered')
                median=np.nanmedian(samples,axis=1)
            consistent=np.sum(np.abs(samples-median[:,None])<.31,axis=1)>=5
            checked+=int(consistent.sum())
            X=x[pos]
            Z=z[pos]
            diff=median-g[Z,X]
            e,n=to_l93.transform(4.83365+a[pos]/77800,45.7578-b[pos]/111140)
            coarse=(e<box.left)|(e>box.right)|(n<box.bottom)|(n>box.top)
            keep=consistent & (np.abs(diff)>.11)&(np.abs(diff)<np.where(coarse,5,1.3))
            outliers+=int((consistent & (np.abs(diff)>=np.where(coarse,5,1.3))).sum())
            updated+=int(keep.sum())
            g[Z[keep],X[keep]]+=diff[keep]*np.where(coarse[keep],.94,.60)
    print('Terrain check',len(files),'cells',checked,'observations',updated,'refined',outliers,'divergent',flush=True)
    np.save(cache,g)
    return g
if __name__=='__main__':
    a=terrain()
    print(a.min(),a.max(),a[2880,2880])
