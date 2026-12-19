"""Original procedural leaf atlas. No source pixels, downloaded material or AI textures.

Sixteen branch sprays contain botanical variations, midribs, edges, petioles
and veins. UV (0,0) is top left. The stem joins the centre of the bottom
of a tile. Straight RGBA with edge dilation to prevent colour fringes.
"""
import math
import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt
from PIL import Image
from sources import CACHE, save_json
SIZE=512
AA=2
GROUPS=['platanus']*4+['acer','quercus','quercus','acer']+['tilia','tilia','ovale','ovale']+['pennet','pennet','aesculus','aesculus']
TONES={
    # Neutral summer reflectance colour, sRGB, before dynamic lighting
    'platanus':(106,133,56),'acer':(108,136,54),'tilia':(111,143,60),'quercus':(102,131,58),
    'ovale':(100,132,62),'pennet':(106,139,56),'aesculus':(103,135,55),
}

def lerp(a,b,t): return a+(b-a)*t
def rot(a): return np.array([math.cos(a),math.sin(a)])
def polyline(img, points, rgb, width=1.):
    for i,(p,q) in enumerate(zip(points,points[1:])):
        cv2.line(img,tuple(np.round(p).astype(int)),tuple(np.round(q).astype(int)),
                 (*map(int,rgb),255),max(1,int(round(width*(1.-.7*i/(len(points)-1))))))
def contour(spec,rng):
    # Profile relative to the leaf stem. Projected width can vary independently.
    if spec in ('platanus','acer'):
        amp=rng.uniform(.9,1.08)
        tips=np.array([[0,1],[.08,.72],[.18,.77],[.155,.64],[.24,.65],[.145,.5],[.355,.59],
            [.335,.64],[.52,.715],[.46,.56],[.515,.56],[.38,.435],[.435,.39],[.25,.33],
            [.42,.265],[.425,.31],[.525,.235],[.41,.145],[.445,.1],[.21,.074],[.18,.03],
            [.08,.057],[0,0]],float)
        if spec=='acer': tips[[6,7,9,10,14,15],0]*=.83
        tips[1:-1,0]*=amp*rng.uniform(.93,1.07,len(tips)-2)
        return np.vstack([tips, tips[-2:0:-1]*[-1,1]])
    if spec=='aesculus':
        pts=[]
        for a,L in zip([1.13,.58,0,-.58,-1.13],[.59,.84,1.,.84,.59]):
            u=rot(math.pi/2-a)
            v=np.array([u[1],-u[0]])
            for t in np.linspace(0,2*math.pi,48)[:-1]:
                r=(1-math.cos(t))*.5
                pts.append(L*(u*r+v*(.14*math.sin(t)*(.38+.95*r))))
        return np.array(pts)
    t=np.linspace(0,2*math.pi,100,endpoint=False)
    s=np.maximum(0,(1.-np.cos(t))*.5)
    x=np.sin(t)
    if spec=='quercus':
        x*=.32*(.78+.48*s)*(.84+.16*np.cos(13*t+.3))
        y=s+.025*np.sin(13*t)
    elif spec=='tilia':
        x*=.455*(1.55-1.11*s)*(1+.045*np.cos(41*t))
        y=s**1.3-.13*np.abs(np.sin(t))*(1-s)**3
    elif spec=='pennet':
        x*=.24
        y=s
    else:
        x*=.29*(1.3-.65*s)
        y=s
    return np.column_stack([x,y])

def draw_leaf(im,root,f,length,spec,rng,depth):
    side=np.array([-f[1],f[0]])*rng.uniform(.55,1.12)
    shape=contour(spec,rng)
    pts=root+length*(shape[:,:1]*side+shape[:,1:]*f)
    a=np.floor(np.min(pts,axis=0)).astype(int)
    b=np.ceil(np.max(pts,axis=0)).astype(int)+1
    mn=np.maximum(a,0);mx=np.minimum(b,im.shape[0])
    if (mn>=mx).any(): return
    x,y=mn;w,h=mx-mn
    mask=np.zeros((h,w),np.uint8)
    cv2.fillPoly(mask,[np.rint(pts-mn).astype(np.int32)],255)
    cy,cx=np.mgrid[y:y+h,x:x+w]
    along=((cx-root[0])*f[0]+(cy-root[1])*f[1])/length
    across=((cx-root[0])*side[0]+(cy-root[1])*side[1])/length
    gain=rng.uniform(.76,1.11)*(.90+.13*depth)
    val=.81+.37*along+.07*np.tanh(across*36)
    val+=.04*np.sin(33*along-20*np.abs(across))+.035*np.cos(17*across+12*along)
    base=np.array(TONES[spec])*rng.uniform([.93,.98,.89],[1.08,1.04,1.11])*gain
    shade=val[:,:,None]*base
    rgb=np.clip(shade,0,255).astype(np.uint8)
    vein=np.clip(base*1.3+[8,8,2],0,255).astype(int).tolist()
    def line(p,q,thick=1):
        cv2.line(rgb,tuple(np.rint(p-mn).astype(int)),tuple(np.rint(q-mn).astype(int)),vein,thick)
    if spec in ('platanus','acer'):
        for sx in (-1,1):
            line(root,root+length*(.45*side*sx+.68*f))
            line(root,root+length*(.45*side*sx+.23*f))
    elif spec=='aesculus':
        for a,d in zip([1.13,.58,-.58,-1.13],[.56,.80,.80,.56]):
            line(root,root+length*d*(math.cos(a)*f-math.sin(a)*side))
    else:
        for i in np.linspace(.08,.68,5):
            for sx in (-1,1): line(root+i*length*f,root+length*(sx*side*(.205-.07*i)+(i+.18)*f))
    line(root,root+f*length*.93,2 if length>155 else 1)
    sub=im[y:y+h,x:x+w]
    keep=mask!=0
    sub[keep,:3]=rgb[keep];sub[keep,3]=255

