"""Coupe de contrôle de la Guillotière, même axe au sol et en profil. Figure et lecteur hors ligne."""
from pathlib import Path
import base64, json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import rasterio as rio
from rasterio.warp import reproject, Resampling
from rasterio.transform import Affine
from domaine import CACHE,ZONE
from ouvrages import polygones

# Le rectangle de l'ouvrage fixe également l'orientation de la carte.
S0,S1=-80.,280.
PAS=.25
MARGE=80
YPHOTO=150
HAUTEUR=360
YGRAPH=650
LARGEUR=int((S1-S0)/PAS)
W,H=LARGEUR+2*MARGE,1080
BLACK='#102638'
GRAY='#50667A'
LINE='#C8D1D8'
BG='#F7F9FA'
IVORY='#FFFFFF'
TEAL='#02786D'
GOLD='#AD5522'
BLUE='#0760A3'
SCALE=2

def axe():
    g=polygones(ZONE)[26]
    coords=np.asarray(g.minimum_rotated_rectangle.exterior.coords)[:-1,:2]
    pts=coords[np.argsort(coords[:,0])]
    o=pts[:2].mean(axis=0)
    u=pts[2:].mean(axis=0)-o
    length=np.linalg.norm(u)
    u/=length
    v=np.array([-u[1],u[0]])
    return o,u,v,length

def photo(o,u,v):
    # Le haut de cette carte est la gauche du conducteur allant vers l'est.
    start=o+S0*u+HAUTEUR*PAS*.5*v
    tf=Affine(u[0]*PAS,-v[0]*PAS,start[0],u[1]*PAS,-v[1]*PAS,start[1])
    rgb=np.zeros((3,HAUTEUR*SCALE,LARGEUR*SCALE),dtype='uint8')
    with rio.open(CACHE/'ortho.tif') as ds:
        reproject(rio.band(ds,[1,2,3]),rgb,dst_transform=tf*Affine.scale(1/SCALE),
                  dst_crs=ds.crs,resampling=Resampling.average,num_threads=2)
    return Image.fromarray(np.moveaxis(rgb,0,-1))

def profil(o,u,length):
    s=np.arange(S0,S1+PAS/2,PAS)
    xy=o+np.outer(s,u)
    def get(name):
        with rio.open(CACHE/(name+'.tif')) as ds: return np.asarray(list(ds.sample(xy))).ravel()
    top=get('sol')
    base=get('sol_naturel')
    lower=get('tremies')
    q=get('qualite')
    water=(s>=0)&(s<=length)&(q==6)&(base>=162.29)&(base<=162.31)
    cut=lower>0
    if not (water.any() and cut.any()): raise RuntimeError("Profil incomplet")
    return s,xy,top,base,lower,water,cut,q

