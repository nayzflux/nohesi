"""Planches orthographiques de contrôle. Simple tampon de profondeur CPU, couleurs de sommet."""
from structure import *
import math

def unit(v):return v/np.linalg.norm(v)

def vue(n):
    n=unit(np.array(n,dtype=float))
    u=unit(np.cross([0,0,1.],n))
    return np.array([u,-np.cross(n,u),n])

def extraction():
    vtx=[];triangles=[];couleurs=[]
    for path in sorted((TARGET/'meshes').glob('*.npz')):
        with np.load(path,allow_pickle=False) as g:
            f=g['faces'];v=g['vertices']-[*ORIGIN,170.]
            colors=g['color'][f].mean(axis=1)
            if str(g['material'])=='glass':colors[:]=np.array([56.,75.,85.])
            if 'texture' in g:
                img=cv2.imread(str(TARGET/('textures/'+str(g['texture'])+'.jpg')))[:,:,::-1]
                sample=np.round(g['uv'][f].mean(axis=1)*(img.shape[0]-1)).astype(int)
                colors=img[sample[:,1],sample[:,0]].astype(float)
            t=v[f]
            a,b,c=t.transpose(1,0,2);norms=np.cross(b-a,c-a)
            norms/=np.linalg.norm(norms,axis=1)[:,None]
            triangles.append(t);vtx.append(norms);couleurs.append(colors)
    return np.concatenate(triangles),np.concatenate(vtx),np.concatenate(couleurs)

def raster(t,w,h):
    """Coordonnées en pixels, Z vers l'observateur. Numérisation par lots de boîtes englobantes."""
    total=w*h
    d=np.full(total,-np.inf,np.float64);k=np.full(total,-1,np.int32)
    left=np.maximum(np.ceil(np.min(t[:,:,:2],1)).astype('i'),0)
    right=np.minimum(np.floor(np.max(t[:,:,:2],1)).astype('i'),[w-1,h-1])
    widths,heights=(right-left+1).T
    area=np.maximum(widths,0)*np.maximum(heights,0)
    ids=np.flatnonzero(area>0)
    bounds=np.cumsum(area[ids]);begin=0
    while begin<len(ids):
        end=max(begin+1,int(np.searchsorted(bounds,bounds[begin]+140000)))
        subset=ids[begin:end]
        size=area[subset]
        q=np.repeat(subset,size)
        loc=np.arange(len(q))-np.repeat(np.cumsum(size)-size,size)
        x=loc%widths[q]+left[q,0];y=loc//widths[q]+left[q,1]
        a,b,c=t[subset].transpose(1,0,2);b=b-a;c=c-a
        denom=b[:,0]*c[:,1]-b[:,1]*c[:,0]
        good=np.abs(denom)>1e-8
        inv=np.divide(1.,denom,out=np.zeros_like(denom),where=good)
        g=np.repeat(np.arange(len(size)),size)
        dx=x-a[g,0];dy=y-a[g,1]
        u=(dx*c[g,1]-dy*c[g,0])*inv[g]
        v=(dy*b[g,0]-dx*b[g,1])*inv[g]
        valid=good[g]&(u>=-.00001)&(v>=-.00001)&(u+v<=1.00001)
        g=g[valid]
        pix=y[valid]*w+x[valid]
        depth=a[g,2]+u[valid]*b[g,2]+v[valid]*c[g,2]
        np.maximum.at(d,pix,depth)
        pick=depth>=d[pix]
        k[pix[pick]]=q[valid][pick]
        begin=end
    return d.reshape(h,w),k.reshape(h,w)

def planche(mesh,target,dir_,width,w,h,name):
    t,n,c=mesh
    R=vue(dir_);scale=w/width
    offset=np.array([w*.5,h*.5,0.])
    tr=(t-target)@R.T
    keep=(n@R[2]>.0001)&(tr[:,:,0].min(axis=1)<width*.5)&(tr[:,:,0].max(axis=1)>-width*.5)
    keep&=(tr[:,:,1].min(axis=1)<h*.5/scale)&(tr[:,:,1].max(axis=1)>-h*.5/scale)
    screen=tr[keep]*scale+offset
    z,id_=raster(screen,w,h)
    color=c[keep];normal=n[keep]
    light=unit(np.array([-.64,-.25,.737]))
    diffuse=np.maximum(normal@light,0)
    illuminant=.68+.115*normal[:,2]+.334*diffuse
    lit=color*illuminant[:,None]
    pixels=np.empty((h,w,3))
    pixels[:]=[180.,200.,208.]
    valid=id_>=0
    pixels[valid]=lit[id_[valid]]
    # Renforcement des arêtes rentrantes de profondeur pour déceler les aplats.
    j=np.where(valid,z,0)
    ao=np.zeros_like(z)
    for delta in [1,3,7]:
        for ax,s in [(1,1),(1,-1),(0,1),(0,-1)]:
            other=np.roll(j,delta*s,axis=ax)
            dv=other-j
            ao+=np.where((dv>.065*scale)&(dv<2.8*scale),np.minimum(dv/scale*3,1.),0.)
    pixels*=1-.033*ao[:,:,None]
    out=np.clip(pixels.astype('i'),0,255).astype('u1')
    if not cv2.imwrite(str(TARGET/name),out[:,:,::-1],[1,96]):raise OSError(name)

if __name__=='__main__':
    mesh=extraction()
    planche(mesh,[118.7,105.5,19.1],[-.7436,-.6686,.017],27.,792,1152,'temoin_portail.jpg')
    planche(mesh,[101.5,113.1,17.4],[-.869,-.487,.131],65.,1088,760,'temoin_jutard.jpg')
    planche(mesh,[73.5,94.,1.15],[-.713,-.691,.4],24.,928,572,'temoin_massifs.jpg')