def spray(k):
    rng=np.random.default_rng(625417+k*5191); u=SIZE*AA
    typ=GROUPS[k];pad=u//4;im=np.zeros((u+2*pad,u+2*pad,4),np.uint8)
    # The plant first grows as a branching skeleton, then blade patches are applied.
    bend=rng.uniform(-.09,.09)
    center=lerp(np.array([.50,.95]),np.array([.50,.155]),np.linspace(0,1,16)[:,None])
    center[:,0]+=bend*np.sin(np.linspace(0,np.pi,len(center)))
    twigs=[]
    for i in range(2,15):
        sx=-1 if (i+k)%2 else 1
        height=(i-2)/12
        pa=center[i]
        end_x=(.34-.18*height**2)*rng.uniform(.81,1.07)
        lift=rng.uniform(.04,.16) if i<13 else rng.uniform(.03,.07)
        pb=pa*.5+np.array([.5+sx*end_x,pa[1]-lift])*.5
        pc=np.array([.5+sx*end_x,pa[1]-lift])
        pb[1]+=rng.uniform(-.04,.04)
        twigs.append(np.array([pa,pb,pc]))
    twigs.append(center)
    parts=[]
    for i,branch in enumerate(twigs):
        n=(10 if typ=='pennet' else 7)
        if i==len(twigs)-1: n=23
        tint=rng.integers([88,77,52],[139,116,76])
        polyline(im,u*branch+pad,tint,u*(.0047 if n==23 else .0027))
        for j,t in enumerate(np.linspace(.085 if n>15 else .12,1,n)):
            t=t*(len(branch)-1)
            m=min(int(t),len(branch)-2)
            v=branch[m+1]-branch[m]
            f=v/np.linalg.norm(v)
            pos=lerp(branch[m],branch[m+1],t-m)
            a=rng.uniform(.52,1.6)*(-1 if (j+i)%2 else 1)
            if j==n-1:a=rng.uniform(-.55,.55)
            f=rot(math.atan2(f[1],f[0])+a)
            sz={'pennet':.081,'aesculus':.114,'tilia':.109,'ovale':.118,'platanus':.104,
                'quercus':.12,'acer':.105}[typ]*rng.uniform(.77,1.29)
            if n>15 and j<n-5:sz*=1.06
            p=pos+f*sz*.14
            polyline(im,[pos*u+pad,p*u+pad],tint,u*.0016)
            parts.append((rng.random(),p,f,sz))
    for depth,p,f,s in sorted(parts,key=lambda x:x[0]):
        draw_leaf(im,p*u+pad,f,s*u,typ,rng,depth)
    # Add a common safe 2.7% gutter on the four sides; remap even clipped leaves to the interior.
    y,x=np.nonzero(im[:,:,3])
    mnx,mxx,mny,mxy=x.min(),x.max()+1,y.min(),y.max()+1
    raw=im[mny:mxy,mnx:mxx].astype(np.float32)
    al=raw[:,:,3]/255
    rgb=raw[:,:,:3]*al[:,:,None]
    target=SIZE-28
    alpha=cv2.resize(al,(target,target),interpolation=cv2.INTER_AREA)
    color=cv2.resize(rgb,(target,target),interpolation=cv2.INTER_AREA)/np.maximum(alpha[:,:,None],.0001)
    result=np.zeros((SIZE,SIZE,4),np.uint8)
    result[14:-14,14:-14,:3]=np.clip(color,0,255).astype(np.uint8)
    result[14:-14,14:-14,3]=np.round(alpha*255).astype(np.uint8)
    # Nearest-inside bleed preserves the RGB of cutout leaves through the mip chain.
    i,j=distance_transform_edt(result[:,:,3]<3,return_distances=False,return_indices=True)
    result[:,:,:3]=result[i,j,:3]
    return result

def render():
    atlas=np.empty((SIZE*4,SIZE*4,4),np.uint8);meta=[]
    for k,typ in enumerate(GROUPS):
        patch=spray(k); xx=(k%4)*SIZE;yy=(k//4)*SIZE
        atlas[yy:yy+SIZE,xx:xx+SIZE]=patch
        meta.append(dict(index=k,genre=typ,coverage=float((patch[:,:,3]>=97).mean())))
    CACHE.mkdir(exist_ok=True,parents=True)
    Image.fromarray(atlas).save(CACHE/'leaf.png',compress_level=4)
    save_json(CACHE/'leaf.json',dict(texture='leaf.png',size=[2048,2048],alpha_cut=.38,tiles=meta),2)
    print([round(k['coverage'],2) for k in meta])
if __name__=='__main__': render()