def dessiner(ortho,s,xy,top,base,lower,water,cut,q):
    page=Image.new("RGB",(W*SCALE,H*SCALE),BG)
    g=ImageDraw.Draw(page)
    def coord(a,b):return round(a*SCALE),round(b*SCALE)
    def path(points,col,width=1):
        g.line([coord(x,y) for x,y in points],fill=col,width=round(width*SCALE),joint='curve')
    def rect(x0,y0,x1,y1,col):
        g.rectangle((*coord(x0,y0),*coord(x1,y1)),fill=col)
    def text(x,y,label,size=22,col=BLACK,bold=False,anchor='lm',outline=False):
        for name in (['segoeuib.ttf','DejaVuSans-Bold.ttf'] if bold else ['segoeui.ttf','DejaVuSans.ttf']):
            try:font=ImageFont.truetype(name,size=size*SCALE);break
            except OSError:font=None
        if not font:font=ImageFont.load_default(size=size*SCALE)
        g.text(coord(x,y),label,font=font,anchor=anchor,fill=col,
               stroke_width=SCALE*2 if outline else 0,stroke_fill=BLACK)
    def dot(x,y,c,r=5):g.ellipse((*coord(x-r,y-r),*coord(x+r,y+r)),fill=c)
    def x(s):return MARGE+(s-S0)/PAS
    def y(z):return YGRAPH+(173-z)*24
    f=lambda h:f'{h:.2f}'.replace('.',',')
    rect(0,0,W,7,TEAL)
    text(80,40,"LYON    /    RELEVÉS DE TERRAIN",17,TEAL,True)
    text(80,92,"Le pont de la Guillotière en coupe",44,BLACK,True)
    text(W-80,67,"360 m d’ouest en est",25,BLACK,True,'rm')
    text(W-80,103,"Axe du pont   •   Altitudes en mètres NGF-IGN69",19,GRAY,False,'rm')
    page.paste(ortho,coord(MARGE,YPHOTO))
    h=YPHOTO+HAUTEUR/2
    for ss in np.arange(S0,S1,5):
        path([(x(ss),h),(x(ss+3),h)],BLACK,5)
        path([(x(ss),h),(x(ss+3),h)],'#F6F5E9',2)
    for ss,label in [(0,'Culée ouest'),(205.47,'Culée est')]:
        path([(x(ss),h-24),(x(ss),h+24)],IVORY,2)
        text(x(ss),h+48,label,19,IVORY,True,'mm',True)
    text(103,182,'PRESQU’ÎLE',19,IVORY,True,'lm',True)
    text(W-103,YPHOTO+HAUTEUR-34,'GUILLOTIÈRE',19,IVORY,True,'rm',True)
    arrow=np.array([W-121.,YPHOTO+91])
    u_n=np.array([-.37260904,-.92798842])
    tip=arrow+u_n*43
    path([arrow,tip],IVORY,3)
    path([tip+[0,11],tip,tip+[9,8]],IVORY,3)
    text(tip[0],tip[1]-18,'N',17,IVORY,True,'mm',True)
    yy=YPHOTO+HAUTEUR-30
    path([(104,yy-7),(104,yy),(304,yy),(304,yy-7)],BLACK,6)
    path([(104,yy-7),(104,yy),(304,yy),(304,yy-7)],IVORY,3)
    text(204,yy-18,'50 m',17,IVORY,True,'mm',True)
    leg=[(80,'Chaussée supérieure',TEAL),(464,'Trémie Gailleton / Courmont',GOLD),(929,'Rhône',BLUE)]
    for xx,label,c in leg:
        path([(xx,563),(xx+44,563)],c,5)
        text(xx+58,561,label,22,BLACK,True)
    text(W-80,562,'Échelle verticale × 6',18,GRAY,False,'rm')
    rect(MARGE,625,W-MARGE,940,IVORY)
    for z in range(162,173,2):
        path([(MARGE,y(z)),(W-MARGE,y(z))],LINE,1)
        text(MARGE-10,y(z),str(z),17,GRAY,False,'rm')
    for ss in range(-80,281,40):
        path([(x(ss),625),(x(ss),940)],LINE,1)
        text(x(ss),958,str(ss),17,GRAY,False,'mm')
    text(MARGE,608,"Altitude (m)",17,GRAY)
    text(W-MARGE,988,"Distance depuis la culée ouest (m)",17,GRAY,False,'rm')
    for mask,alt,c in [(water,base,BLUE),(cut,lower,GOLD),(np.ones_like(s,bool),top,TEAL)]:
        starts=np.where(np.diff(np.r_[False,mask,False]))[0].reshape(-1,2)
        for start,end in starts:
            if end-start>=2:
                path([(x(a),y(b))for a,b in zip(s[start:end],alt[start:end])],c,4)
    i=np.argmin(abs(s-103))
    j=np.where(cut)[0][len(np.where(cut)[0])//2]
    dot(x(s[i]),y(top[i]),TEAL)
    text(x(s[i]),y(top[i])-23,f(top[i])+' m',22,TEAL,True,'mm')
    dot(x(s[i]),y(base[i]),BLUE)
    text(x(s[i]),y(base[i])-23,f(base[i])+' m',22,BLUE,True,'mm')
    dot(x(s[j]),y(lower[j]),GOLD)
    text(x(s[j]),y(lower[j])-23,f(lower[j])+' m',22,GOLD,True,'mm')
    text(80,993,'La chaussée basse est interpolée entre les entrées. Le gabarit libre reste à mesurer.',17,GRAY)
    rect(0,1020,W,H,BLACK)
    text(80,1048,'Métropole de Lyon et CRAIG   •   Orthophoto GEOFIT et LiDAR Sintégra, 2023   •   FPC',17,IVORY)
    text(W-80,1048,'Licence Ouverte 2.0',17,IVORY,False,'rm')
    return page.resize((W,H),Image.Resampling.LANCZOS)

def generer():
    o,u,v,length=axe()
    data=profil(o,u,length)
    image=dessiner(photo(o,u,v),*data)
    image.save(CACHE/'coupe.png')
    s,xy,top,base,lower,wet,cut,qual=data
    rows=[[round(float(dist),2),round(float(x),2),round(float(y),2),round(float(h),2),
           round(float(b),2) if w else None,round(float(z),2) if c else None,int(q)]
           for dist,(x,y),h,b,z,w,c,q in zip(s,xy,top,base,lower,wet,cut,qual)]
    template=Path(__file__).with_name('coupe.html').read_text('utf-8')
    png=base64.b64encode((CACHE/'coupe.png').read_bytes()).decode('ascii')
    out=template.replace('/* TABLE */',json.dumps(rows,separators=(',',':'))).replace('_PNG_',png)
    (CACHE/'coupe.html').write_text(out,encoding='utf-8')
    print(CACHE/'coupe.html',len(rows),'stations')

if __name__=='__main__':generer()
