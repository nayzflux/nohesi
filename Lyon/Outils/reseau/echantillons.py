"""Échantillonnage bilinéaire du MNT CC46 aux sommets des axes Lambert 93."""
from hashlib import sha256
import json
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.windows import Window

from collecte import C,D
from relief import NAME
from geometrie import axe, altitude_valide, write_npz

def mnt(f,xy):
    # Le pixel (0,0) commence au coin haut-gauche. Les observations sont centrées sur le pixel.
    tx=Transformer.from_crs(2154,f.crs,always_xy=True)
    x,y=tx.transform(*xy.T)
    col,row=(~f.transform)*(x,y)
    col-=.5
    row-=.5
    j=np.floor(col).astype('i4')
    i=np.floor(row).astype('i4')
    fx=col-j
    fy=row-i
    valid=np.flatnonzero((j>=0)&(j+1<f.width)&(i>=0)&(i+1<f.height))
    # Les lectures sont ordonnées pour limiter les allers-retours sur le GeoTIFF tuilé.
    bh,bw=f.block_shapes[0]
    bh*=2
    bw*=2
    stride=(f.width+bw-1)//bw
    block=(i[valid]//bh)*stride+(j[valid]//bw)
    sort=np.argsort(block,kind='stable')
    cells=block[sort]
    order=valid[sort]
    limits=np.r_[0,np.flatnonzero(np.diff(cells)!=0)+1,len(order)]
    z=np.full(len(xy),np.nan)
    for k,(b,e) in enumerate(zip(limits,limits[1:])):
        if b>=e:continue
        idx=order[b:e]
        r0,c0=divmod(int(cells[b]),stride)
        r0*=bh
        c0*=bw
        tile=f.read(1,window=Window(c0,r0,min(bw+1,f.width-c0),min(bh+1,f.height-r0)))
        ii=i[idx]-r0
        jj=j[idx]-c0
        dx=fx[idx]
        dy=fy[idx]
        value=np.zeros(len(idx))
        total=np.zeros(len(idx))
        for u,v,weight in ((0,0,(1-dx)*(1-dy)),(0,1,dx*(1-dy)),(1,0,(1-dx)*dy),(1,1,dx*dy)):
            obs=tile[ii+u,jj+v]
            ok=altitude_valide(obs)
            value[ok]+=weight[ok]*obs[ok]
            total[ok]+=weight[ok]
        ok=total>.5
        z[idx[ok]]=value[ok]/total[ok]
        if k%400==0:print('MNT',k+1,'/',len(limits)-1,flush=True)
    return z

def samples():
    a=axe()
    meta=json.loads((D/'MNT2023.meta.json').read_bytes())
    if (D/NAME).stat().st_size!=meta['bytes']:raise ValueError('MNT incomplet')
    sig=sha256(a['xy'].tobytes()+meta['sha256'].encode()).hexdigest()
    path=C/'sol.npz'
    prior=np.empty(0)
    if path.exists():
        with np.load(path,allow_pickle=False) as f:
            if str(f['signature'])==sig:
                print('Sommets MNT en cache')
                return
            test=f['z']
            if len(test)<len(a['xy']) and sha256(a['xy'][:len(test)].tobytes()+meta['sha256'].encode()).hexdigest()==str(f['signature']):
                prior=test
                print('Sommets MNT réutilisés',len(prior),flush=True)
    with rasterio.Env(GDAL_CACHEMAX=210*1024**2), rasterio.open(D/NAME) as src:
        if src.crs.to_epsg()!=3946 or src.res!=(.5,.5):raise ValueError('MNT inattendu')
        z=np.r_[prior,mnt(src,a['xy'][len(prior):])]
    print('MNT observations',np.isfinite(z).sum(),'/',len(z),'comparaison absolue IGN',np.nanpercentile(abs(z-a['z']),[50,75,90,95,99,100]),flush=True)
    write_npz('sol',signature=sig,z=z)

if __name__=='__main__':samples()
