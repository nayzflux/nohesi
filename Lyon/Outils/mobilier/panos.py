"""Vues de contrôle internes. Aucune texture projetée dans le jeu."""
from functools import lru_cache
import argparse, io, time, numpy as np, cv2
from PIL import Image,ImageDraw,ImageFont
from survey import *
from sources import fetch, sha, save, now
import requests
BASE=R/'Donnees'/'facades'/'ign'
@lru_cache(None)
def catalog():
    cat=catalogs()
    urls={}
    for file in BASE.glob('search-*.json'):
        if '.source.' in file.name:continue
        for f in json.loads(file.read_bytes())['features']:
            if f['id'] not in cat or f['properties']['license']!='etalab-2.0':continue
            r=cat[f['id']]
            r.update(license='etalab-2.0',urls={k:f['assets'][k]['href']for k in ('sd','hd')})
            urls[f['id']]=r
    return urls
def get(name):
    ct=catalog()
    matches=[r for k,r in ct.items()if k.startswith(name)]
    if not len(matches)==1:raise KeyError(name)
    return matches[0]
@lru_cache(None)
def photograph(name,res,online=False):
    r=get(name);imgname=r['id']+'.jpg'
    f=D/'ign'/res/imgname
    if not f.exists():f=BASE/res/imgname
    if not f.exists() and not online:raise FileNotFoundError(f)
    if not f.exists():
        url=r['urls'][res]
        if url!='https://panoramax.ign.fr/api/pictures/'+r['id']+'/'+res+'.jpg':raise ValueError(url)
        with requests.Session()as session:
            session.headers.update({'User-Agent':'AtelierLyon-Mobilier/1.0'})
            resp=fetch(session,url,{})
            raw=resp.content
        sz=Image.open(io.BytesIO(raw)).size
        if sz[0]!=sz[1]*2:raise ValueError('Vue non équirectangulaire')
        f=D/'ign'/res/imgname
        save(f,raw)
        dump(f.with_suffix('.meta.json'),dict(r,selected=res,acquired=now(),sha256=sha(raw)))
    print(name,res,r['date'][:10],np.round(r['pos']-O,1),r['az'],f.stat().st_size,flush=True)
    return f
def pan(name,res='hd'):
    return cv2.imdecode(np.frombuffer(photograph(name,res).read_bytes(),dtype=np.uint8),cv2.IMREAD_COLOR)
def project(name,azi,pitch=5,fov=100,width=1024,ratio=2.,res='hd',marks=0,shift=-1.33,dx=0.,dy=0.,dp=0,cam=2.55,suffix=''):
    r=get(name);a=math.radians(azi);p=math.radians(pitch)
    image=pan(name,res);h,w=image.shape[:2]
    north=r['az']+shift
    height=int(width/ratio)
    right=np.array([math.cos(a),-math.sin(a),0])
    fwd=np.array([math.sin(a)*math.cos(p), math.cos(a)*math.cos(p),math.sin(p)])
    up=np.cross(right,fwd)
    basis=np.stack([right,up,fwd]).astype(np.float32)
    scale=width/2/math.tan(math.radians(fov/2))
    uu=np.arange(width,dtype='float32')-width/2
    vv=height/2-np.arange(height,dtype='float32')
    xyz=uu[None,:,None]*basis[0]+vv[:,None,None]*basis[1]+basis[2]*scale
    x,y,z=xyz.transpose(2,0,1)
    u=(((np.arctan2(x,y)-math.radians(north))/(2*math.pi)+.5)*w).astype('float32')
    v=((.5-(np.arctan2(z,np.hypot(x,y))-math.radians(dp))/math.pi)*h).astype('float32')
    out=cv2.remap(image,u,v,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
    im=Image.fromarray(out[:,:,::-1])
    d=ImageDraw.Draw(im);f=ImageFont.truetype('consolab.ttf',17)
    def label(x,y,msg,c='white'):
        d.text((x,y),msg,c,font=f,stroke_width=1,stroke_fill='black',anchor='mm')
    e,n=r['pos']-O+[dx,dy];cz=ground(e,n)+cam
    if marks:
        for i,(_,_,xx,yy,_)in street().items():
            if i[1]=='P' and marks<2:continue
            dist=math.hypot(xx-e,yy-n)
            if dist>56 or dist<1:continue
            base=ground(xx,yy);pt=basis@np.array([xx-e,yy-n,base-cz])
            if pt[2]<=.1:continue
            ix,iy=width/2+scale*pt[0]/pt[2],height/2-scale*pt[1]/pt[2]
            off=0 if i[1]!='P' else 22
            d.line((ix,iy,ix,iy+20+off),F[i[1]],2)
            label(ix,iy+24+off,i[1:],F[i[1]])
    label(width/2,14,f"{name} {r['date'][:10]} {e:.1f} {n:.1f} {azi:.0f}")
    im.save(C/(name+suffix+'.jpg'),quality=92,subsampling=0)
    return im
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--fetch',action='store_true')
    ap.add_argument('--res',choices=['hd','sd'],default='sd')
    ap.add_argument('ids',nargs='+')
    args=ap.parse_args()
    for name in args.ids:
        try:photograph(name,args.res,args.fetch)
        except Exception as e:print(name,str(e),flush=True)

