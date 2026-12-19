"""Carte des biefs à partir des polygones et cotes publiés, sans requête réseau."""
from mesurer import np,sh,rasterio,RGE,OUT,BORDER,read
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject,Resampling
from PIL import Image,ImageDraw,ImageFont
from complements import protected
from construire import MASK
from functools import lru_cache

S=2
W,H=1720,1420
MX,MY=50,136
MW,MH=881,1210
X0,Y1=830150.,6540250.
R=36.
DARK='#132D3F';GRAY='#426074';SOFT='#BCD0D9';WHITE='#F9FBFC'
YEARS=[(158,'#2264C0'),(164,'#008899'),(168,'#248255'),(177,'#C46B14'),(999,'#A23A55')]
def tone(z):
    return next(i for i,(v,_) in enumerate(YEARS,1) if z<v)
def fmt(z):return f'{z:.2f}'.replace('.',',')
def rgb(code):return [int(code[i:i+2],16)for i in [1,3,5]]

def relief():
    tf=from_origin(X0,Y1,R/S,R/S)
    shape=(MH*S,MW*S)
    with rasterio.open(RGE)as ds:
        z=np.full(shape,np.nan,dtype='float32')
        reproject(rasterio.band(ds,1),z,dst_transform=tf,dst_crs=ds.crs,
                  dst_nodata=np.nan,resampling=Resampling.bilinear,num_threads=1)
    z[~np.isfinite(z)|(z<100)|(z>800)]=180.
    north,east=np.gradient(z,R/S)
    shade=np.clip((north+east)*38.,-27.,20.)
    communes=[sh.geometry.shape(v['geometry']) for v in read(BORDER)['features']]
    territory=rasterize([(f,1)for f in communes],out_shape=shape,transform=tf,dtype='uint8')
    outlines=rasterize([(f.boundary,1)for f in communes],out_shape=shape,transform=tf,dtype='uint8')
    water=[]
    for path in sorted(MASK.glob('*.geojson')):
        for p in read(path)['features']:
            prop=p['properties']
            water.append((p['geometry'],tone((prop['min_eau']+prop['max_eau'])*.5)))
    water.append((protected(),tone(162.30)))
    zclass=rasterize(water,out_shape=shape,transform=tf,dtype='uint8',all_touched=True)
    colors=np.asarray([[0,0,0],*[rgb(x)for _,x in YEARS]],dtype='uint8')
    image=np.full((*shape,3),[242,246,248],dtype='uint8')
    inside=territory>0
    image[inside]=np.clip([219,229,233]+shade[inside,None],0,255)
    image[outlines==1]=[142,168,181]
    image[zclass>0]=colors[zclass[zclass>0]]
    return Image.fromarray(image)

@lru_cache(maxsize=60)
def font(size,bold):
    for name in (['segoeuib.ttf','DejaVuSans-Bold.ttf']if bold else ['segoeui.ttf','DejaVuSans.ttf']):
        try:return ImageFont.truetype(name,size*S)
        except OSError:pass
    return ImageFont.load_default(size=size*S)

