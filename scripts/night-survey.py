"""Relative night lighting over streets, Métropole de Lyon, Licence Ouverte 2.0.

https://www.data.gouv.fr/datasets/orthophoto-nocturne-2023-debut-de-nuit-de-la-metropole-de-lyon
https://www.data.gouv.fr/datasets/orthophoto-nocturne-2023-milieu-de-nuit-de-la-metropole-de-lyon
Orthophotos CC46, 25 cm RGB, 14 and 15 February 2023.
Run from the root with --fetch once. No photograph is copied to the game.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import zlib
import base64

sys.path.insert(0,'.geo/lib')
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.windows import Window

root=Path('F:/lyon-work/night')
url='https://data.grandlyon.com/files/grandlyon/imagerie/2023/ortho_nocturne/Ortholuminoplan_2023_vol{}_CC46.tif'
hashes=['2da3db8962ee37ae8a7af083bbd955016d1df9e3b51df7332768768b92fddb0a',
        '4b6897df0f88d5e6c3f572b495df1e6a419326f82f9ca2f4090b71a97cbe63b8']


def acquire(flight,fetch):
    path=root/f'night{flight}.tif'
    if fetch and not path.exists():
        root.mkdir(exist_ok=True,parents=True)
        subprocess.run(['curl','-fsSL','--max-filesize','300000000','--max-time','180',
                        url.format(flight),'-o',str(path)],check=True)
    digest=sha256()
    with path.open('rb') as f:
        while chunk:=f.read(1<<20): digest.update(chunk)
    if digest.hexdigest()!=hashes[flight-1]:
        raise ValueError(f'Unexpected file {path}')
    return path


def measure(path,e,n):
    # Sort by disk block and average a metre of pavement around each
    # location, avoiding thousands of individual GDAL reads.
    with rasterio.open(path) as src:
        assert src.crs.to_epsg()==3946 and src.res==(.25,.25)
        c,r=~src.transform*(e,n)
        col,row=np.floor(c).astype('i'),np.floor(r).astype('i')
        blocks=row//512*1000+col//512
        order=np.argsort(blocks)
        rgb=np.empty((len(e),3),np.float32)
        d=np.arange(-2,3)
        cuts=np.flatnonzero(np.diff(blocks[order]))+1
        for indices in np.split(order,cuts):
            x0,y0=col[indices].min()-2,row[indices].min()-2
            w,h=col[indices].max()-x0+3,row[indices].max()-y0+3
            patch=src.read(window=Window(x0,y0,w,h))
            values=patch[:,(row[indices]-y0)[:,None,None]+d[:,None],
                          (col[indices]-x0)[:,None,None]+d]
            rgb[indices]=values.mean(axis=(2,3)).T
        return rgb


def survey(fetch):
    source=json.loads(subprocess.check_output(['node','scripts/night-lamps.mjs']))
    coords=np.array([p[:2] for p in source['points']])
    cells=np.array([p[2:]+[np.nan]*(26-len(p)) for p in source['points']]).reshape(-1,12,2)
    valid=np.isfinite(cells[:,:,0])
    x,z=cells[valid].T
    e,n=Transformer.from_crs(4326,3946,always_xy=True).transform(4.83365+x/77800,45.7578-z/111140)
    flights=[]
    print(source['total'],'lamps;',len(coords),'visible road candidates;',len(e),'samples',flush=True)
    for flight in [1,2]:
        rgb=measure(acquire(flight,fetch),e,n)
        print(flight,np.percentile(rgb,[2,5,20,50,80,95,98,99],axis=0),flush=True)
        field=np.full((*valid.shape,3),np.nan,dtype='f')
        field[valid]=rgb
        flights.append(field)
    return coords,np.array(flights)


def compile_survey(coords,rgb):
    # Correct for the different exposure and dark colour cast of each pass.
    # Medians suppress headlights, retro-reflective road paint and hot pixels.
    signal=rgb.astype(float)-np.nanpercentile(rgb,5,axis=(1,2),keepdims=True)
    levels=signal@np.array([.36,.54,.10])
    med=np.nanmedian(signal,axis=2)
    light=med@np.array([.36,.54,.10])
    paired=(levels[0]>4)&(levels[1]>3)
    good=(paired.sum(axis=1)>=5)&(light[0]>7)&(light[1]>5)
    good&=(light[1]>.45*light[0])&(light[1]<1.7*light[0])
    # Relative blue/red is a warmth proxy, not a colour temperature. Compare
    # the two flights on their own interdecile scales to reject changing light.
    hue=(med[:,:,2]+1)/np.maximum(med[:,:,0]+1,1)
    good&=np.all((hue>.025)&(hue<1.6),axis=0)
    good&=np.all(np.abs(med[:,:,0]-med[:,:,1])<light*1.05,axis=0)
    def normalise(a):
        low,high=np.percentile(a[:,good],[10,90],axis=1)
        return (a-low[:,None])/(high-low)[:,None]
    tint=normalise(hue)
    good&=np.abs(tint[0]-tint[1])<.42
    # Quantise only stable lamps. Coordinates have one metre resolution.
    # Six hues and nine power levels keep the original visual palette.
    colour=np.rint(np.clip(tint.mean(axis=0),0,1)*5).astype(int)
    power=np.rint(np.clip(normalise(np.log1p(np.maximum(light,0))).mean(axis=0),0,1)*8).astype(int)
    lamps={}
    for (x,z),c,b in zip(np.rint(coords[good]).astype(int),colour[good],power[good]):
        code=int(c*9+b)
        key=int(x*16384+z)
        if key in lamps and lamps[key]!=code:
            lamps[key]=None
        else:
            lamps[key]=code
    previous=0
    values=[]
    for key,code in sorted(lamps.items()):
        if code is None: continue
        values.extend([key-previous,code])
        previous=key
    packed=base64.b64encode(zlib.compress(json.dumps(values,separators=(',',':')).encode(),9)).decode()
    print(len(values)//2,'stable anchors;',len(packed),'encoded bytes')
    print('tint histogram',np.bincount(colour[good]),'power histogram',np.bincount(power[good]))
    header='// Métropole de Lyon, Orthophotos nocturnes 2023, Licence Ouverte 2.0. See scripts/night-survey.py\n'
    Path('src/map/night-survey.js').write_text(header+'export default "'+packed+'"\n',encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--cached',action='store_true')
    args=parser.parse_args()
    cache=Path('.geo/night-readings.npz')
    if not args.cached:
        coords,rgb=survey(args.fetch)
        np.savez_compressed(cache,coords=coords,rgb=rgb)
    else:
        raw=np.load(cache)
        coords,rgb=raw['coords'],raw['rgb']
    compile_survey(coords,rgb)
