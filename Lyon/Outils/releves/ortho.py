"""Construction RGB native 5 cm de secteurs Lambert‑93 depuis les dalles officielles CC46."""
import argparse
from xml.etree import ElementTree as ET
import os
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import rasterio as rio
from rasterio.transform import from_origin
from rasterio.warp import reproject,Resampling
from domaine import ZONE,CC46,L93,secteur,dossier,grille,fichier,source,AUTEUR

PAS=0.05

def virtuel(zone):
    """Une mosaïque VRT préalable donne au noyau bilinéaire les pixels voisins des raccords."""
    cases=grille(zone)
    xs,ys=zip(*cases)
    x0,y0=min(xs)*100,max(ys)*100+500
    nx,ny=(max(xs)-min(xs)+5)*2000,(max(ys)-min(ys)+5)*2000
    tf=from_origin(x0,y0,PAS,PAS)
    arbre=ET.Element("VRTDataset",rasterXSize=str(nx),rasterYSize=str(ny))
    ET.SubElement(arbre,"SRS").text="EPSG:3946"
    ET.SubElement(arbre,"GeoTransform").text=", ".join(str(a) for a in tf.to_gdal())
    bandes=[]
    for i,nom in enumerate(("Red","Green","Blue"),1):
        bandes.append(ET.SubElement(arbre,"VRTRasterBand",dataType="Byte",band=str(i)))
        ET.SubElement(bandes[-1],"ColorInterp").text=nom
    for ix,iy in cases:
        p=fichier("dalles",(ix,iy))
        with rio.open(p) as ds:
            ok=(ds.crs.to_epsg()==CC46 and ds.count==3 and ds.shape==(10000,10000)
                and ds.dtypes==('uint8',)*3 and ds.transform.almost_equals(from_origin(ix*100,iy*100+500,PAS,PAS),precision=1e-6))
            if not ok: raise ValueError(f"Géoréférencement ou structure inattendue pour {p}")
        xo=int((ix*100-x0)*20);yo=int((y0-iy*100-500)*20)
        for i,bande in enumerate(bandes,1):
            flux=ET.SubElement(bande,"SimpleSource")
            ET.SubElement(flux,"SourceFilename",relativeToVRT="0").text=p.as_posix()
            ET.SubElement(flux,"SourceBand").text=str(i)
            ET.SubElement(flux,"SrcRect",xOff="0",yOff="0",xSize="10000",ySize="10000")
            ET.SubElement(flux,"DstRect",xOff=str(xo),yOff=str(yo),xSize="10000",ySize="10000")
    return ET.tostring(arbre,encoding='unicode')

def mosaique(zone):
    e,s,w,n=secteur(zone)
    dossier_sortie=dossier(zone)
    sortie=dossier_sortie/'ortho.tif'
    temporaire=sortie.with_name(f"ortho-{os.getpid()}.part.tif")
    vrt=virtuel(zone)
    print("Orthophoto – reprojection",zone,len(grille(zone)),"dalles.", flush=True)
    profil=dict(driver='GTiff',width=(w-e)*20,height=(n-s)*20,count=3,crs='EPSG:2154',
                transform=from_origin(e,n,PAS,PAS),dtype='uint8',tiled=True,blockxsize=512,
                blockysize=512,interleave='pixel',photometric='RGB',compress='ZSTD',zstd_level=3,
                predictor=2,num_threads=2,bigtiff="IF_SAFER")
    with rio.Env(GDAL_CACHEMAX=540_000_000),rio.open(vrt) as src,rio.open(temporaire,'w',**profil) as dst:
        dst.update_tags(source=source('dalles'),copyright=AUTEUR,acquisition="2023; Mont Verdun hors secteur pilote 2024",
                        source_crs='EPSG:3946',precision_xy_m='0.10',resolution_native_m='0.05',reprojection='bilinear')
        reproject(rio.band(src,[1,2,3]),rio.band(dst,[1,2,3]),resampling=Resampling.bilinear,
                  num_threads=3,warp_mem_limit=190,ERROR_THRESHOLD=0.01)
    with rio.open(temporaire) as data:
        if data.width!=profil['width'] or data.height!=profil['height'] or data.crs.to_epsg()!=L93:
            raise ValueError("Format de sortie inattendu")
    temporaire.replace(sortie)
    print("Orthophoto prête",sortie,sortie.stat().st_size,"octets.", flush=True)
    return sortie

def apercu(path,pas=.5,grille_m=100):
    with rio.open(path) as ds:
        e,s,w,n=map(round,ds.bounds)
        largeur,hauteur=round((w-e)/pas),round((n-s)/pas)
        data=ds.read(out_shape=(3,hauteur,largeur),resampling=Resampling.average)
    img=Image.fromarray(np.moveaxis(data,0,-1))
    img.save(path.with_name('apercu.jpg'),quality=92,optimize=True)
    draw=ImageDraw.Draw(img,'RGBA')
    try: font=ImageFont.truetype('arial.ttf',16)
    except OSError: font=ImageFont.load_default(size=16)
    pas_m=grille_m//2
    for x in range(-(-e//pas_m)*pas_m,w,pas_m):
        for y in range(-(-s//pas_m)*pas_m,n,pas_m):
            u,v=(x-e)/pas,(n-y)/pas
            draw.line([(u-8,v),(u+8,v)], fill=(110,255,255,235))
            draw.line([(u,v-8),(u,v+8)], fill=(110,255,255,235))
            if x%grille_m==0 and y%grille_m==0:
                draw.text((u+2,v+2),f'{x}\n{y}',font=font,fill='yellow',stroke_width=1,stroke_fill='black')
    draw.text((12,8),f"EPSG:2154   /   + {pas_m} m   /   {AUTEUR} - orthophoto 2023",font=font,
              fill='white',stroke_width=2,stroke_fill='black')
    img.save(path.with_name('grille.jpg'),quality=96,optimize=True)
    print("Grille et aperçu disponibles.", flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zone',type=int,nargs=4,default=ZONE,metavar=('EST_MIN','NORD_MIN','EST_MAX','NORD_MAX'))
    parser.add_argument('--apercu-seul',action='store_true')
    a=parser.parse_args()
    p=(dossier(a.zone)/"ortho.tif") if a.apercu_seul else mosaique(a.zone)
    apercu(p)
