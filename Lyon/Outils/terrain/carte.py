"""Carte de contrôle générée à partir des triangles chargés par le jeu."""
import gzip
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import rasterio.features as rf
from rasterio.transform import from_origin
import shapely as sh
import cv2

from relief import ROOT,CACHE,INDEX,MESHES,Tile
from sources_sol import PILOT

SCALE=12.5
X0=831000
Y1=6540000
END=(861000,6496000)
H,W=int((Y1-END[1])/SCALE),int((END[0]-X0)/SCALE)
DARK='#0D212A'
LIGHT='#EBF1EC'
DIM='#AFBFC0'
MINT='#91E4CA'
BANDS=np.array([150,165,190,225,270,340,425,525,625])
COLORS=np.array([[45,95,124],[55,114,135],[67,143,135],[108,166,135],[154,183,130],
                 [202,189,129],[222,169,100],[207,124,80],[246,225,196]])

def swatch(h):
    return np.stack([np.interp(h,BANDS,c) for c in COLORS.T],axis=-1)

def elevation(rows):
    field=np.full((H,W),np.nan,dtype='float32')
    for row in rows:
        x,y,x1,y1=row['bbox']
        i,j=int((x-X0)/SCALE),int((Y1-y1)/SCALE)
        n=int((x1-x)/SCALE)
        with np.load(MESHES/(row['id']+'.npz'),allow_pickle=False) as ds:
            offset=ds['cell_offsets'] if 'cell_offsets' in ds else None
            tile=Tile(ds['vertices'],ds['faces'],x1-x,row['step_m'],offset)
        p=(np.arange(n)+.5)*SCALE
        px,py=np.meshgrid(x+p,y1-p)
        field[j:j+n,i:i+n]=tile.at(px.ravel(),py.ravel()).reshape(n,n)
    return field

def point(x,y):
    return 62+(x-X0)/(2*SCALE),235+(Y1-y)/(2*SCALE)

def font(size,bold=False):
    for family in (['segoeuib.ttf','DejaVuSans-Bold.ttf'] if bold else ['segoeui.ttf','DejaVuSans.ttf']):
        try:
            return ImageFont.truetype(family,size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)

