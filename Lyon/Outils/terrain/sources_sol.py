"""Échantillonnage commun à toutes les dalles, indépendamment de leur niveau de détail."""
from contextlib import ExitStack
from functools import cached_property
import math
import cv2
import numpy as np
from pyproj import Transformer
import rasterio as rio
from rasterio.windows import Window

from relief import ROOT
from pyramide import OUTPUT as ORTHO
from complement import OUTPUT as RGE
from orthobords import location as ortho_ign

SURVEY=ROOT/'Cache'/'releves'
DEM=ROOT/'Donnees'/'reseau'/'MNT2023_Altitude_50cm.tif'
PILOT=(842350,6518650,843650,6519550)
CC46=Transformer.from_crs(2154,3946,always_xy=True)

def transition(d,width=24.0):
    t=np.clip(d/width,0.,1.)
    return t*t*(3.-2.*t)

def inside(x,y):
    a,b,c,d=PILOT
    return np.minimum(np.minimum(x-a,c-x),np.minimum(y-b,d-y))

def bilinear(window,col,row):
    i=col.astype('int32')
    j=row.astype('int32')
    fx=col-i
    fy=row-j
    return ((1.-fy)*((1.-fx)*window[j,i]+fx*window[j,i+1])+
            fy*((1.-fx)*window[j+1,i]+fx*window[j+1,i+1]))

def complete(a,valid):
    """Prolongement hors couverture du MNT ou du RVB, uniquement pour les marges."""
    if not valid.any():
        raise ValueError('Survol sans échantillons valides')
    _,labels=cv2.distanceTransformWithLabels((~valid).astype('uint8'),cv2.DIST_L2,5,
                                              labelType=cv2.DIST_LABEL_PIXEL)
    table=np.zeros((labels.max()+1,*a.shape[2:]),dtype=a.dtype)
    table[labels[valid]]=a[valid]
    filled=table[labels]
    blurred=cv2.GaussianBlur(filled,(15,15),2.5)
    filled[~valid]=blurred[~valid]
    return filled

def matrix(bounds,pixels,ds):
    """Transformation pixel-centre → pixel-centre CC46 sur la dalle et écart aux 9 points."""
    x,y,x1,y1=bounds
    # Centrage des inconnues pour un conditionnement indépendant des coordonnées absolues.
    i,j=np.meshgrid(np.linspace(0,pixels-1,3),np.linspace(0,pixels-1,3))
    u=x+(i+.5)*(x1-x)/pixels
    v=y1-(j+.5)*(y1-y)/pixels
    e,n=CC46.transform(u.ravel(),v.ravel())
    px=(e-ds.bounds.left)/ds.res[0]-.5
    py=(ds.bounds.top-n)/ds.res[1]-.5
    dst=np.column_stack([i.ravel(),j.ravel(),np.ones(i.size)])
    src=np.column_stack([px,py])
    coeff=np.linalg.lstsq(dst,src,rcond=None)[0]
    err=np.linalg.norm(dst@coeff-src,axis=1).max()*ds.res[0]
    if err>.01:
        raise ValueError(f'Projection locale insuffisante ({err:.4f} m)')
    return coeff.T.copy(),float(err)

def warp(data,affine,size,edge=cv2.BORDER_REPLICATE,method=cv2.INTER_LINEAR):
    return cv2.warpAffine(data,affine,(size,size),flags=method|cv2.WARP_INVERSE_MAP,borderMode=edge)

