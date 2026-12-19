"""Outils de contrôle du mobilier en coordonnées du chantier (EPSG:2154)."""
from functools import lru_cache
import numpy as np
from sources import R, D, C, S, T, read, dump, json, Transformer
from PIL import Image,ImageDraw,ImageFont
import rasterio,cv2,math
from rasterio.windows import from_bounds
from scipy.spatial import cKDTree
from shapely.geometry import shape, Point
O=np.array([842000.,6519000.])
A={'W':(753,183),'E':(1047,65)}
F={'S':'#ffb888','L':'#72faff','H':'#ff3344','P':'#f6fb74','B':'#ffafcb','M':'#f696ff','U':'#f7f5a2','T':'#a3fa98'}
C.mkdir(exist_ok=True,parents=True)
def xy(r):
    c=r['geometry']['coordinates']
    while type(c[0])==list:c=c[0]
    return np.array(c)[:2]-O
@lru_cache(None)
def acquisitions():
    entries={}
    for name,key in [('point',''),('habillage','P'),('mobilier','M'),('arceaux','B'),('fontaines','T')]:
        for row in read(name):
            p=row['properties']; x,y=xy(row);gid=p['gid']
            if min(math.hypot(x-a,y-b)for a,b in A.values())>174:continue
            k=key or {'ELECECL':'L','ELECSLT':'S','INCE':'H', '00':'U'}.get(p.get('idnaturereseau'))
            if not k:continue
            s='W' if x<892 else 'E'
            entries.setdefault(s+k,[]).append((name,gid,x,y,p))
    return {k+str(i+1):r for k,g in entries.items()for i,r in enumerate(sorted(g,key=lambda r:-r[3]))}
@lru_cache(None)
def street():
    """Repères figés du lot, indépendants du tri des futures livraisons WFS."""
    ref=json.loads((T/'reperes.json').read_bytes())
    out={}
    for key,(name,gid,e,n,attrs) in ref['reperes'].items():
        x,y=np.array([e,n])-O
        out[key]=(name,gid,x,y,dict(gid=gid,**attrs))
    return out
@lru_cache(None)
def dem():
    with rasterio.open(S/'sol.tif')as ds:return ds.read(1),ds.transform
def ground(x,y):
    from scipy.ndimage import map_coordinates
    data,t=dem()
    i,j=(~t)*(x+O[0],y+O[1])
    return map_coordinates(data,np.array([j-.5,i-.5]).reshape(2,-1),order=1,mode='nearest').reshape(np.shape(i))
def catalogs():
    p=R/'Donnees'/'facades'/'ign'/'catalogue.json'
    return json.loads(p.read_bytes())