def mapfile():
    cv2.setNumThreads(1)
    doc=json.loads(INDEX.read_bytes())
    if not doc['complete']:
        raise ValueError('Attendre la génération complète du terrain')
    rows=doc['tiles']
    polygons={}
    commune=json.loads(gzip.decompress((ROOT/'Donnees'/'reseau'/'communes.geojson.gz').read_bytes()))
    for item in commune['features']:
        polygons[item['properties']['nom']]=sh.make_valid(sh.geometry.shape(item['geometry']))
    area=sh.union_all(list(polygons.values()))
    cut=rf.rasterize([(area,255)],(H,W),transform=from_origin(X0,Y1,SCALE,SCALE),dtype='uint8')
    z=elevation(rows)
    if not np.isfinite(z[cut>0]).all():
        raise ValueError('Couverture du territoire incomplète')
    # Les pentes sont accentuées uniquement pour cet ombrage cartographique.
    dzdy,dzdx=np.gradient(z,SCALE/2.5)
    dzdx[~np.isfinite(dzdx)]=0
    dzdy[~np.isfinite(dzdy)]=0
    lambert=(.55*dzdx+.55*dzdy+.63)/np.sqrt(dzdx**2+dzdy**2+1)
    illumination=(.56+.69*lambert).clip(.38,1.27)
    rgb=swatch(np.nan_to_num(z,nan=150))*illumination[:,:,None]
    tile=Image.fromarray(np.uint8(rgb.clip(0,255)))
    shadow=Image.new('RGB',(W,H),DARK)
    shadow.paste(tile,mask=Image.fromarray(cut))
    drawing=ImageDraw.Draw(shadow,'RGBA')
    def coords(ring):
        return [((x-X0)/SCALE,(Y1-y)/SCALE) for x,y in np.asarray(ring.coords)[:,:2]]
    for geom in polygons.values():
        for poly in sh.get_parts(geom):
            if poly.geom_type=='Polygon':
                drawing.line(coords(poly.exterior),fill=(234,247,237,80),width=1)
    for poly in sh.get_parts(area):
        if poly.geom_type=='Polygon':
            drawing.line(coords(poly.exterior),fill=(229,242,235,180),width=3)
    img=Image.new('RGB',(1580,2160),DARK)
    img.paste(shadow.resize((W//2,H//2),Image.Resampling.LANCZOS),(62,235))
    draw=ImageDraw.Draw(img,'RGBA')
    def text(x,y,value,size=26,bold=False,color=LIGHT,anchor='lt',outline=False):
        draw.text((x,y),value,font=font(size,bold),fill=color,anchor=anchor,
                  stroke_width=3 if outline else 0,stroke_fill='#132932')
    text(70,50,'TERRAIN   /   CONTRÔLE GÉOGRAPHIQUE',23,True,MINT)
    text(68,99,'Relief de la métropole de Lyon',66,True)
    text(70,184,'Altitude du sol nu calculée sur les triangles du jeu',30,False,DIM)
    draw.line([(70,235),(1510,235)],fill='#44606A',width=2)
    labels={'Neuville-sur-Saône':(0,-5),'Limonest':(-32,0),'Meyzieu':(12,18),
            'Francheville':(-40,12),'Vénissieux':(18,12),'Givors':(-12,10),'Saint-Priest':(65,-5),
            'Villeurbanne':(104,-17),'Rillieux-la-Pape':(22,-12),'Feyzin':(22,4)}
    for name,(dx,dy) in labels.items():
        if name not in polygons:
            continue
        p=polygons[name].representative_point()
        sx,sy=point(p.x,p.y)
        text(sx+dx,sy+dy,name,23,True,LIGHT,'mm',True)
    x,y,x1,y1=PILOT
    a,b=point(x,y1)
    c,d=point(x1,y)
    draw.rectangle((a,b,c,d),outline='#FEE786',width=4)
    draw.line([(a,(b+d)/2),(a-62,(b+d)/2+45)],fill='#FEE786',width=3)
    text(a-68,(b+d)/2+45,'Guillotière',25,True,'#FEE786','rm',True)
    text(1463,292,'N',24,True,LIGHT,'mm')
    draw.polygon([(1463,314),(1450,363),(1463,353),(1476,363)],fill=LIGHT)
    text(1268,456,'Altitude',30,True)
    text(1268,496,'m NGF-IGN69',22,False,DIM)
    ramp=swatch(np.linspace(625,150,570))
    img.paste(Image.fromarray(np.repeat(ramp[:,None,:],38,axis=1).astype('uint8')),(1270,557))
    for height in [625,550,450,350,250,150]:
        yy=557+(625-height)*570/475
        draw.line([(1312,yy),(1328,yy)],fill=DIM,width=2)
        text(1340,yy,str(height),23,False,LIGHT,'lm')
    for j,(value,description) in enumerate([(f"{area.area/1e6:.2f} km²".replace('.',','),'de territoire'),
                    (str(len(polygons)),'communes'),(str(len(rows)),'dalles de sol'),
                    (f"{sum(r['faces'] for r in rows)/1e6:.1f} M".replace('.',','),'de triangles')]):
        yy=1260+j*122
        text(1267,yy,value,40,True,LIGHT)
        text(1268,yy+55,description,22,False,DIM)
    draw.line([(1268,1825),(1468,1825)],fill=LIGHT,width=4)
    for xx in (1268,1368,1468):
        draw.line([(xx,1816),(xx,1834)],fill=LIGHT,width=3)
    text(1268,1850,'0',21,False,DIM)
    text(1468,1850,'5 km',21,False,DIM,'rt')
    draw.line([(70,2029),(1510,2029)],fill='#44606A',width=2)
    text(70,2055,'Métropole de Lyon / CRAIG, MNT et LiDAR 2023–2024  ·  IGN, RGE ALTI® 5 m  ·  Licence Ouverte 2.0',22,False,DIM)
    text(70,2096,'Lambert-93  ·  Limites communales 2024  ·  Ombrage du relief accentué × 2,5',22,False,DIM)
    out=CACHE/'relief.png'
    img.save(out,compress_level=4)
    img.resize((790,1080),Image.Resampling.LANCZOS).save(CACHE/'relief_apercu.png')
    print(out,out.stat().st_size)

if __name__=='__main__':
    mapfile()
