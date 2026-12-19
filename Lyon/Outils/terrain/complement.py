"""Complément strict des vides de hauteur par le RGE ALTI® 5 m publié par l'IGN."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from archives_ign import D,archive,check
from relief import CACHE

PRODUCT='RGEALTI_2-0_5M_ASC_LAMB93-IGN69_D069_2023-08-10'
ARCHIVE=D/(PRODUCT+'.7z')
MD5='aa82056829af389f73def26528417ced'
OUTPUT=CACHE/'rge_5m.tif'

def acquire(online=False):
    archive(ARCHIVE,'https://www.data.gouv.fr/datasets/rge-alti-r',
            'IGN RGE ALTI® 5 m, Rhône, livraison 10 août 2023',MD5,online,vertical='NGF-IGN69')

EXTRACT=D/'rge'
def extract():
    listing=subprocess.check_output(['tar','-t','-f',str(ARCHIVE)],text=True,encoding='utf-8',errors='replace')
    files=[]
    for path in listing.splitlines():
        p=Path(path)
        key=p.name
        if not (key.startswith('RGEALTI_FXX_') and key.endswith('_MNT_LAMB93_IGN69.asc')):
            continue
        if len(p.parts)!=5 or p.parts[0]!=PRODUCT or '..' in p.parts:
            raise ValueError(f'Chemin ASC inattendu {path}')
        x,n=map(int,key.split('_')[2:4])
        if 830<=x<=860 and 6500<=n<=6540:
            files.append(path)
    if not 22<=len(files)<=63:
        raise ValueError(f'Nombre de dalles RGE ALTI inattendu {len(files)}')
    EXTRACT.mkdir(parents=True,exist_ok=True)
    missing=[p for p in files if not (EXTRACT/Path(p).name).is_file()]
    if missing:
        print('Dalles de 5 km',len(missing),flush=True)
        subprocess.run(['tar','-x','-f',str(ARCHIVE),'-C',str(EXTRACT),'--strip-components=4',*missing],check=True)
    for p in files:
        check(EXTRACT/Path(p).name)
    print('Taille ASC',sum((EXTRACT/Path(p).name).stat().st_size for p in files),flush=True)

def assemble():
    import numpy as np
    import rasterio as rio
    from rasterio.transform import from_origin
    from rasterio.windows import Window
    if OUTPUT.exists():
        return
    temp=OUTPUT.with_suffix('.partial.tif')
    # Les ASC de l'IGN placent le CENTRE du premier pixel sur le nœud kilométrique.
    transform=from_origin(829997.5,6540002.5,5,5)
    sources=sorted(EXTRACT.glob('RGEALTI_FXX_*_MNT_LAMB93_IGN69.asc'))
    if len(sources)!=53:
        raise ValueError(f'Tuiles RGE 5 m attendues 53, obtenues {len(sources)}')
    with rio.Env(GDAL_CACHEMAX=150*2**20),rio.open(temp,'w',driver='GTiff',crs='EPSG:2154',width=7000,height=9000,
            transform=transform,count=1,nodata=-99999.,dtype='float32',compress='ZSTD',zstd_level=3,
            predictor=3,tiled=True,blockxsize=256,blockysize=256) as out:
        seen=set()
        for path in sources:
            x,north=map(int,path.name.split('_')[2:4])
            ox=(x-830)*200
            oy=(6540-north)*200
            with rio.open(path) as src:
                if ((x,north) in seen or src.shape!=(1000,1000) or src.res!=(5.,5.) or
                    src.nodata!=-99999 or src.bounds.left!=x*1000-2.5 or src.bounds.top!=north*1000+2.5):
                    raise ValueError(f'Géoréférencement ASC inattendu {path}')
                seen.add((x,north))
                data=src.read(1)
                if not np.isfinite(data).all():
                    raise ValueError(f'Altitude invalide dans {path}')
                out.write(data,1,window=Window(ox,oy,1000,1000))
        out.update_tags(source='https://www.data.gouv.fr/datasets/rge-alti-r',
                        credit='IGN RGE ALTI® 5 m, Rhône, livraison 10 août 2023, Licence Ouverte 2.0',
                        vertical='NGF-IGN69',AREA_OR_POINT='Point')
        out.set_band_unit(1,'m')
    with rio.open(temp) as src:
        if not src.transform.almost_equals(transform):
            raise ValueError('Décalage des centres de cellules')
    temp.replace(OUTPUT)
    print(OUTPUT,OUTPUT.stat().st_size,'octets')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    args=parser.parse_args()
    acquire(args.fetch)
    print('Archive RGE ALTI vérifiée.')
    extract()
    assemble()