def ortho(x,y,w,h,ppm=10,prefix='',pnos=True,panos=None,marks=False):
    """Coordonnées locales E, N en m, emprise en m puis résolution en px/m."""
    x0=x-w/2;y0=y+h/2
    with rasterio.open(S/'ortho.tif')as ds:
        win=from_bounds(x0+O[0],y0+O[1]-h,x0+O[0]+w,y0+O[1],ds.transform)
        data=ds.read([1,2,3],out_shape=(3,int(ppm*h),int(ppm*w)),window=win,resampling=rasterio.enums.Resampling.bilinear)
    im=Image.fromarray(np.moveaxis(data,0,-1));d=ImageDraw.Draw(im)
    f=ImageFont.truetype('consolab.ttf',17);g=ImageFont.truetype('consola.ttf',13)
    def pix(x,y):return round((x-x0)*ppm),round((y0-y)*ppm)
    for i in range(math.ceil(x0/10),math.ceil((x0+w)/10)):
        a,b=pix(i*10,y0)
        d.text((a,5),str(i*10),'white',font=g,stroke_width=1,stroke_fill='black',anchor='mt')
        d.text((a,im.height-5),str(i*10),'white',font=g,stroke_width=1,stroke_fill='black',anchor='mb')
        for j in range(math.floor((y0-h)/10),math.ceil(y0/10)):
            a,b=pix(i*10,j*10)
            d.line((a-3,b,a+3,b),'white');d.line((a,b-3,a,b+3),'white')
    for j in range(math.floor((y0-h)/10),math.ceil(y0/10)):
        a,b=pix(x0,j*10);d.text((2,b),str(j*10),'white',font=g,stroke_width=1,stroke_fill='black',anchor='lm')
    if marks:
        for i,(name,gid,e,n,p)in street().items():
            a,b=pix(e,n);k=i[1];r=3 if k=='P' else 5
            d.ellipse((a-r,b-r,a+r,b+r),fill=F[k],outline='black')
            if k!='P' or pnos:d.text((a+r,b-1),i[1:],F[k],font=g if k=='P'else f,stroke_width=2,stroke_fill='black',anchor='lm')
    if panos:
        ct=catalogs()
        for i,k in panos.items():
            r=ct[k]; e,n=r['pos']-O;a,b=pix(e,n)
            d.ellipse((a-6,b-6,a+6,b+6),fill='blue',outline='white')
            d.text((a,b-10),i,'#87ccff',font=f,stroke_width=2,stroke_fill='navy',anchor='mb')
    im.save(C/(prefix+'.jpg'),quality=92,subsampling=0)
def lidar():
    """Extrait uniquement les retours surélevés des débouchés du pont."""
    import laspy
    tr=Transformer.from_crs(3946,2154,always_xy=True)
    cloud=[]
    for name in ['18425_51745','18430_51745','18430_51740','18425_51740']:
        with laspy.open(R/'Donnees'/'releves'/(name+'.laz'))as las:
            for pts in las.chunk_iterator(600000):
                z=np.asarray(pts.z);x=np.asarray(pts.x);y=np.asarray(pts.y)
                ok=(z>166)&(z<194)&(x>1842740)&(x<1843340)&(y>5174400)&(y<5174830)
                if not ok.any():continue
                xx,yy=tr.transform(x[ok],y[ok]);xx-=O[0];yy-=O[1];zz=z[ok]
                square=((xx-753)**2+(yy-183)**2<140**2)|((xx-1047)**2+(yy-65)**2<140**2)
                gambetta=(xx>1172)&(xx<1206)&(yy>6)&(yy<24)
                inc=(square|gambetta)&(zz>ground(xx,yy)+.25)
                sub=np.column_stack([xx[inc],yy[inc],zz[inc],np.asarray(pts.classification)[ok][inc]])
                cloud.append(sub.astype('float32'))
        print('Extrait',name,sum(map(len,cloud)),flush=True)
    np.savez_compressed(C/'elevated.npz',xyz=np.concatenate(cloud))
@lru_cache(None)
def clouds():
    x=np.load(C/'elevated.npz')['xyz']
    return x,cKDTree(x[:,:2])
def stack(x,y,r=.48):
    cloud,tree=clouds()
    sub=cloud[tree.query_ball_point([x,y],r)]
    return sub,sub[:,2]-ground(x,y)
if __name__=='__main__':
    import sys
    if 'lidar' in sys.argv:lidar()
    if 'ortho' in sys.argv:
        for i,(x,y) in A.items():ortho(x,y,150,128,10,prefix=i,pnos=False,marks=True)
    if 'id' in sys.argv:
        for i,(name,gid,e,n,p)in street().items():
            if abs(e-A[i[0]][0])>84 or abs(n-A[i[0]][1])>76 or i[1]=='P':continue
            print(i,gid,round(e,2),round(n,2),round(float(ground(e,n)),2),str(p.get('dateleve',''))[:4],p.get('idnatureaffleurant',''),end=' ')
            if (C/'elevated.npz').exists():
                s,z=stack(e,n)
                print(np.histogram(z,bins=[0,1.5,2.4,4,6,9,12,16])[0],round(float(max(z)) if len(z) else 0,1))
            else:print()