class Survey(ExitStack):
    def __init__(self):
        super().__init__()
        self.enter_context(rio.Env(GDAL_CACHEMAX=430*2**20))
        self.ortho=self.enter_context(rio.open(ORTHO))
        self.mnt=self.enter_context(rio.open(DEM))
        self.rge=self.enter_context(rio.open(RGE)) if RGE.exists() else None
        if self.rge and (self.rge.crs.to_epsg()!=2154 or self.rge.res!=(5.,5.)):
            raise ValueError('Complément altimétrique RGE ALTI® incompatible')
        self.hd=self.enter_context(rio.open(SURVEY/'ortho.tif'))
        if (self.ortho.crs.to_epsg()!=3946 or self.mnt.crs.to_epsg()!=3946 or
            self.mnt.res!=(.5,.5) or self.mnt.nodata!=-9999.):
            raise ValueError('MNT ou orthophotographie métropole incompatibles')
        if self.hd.crs.to_epsg()!=2154 or tuple(self.hd.bounds)!=PILOT or self.hd.res!=(.05,.05):
            raise ValueError('Orthophoto pilote incompatible')
        with rio.open(SURVEY/'sol_naturel.tif') as ds, rio.open(SURVEY/'tremies.tif') as under:
            if (ds.crs.to_epsg()!=2154 or tuple(ds.bounds)!=PILOT or ds.res!=(.25,.25)
                or ds.transform!=under.transform or ds.shape!=under.shape):
                raise ValueError('Découpage LiDAR pilote incompatible')
            self.ground=ds.read(1)
            lower=under.read(1)
            cut=lower!=under.nodata
            self.ground[cut]=lower[cut]
        if not (np.isfinite(self.ground).all() and self.ground.min()>100):
            raise ValueError('Altitude du pilote invalide')

    @cached_property
    def coarse_dem(self):
        ds=self.mnt
        w,h=math.ceil(ds.width/32),math.ceil(ds.height/32)
        a=ds.read(1,out_shape=(h,w))
        valid=(a>100)&(a<800)
        return complete(a,valid)

    @cached_property
    def coarse_rgb(self):
        ds=self.ortho
        w,h=math.ceil(ds.width/32),math.ceil(ds.height/32)
        rgb=ds.read(out_shape=(3,h,w)).transpose(1,2,0)
        valid=ds.read_masks(1,out_shape=(h,w))>0
        return complete(rgb,valid)

    def height_ign(self,x,y):
        """Échantillonnage complémentaire RGE ALTI aux nœuds de grille Lambert-93 5 m."""
        src=self.rge
        u=(x-src.bounds.left)/5-.5
        v=(src.bounds.top-y)/5-.5
        x0,y0=math.floor(u.min()),math.floor(v.min())
        w=math.floor(u.max())-x0+2
        h=math.floor(v.max())-y0+2
        out=x0<0 or y0<0 or x0+w>src.width or y0+h>src.height
        field=src.read(1,window=Window(x0,y0,w,h),boundless=out)
        valid=(field>100)&(field<800)
        # Poids renormalisés pour accepter un nœud valide en bord d'un pixel hors livraison.
        frac=bilinear(valid.astype('float32'),u-x0,v-y0)
        z=bilinear(np.where(valid,field,0),u-x0,v-y0)
        return np.divide(z,frac,out=np.full_like(z,np.nan),where=frac>.999999)

    def heights(self,x,y):
        factor=transition(inside(x,y))
        z=np.zeros(x.shape,'float64')
        need=factor<1
        missing=np.zeros(x.shape,bool)
        self.last_rge=np.zeros(x.shape,bool)
        if need.any():
            ds=self.mnt
            e,n=CC46.transform(x[need],y[need])
            col=(e-ds.bounds.left)/ds.res[0]-.5
            row=(ds.bounds.top-n)/ds.res[1]-.5
            a,b=math.floor(col.min()),math.floor(row.min())
            dx=math.floor(col.max())-a+2
            dy=math.floor(row.max())-b+2
            window=Window(a,b,dx,dy)
            beyond=a<0 or b<0 or a+dx>ds.width or b+dy>ds.height
            arr=ds.read(1,window=window,boundless=beyond)
            arr[(arr<=100)|(arr>=800)]=np.nan
            raw=bilinear(arr,col-a,row-b)
            edges=~np.isfinite(raw)
            if edges.any():
                # Un même échantillon de bord doit être identique depuis les deux dalles.
                coarse=self.coarse_dem
                h,w=coarse.shape
                px=((col[edges]+.5)*w/ds.width-.5).clip(0,w-1.00001)
                py=((row[edges]+.5)*h/ds.height-.5).clip(0,h-1.00001)
                raw[edges]=bilinear(coarse,px,py)
                missing[need]=edges
            z[need]=raw
        if missing.any() and self.rge is not None:
            extra=self.height_ign(x[missing],y[missing])
            good=np.isfinite(extra)
            self.last_rge[missing]=good
            z[self.last_rge]=extra[good]
        within=factor>0
        if within.any():
            a,b,c,d=PILOT
            u=((x[within]-a)*4-.5).clip(0,self.ground.shape[1]-1.00001)
            v=((d-y[within])*4-.5).clip(0,self.ground.shape[0]-1.00001)
            local=bilinear(self.ground,u,v)
            z[within]+=(local-z[within])*factor[within]
        if not (np.isfinite(z).all() and z.min()>100 and z.max()<800):
            raise ValueError(f'Altitude invalide de {z.min()} à {z.max()}')
        return z,missing,int(within.sum())

    def texture(self,bounds,size):
        x,y,x1,y1=bounds
        a,b,c,d=PILOT
        ds=self.ortho
        aff,err=matrix(bounds,size,ds)
        hd=(min(x1,c)>max(x,a) and min(y1,d)>max(y,b))
        fallback=0
        ign=0
        covered=(x>=a+24 and y>=b+24 and x1<=c-24 and y1<=d-24)
        if not covered:
            # Prendre les quatre centres des pixels de coin, avec deux pixels de garde.
            p=aff@np.array([[0,0,size-1,size-1],[0,size-1,0,size-1],[1,1,1,1]])
            left,top=np.maximum([0,0],np.floor(p.min(1)).astype(int)-2)
            right,bottom=np.minimum([ds.width,ds.height],np.ceil(p.max(1)).astype(int)+3)
            if right>left and bottom>top:
                win=Window(left,top,right-left,bottom-top)
                local=aff.copy()
                local[:,2]-=np.array([left,top])
                image=ds.read(window=win).transpose(1,2,0)
                rgb=warp(image,local,size)
                mask=ds.read_masks(1,window=win)
                valid=warp(mask,local,size,cv2.BORDER_CONSTANT)>245
            else:
                rgb=np.zeros((size,size,3),'uint8')
                valid=np.zeros((size,size),bool)
            if not valid.all():
                fallback=int((~valid).sum())
                national=ortho_ign(bounds)
                if national.is_file():
                    image=cv2.imdecode(np.frombuffer(national.read_bytes(),dtype='uint8'),cv2.IMREAD_COLOR)
                    if image is None or image.shape!=(1024,1024,3):
                        raise ValueError(f'Appoint couleur invalide {national}')
                    other=cv2.resize(image[:,:,::-1],(size,size),interpolation=cv2.INTER_CUBIC)
                    # Fondu sur six mètres à l'intérieur de l'ortho Grand Lyon.
                    distance=cv2.distanceTransform(valid.astype('uint8'),cv2.DIST_L2,3)
                    alpha=transition(distance*((x1-x)/size),6).astype('float32')
                    rgb=cv2.blendLinear(rgb,other,alpha,1-alpha)
                    ign=fallback
                else:
                    coarse=self.coarse_rgb
                    # Passage des centres de pixels aux bords avant le changement d'échelle.
                    m=aff.copy()
                    m[:,2]+=.5
                    m*=np.array([coarse.shape[1]/ds.width,coarse.shape[0]/ds.height])[:,None]
                    m[:,2]-=.5
                    expanded=warp(coarse,m,size)
                    rgb[~valid]=expanded[~valid]
        if hd:
            # Aperçu 10 cm de la prise de vue à 5 cm, sans rééchantillonnage du COG urbain.
            left,top=max(x-1,a),min(y1+1,d)
            dx,dy=min(x1+1,c)-left,top-max(y-1,b)
            local=self.hd.read(window=Window((left-a)*20,(d-top)*20,dx*20,dy*20),
                               out_shape=(3,dy*10,dx*10),resampling=rio.enums.Resampling.average)
            scale=(x1-x)/size
            t=10*scale
            m=np.array([[t,0,10*(x-left)+.5*t-.5],[0,t,10*(top-y1)+.5*t-.5]])
            high=warp(local.transpose(1,2,0),m,size)
            if covered:
                rgb=high
            else:
                coord=(np.arange(size)+.5)*scale
                alpha=transition(inside(x+coord[None,:],y1-coord[:,None])).astype('float32')
                rgb=cv2.blendLinear(high,rgb,alpha,1-alpha)
        ok,compressed=cv2.imencode('.jpg',rgb[:,:,::-1],
                              [cv2.IMWRITE_JPEG_QUALITY,94 if hd else 90])
        if not ok:
            raise OSError('Encodage JPEG impossible')
        return compressed.tobytes(),dict(project_error_m=err,ortho_pilot=hd,rgb_fallback_px=fallback,bd_ortho_px=ign)
