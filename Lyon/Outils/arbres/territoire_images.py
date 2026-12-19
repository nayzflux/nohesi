"""Read local topography and orthophotos at a common one-metre footprint."""
from pathlib import Path
import numpy as np
import cv2,rasterio,pyogrio,shapely
from pyproj import Transformer
from rasterio.windows import Window
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from sources import ROOT,DATA,CACHE,BBOX,load
from territoire_sources import OUT

class Images:
    def __init__(self):
        self.map=Transformer.from_crs(2154,3946,always_xy=True)
        self.dem=rasterio.open(ROOT/'Donnees'/'reseau'/'MNT2023_Altitude_50cm.tif')
        self.regional=rasterio.open(OUT/'mns_2m.tif')
        self.central=rasterio.open(OUT/'mns_1m_centre.tif') if (OUT/'mns_1m_centre.tif').exists() else None
        self.rgb=rasterio.open(ROOT/'Donnees'/'terrain'/'Ortho2023_CC46_40cm.tif')
        for s in (self.dem,self.regional,self.central,self.rgb):
            if s:assert s.crs.to_epsg()==3946
    def close(self):
        for s in (self.dem,self.regional,self.central,self.rgb):
            if s:s.close()
    def transform(self,bounds):
        # Shared map from a sparse, precisely reprojected 64 m lattice.
        x0,y0,x1,y1=bounds; nx=x1-x0;ny=y1-y0
        # Samples lie at the lattice cell centres. Border coordinates are
        # linearly extrapolated before cv2.resize to retain exact centres.
        gx=max(3,round(nx/64));gy=max(3,round(ny/64))
        y,x=np.mgrid[-1:gy+1,-1:gx+1].astype(float)
        e,n=self.map.transform(x0+(x+.5)*nx/gx,y1-(y+.5)*ny/gy)
        # Interpolate local offsets and add back the analytical base grid.
        # This avoids losing centimetres to 32-bit image coordinates.
        ex=e-(x+.5)*nx/gx;ny0=n+(y+.5)*ny/gy
        def grid(a):
            padded=cv2.resize(a,(nx+2*round(nx/gx),ny+2*round(ny/gy)),interpolation=cv2.INTER_LINEAR)
            return padded[round(ny/gy):round(ny/gy)+ny,round(nx/gx):round(nx/gx)+nx]
        x=grid(ex)+np.arange(nx)[None,:]+.5
        y=grid(ny0)-np.arange(ny)[:,None]-.5
        return x,y
    @staticmethod
    def read(ds,x,y,dec=1):
        col=(x-ds.transform.c)/ds.transform.a
        row=(y-ds.transform.f)/ds.transform.e
        x0=int(np.floor(col.min()/dec))-2; x1=int(np.ceil(col.max()/dec))+2
        y0=int(np.floor(row.min()/dec))-2; y1=int(np.ceil(row.max()/dec))+2
        x0=max(0,x0);x1=min(ds.width//dec,x1)
        y0=max(0,y0);y1=min(ds.height//dec,y1)
        if x1<=x0 or y1<=y0:return np.zeros(x.shape,np.float32)
        sub=ds.read(window=Window(x0*dec,y0*dec,(x1-x0)*dec,(y1-y0)*dec),
             out_shape=(ds.count,y1-y0,x1-x0),resampling=Resampling.nearest)
        source=sub[0] if ds.count==1 else sub.transpose(1,2,0)
        return cv2.remap(source,np.float32(col/dec-x0-.5),np.float32(row/dec-y0-.5),cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT,borderValue=0)
    def read_all(self,bounds,colour=True):
        x,y=self.transform(bounds)
        dem=self.read(self.dem,x,y,2)
        central=self.central
        if central and y.min()>central.bounds.bottom+2 and y.max()<central.bounds.top-2:
            dsm=self.read(central,x,y)
        else:
            dsm=self.read(self.regional,x,y)
            if central and y.max()>central.bounds.bottom and y.min()<central.bounds.top:
                inside=(y>central.bounds.bottom+2)&(y<central.bounds.top-2)
                if inside.any():
                    highres=self.read(central,x,y)
                    dsm[inside]=highres[inside]
        rgb=self.read(self.rgb,x,y,2) if colour else None
        valid=(dsm>=130)&(dem>=130)&(dem<=830)&(dsm-dem<58.)
        height=np.where(valid,np.maximum(dsm-dem,0.),0.).astype(np.float32)
        return height,rgb,dem

def cosia(bounds):
    x,y,xm,ym=bounds
    root=ROOT/'Donnees'/'terrain'/'cosia'
    parts=[]
    for xx in range(x//10000,(xm-1)//10000+1):
        for yy in range(y//10000,(ym-1)//10000+1):
            path=root/f'D069_2023_{xx*10}_{yy*10+10}_vecto.gpkg'
            if not path.exists(): continue
            meta,_,wkb,attr=pyogrio.raw.read(path,columns=['numero'],bbox=tuple(bounds),where='numero IN (8,9)')
            assert meta['crs']=='EPSG:2154'
            if len(wkb):
                geos=shapely.from_wkb(wkb)
                parts.extend(zip(geos,attr[0]))
    return rasterize(parts,(ym-y,xm-x),transform=from_origin(x,ym,1.,1.),dtype='uint8') if parts else np.zeros((ym-y,xm-x),np.uint8)