def create():
    page=Image.new('RGB',(W*S,H*S),WHITE)
    draw=ImageDraw.Draw(page)
    def xy(x,y):return round(x*S),round(y*S)
    def project(x,y):return MX+(x-X0)/R,MY+(Y1-y)/R
    def line(x,y,r,b,colour,width=1):draw.line([xy(x,y),xy(r,b)],fill=colour,width=round(width*S))
    def text(x,y,label,size=22,col=DARK,bold=False,anchor='lm',halo=False):
        draw.text(xy(x,y),label,font=font(size,bold),fill=col,anchor=anchor,
                  stroke_width=2*S if halo else 0,stroke_fill=WHITE)
    def badge(x,y,label,radius=17):
        draw.ellipse([xy(x-radius,y-radius),xy(x+radius,y+radius)],fill=DARK,outline=WHITE,width=2*S)
        text(x,y-1,label,19,WHITE,True,'mm')
    page.paste(relief(),xy(MX,MY))
    line(0,3,W,3,'#008899',7)
    text(50,38,'LYON    /    HYDROGRAPHIE',17,'#008899',True)
    text(50,86,'Les niveaux d’eau de la métropole',45,DARK,True)
    text(W-50,60,'Rhône, Saône, canaux et plans d’eau',24,DARK,True,'rm')
    text(W-50,98,'Relevés du millésime 2023    •    Altitudes NGF-IGN69',19,GRAY,False,'rm')
    biefs=read(OUT/'biefs.json')
    ref={p['cleabs'][-5:]:p for p in biefs}
    ids=[('18758','Couzon sur la Saône',-12,-42),('19595','Seuil de la Feyssine',-38,-34),
         ('19583','Canal de Jonage',4,-40),('20231','Cusset',23,46),
         ('27831','Pierre-Bénite, canal',48,-13),('22049','Pierre-Bénite, Vieux-Rhône',-45,17)]
    x=990
    text(x,170,'De part et d’autre des ouvrages',31,DARK,True)
    text(x,218,'Altitude de l’eau en mètres',19,GRAY)
    text(1338,263,'Amont',19,GRAY,True,'mm')
    text(1470,263,'Aval',19,GRAY,True,'mm')
    text(1606,263,'Différence',19,GRAY,True,'mm')
    for num,(code,name,dx,dy) in enumerate(ids,1):
        info=ref[code]
        down,up=info['biefs']
        ax,ay=project((up['e']+down['e'])*.5,(up['n']+down['n'])*.5)
        line(ax,ay,ax+dx,ay+dy,DARK,1.5)
        draw.ellipse([xy(ax-3,ay-3),xy(ax+3,ay+3)],fill=DARK)
        badge(ax+dx,ay+dy,str(num))
        y=321+num*78-78
        line(x,y-38,W-50,y-38,SOFT)
        badge(x+17,y,str(num))
        parts=name.split(', ')
        if len(parts)==1:text(x+49,y,parts[0],19,DARK,True)
        else:
            text(x+49,y-11,parts[0],19,DARK,True)
            text(x+49,y+12,parts[1],17,GRAY)
        for cx,h in ((1338,up['z']),(1470,down['z'])):
            text(cx,y,fmt(h),22,YEARS[tone(h)-1][1],True,'mm')
        text(1606,y,fmt(info['difference_m']),22,DARK,True,'mm')
    line(x,751,W-50,751,SOFT)
    text(x,793,'Altitude de la surface libre',24,DARK,True)
    for i,(_,color) in enumerate(YEARS):
        a=x+i*136
        draw.rectangle([xy(a,829),xy(a+132,842)],fill=color)
        text(a+66,863,['< 158','158 à 164','164 à 168','168 à 177','≥ 177 m'][i],17,GRAY,False,'mm')
    for y0,rows in ((938,['Le canal et le Vieux-Rhône sortent de Pierre-Bénite à des',
                          'niveaux différents. Les deux branches restent distinctes.']),
                    (1040,['Les cotes décrivent une campagne de relevés. Elles varient',
                           'avec le débit, la saison et la gestion des ouvrages.'])):
        for i,row in enumerate(rows):text(x,y0+i*31,row,21,GRAY)
    info=read(OUT/'controle.json')
    emprise=info['emprise']
    text(x,1160,fmt(emprise['eau_sur_territoire_m2']/1e6)+' km²',42,DARK,True)
    text(x,1209,'de surfaces modélisées à l’intérieur des limites communales.',19,GRAY)
    text(x,1262,'58 communes examinées. 55 contiennent des surfaces retenues.',19,DARK,True)
    text(x,1296,'Les retenues à confirmer restent dans un inventaire séparé.',19,GRAY)
    for e,n,name in [(840300,6533190,'Saône'),(840850,6518460,'Saône'),(843575,6517650,'Rhône'),
                     (855046,6524480,'Eaux Bleues'),(852725,6521130,'Grand Large'),
                     (842120,6503380,'Rhône'),(839990,6515190,'Confluence')]:
        text(*project(e,n),name,16,GRAY,True,'mm',True)
    xx=MX+40;yy=MY+MH-42
    line(xx,yy,xx+5000/R,yy,DARK,3)
    for s in (0,2500/R,5000/R):line(xx+s,yy-7,xx+s,yy,DARK,2)
    text(xx+2500/R,yy-23,'5 km',17,DARK,True,'mm')
    xx=MX+MW-40;yy=MY+58
    text(xx,yy-27,'N',17,DARK,True,'mm')
    line(xx,yy-7,xx,yy+27,DARK,2)
    draw.polygon([xy(xx-5,yy+8),xy(xx,yy-7),xy(xx+5,yy+8)],fill=DARK)
    line(50,1364,W-50,1364,SOFT)
    text(50,1389,'Métropole de Lyon et CRAIG, MNT et LiDAR Sintégra, FPC    •    IGN, BD TOPO, CoSIA et RGE ALTI',17,GRAY)
    text(W-50,1389,'Lambert-93    /    Licence Ouverte 2.0',17,GRAY,False,'rm')
    page.resize((W,H),Image.Resampling.LANCZOS).save(OUT/'hydrographie.png')

if __name__=='__main__':create()
