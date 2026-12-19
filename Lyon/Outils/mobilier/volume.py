"""Primitives métriques. X = droite vue de face, Y = profondeur, Z = haut.
La face avant pointe vers -Y. Les azimuts absolus sont comptés depuis +N,
positivement vers l'est. Toutes les transformations sont de déterminant +1.
"""
import math
from functools import lru_cache
from collections import defaultdict
import io
import numpy as np
from PIL import Image
from sources import C, dump, save

STEEL=(93,100,103)
PALE=(163,169,169)
COAL=(49,55,59)
BLACK=(28,30,33)
WHITE=(255,255,255)
TEX='mobilier_guillotiere'
MAT={'asphalt','concrete','paint','stone','metal','glass','grass','brick','wood','leaf','bark','earth','roof','screen','light','redlight','amberlight','greenlight'}

def dxy(bearing):
    a=math.radians(bearing)
    return np.array([math.sin(a),math.cos(a)])
def angle(v):
    return math.degrees(math.atan2(*v[:2]))%360.
def orient(bearing,tip=0,roll=0):
    c,s=math.cos(math.radians(180-bearing)),math.sin(math.radians(180-bearing))
    mat=np.array([[c,-s,0],[s,c,0],[0,0,1]],float)
    if tip:
        a,b=math.cos(math.radians(tip)),math.sin(math.radians(tip))
        mat=mat@np.array([[1,0,0],[0,a,-b],[0,b,a]])
    if roll:
        a,b=math.cos(math.radians(roll)),math.sin(math.radians(roll))
        mat=mat@np.array([[a,0,b],[0,1,0],[-b,0,a]])
    return mat
def variation(color,k):
    return tuple(np.clip(np.array(color)*k,0,255).astype('uint8'))
def basis(ab):
    ab=np.array(ab,dtype='float64');ab/=np.linalg.norm(ab)
    x=np.array([1.,0,0])if abs(ab[0])<.9 else np.array([0.,1,0])
    x-=ab*(x@ab);x/=np.linalg.norm(x)
    return np.stack((x,np.cross(ab,x),ab),axis=1)
@lru_cache(None)
def circle(n):
    a=np.arange(n)*math.tau/n
    return np.stack((np.cos(a),np.sin(a)),axis=1)
@lru_cache(None)
def rounded(w,h,r,k=3):
    if not r:return np.array([[-w/2,-h/2],[w/2,-h/2],[w/2,h/2],[-w/2,h/2]])
    r=min(r,w*.499,h*.499)
    ring=[]
    for i,(dx,dy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for a in np.linspace(i*math.pi/2,(i+1)*math.pi/2,k+1):
            ring.append([dx*(w*.5-r)+math.cos(a)*r,dy*(h*.5-r)+math.sin(a)*r])
    return np.array(ring)
@lru_cache(None)
def shell_faces(n,levels,cap_a=True,cap_b=True):
    """Faces vers l'extérieur d'une pile d'anneaux CCW croissant selon +Z."""
    pts=np.arange(n)
    out=[]
    for j in range(levels-1):
        a,b=pts+j*n,(pts+1)%n+j*n
        out.extend((np.stack((a,b,b+n),1),np.stack((a,b+n,a+n),1)))
    a=pts[1:-1]
    if cap_a:out.append(np.stack((a*0,a+1,a),1))
    if cap_b:out.append(np.stack((a*0,a,a+1),1)+(levels-1)*n)
    return np.concatenate(out).astype('int32')

class Atlas:
    """Atlas sRGB à marges étendues, UV origine en haut à gauche."""
    def __init__(self,width=4096,pad=12):
        self.size=width;self.pad=pad;self.textures={}
    def add(self,key,img):
        if key in self.textures:return key
        self.textures[key]=img.convert('RGB')
        return key
    def layout(self):
        canvas=Image.new('RGB',(self.size,self.size),(82,84,86))
        mapping={};x=y=row=0;p=self.pad
        for key,img in sorted(self.textures.items(),key=lambda z:(-z[1].height,-z[1].width,z[0])):
            w,h=img.size
            if x+w+2*p>self.size:y+=row;x=0;row=0
            if y+h+2*p>self.size or w+2*p>self.size:raise OverflowError('Atlas saturé '+key)
            img=Image.fromarray(np.pad(np.array(img),((p,p),(p,p),(0,0)),mode='edge'))
            canvas.paste(img,(x,y))
            mapping[key]=(np.array([x+p+.5,y+p+.5])/self.size,np.array([w-1,h-1])/self.size)
            row=max(row,h+2*p);x+=w+2*p
        out=io.BytesIO();canvas.save(out,'JPEG',quality=97,subsampling=0,optimize=True)
        save(C/'textures'/(TEX+'.jpg'),out.getvalue())
        dump(C/'atlas.json',{'size':self.size,'marge_px':p,'positions':{k:[*b,*s]for k,(b,s) in mapping.items()}})
        return mapping
class Scene:
    def __init__(self):
        self.batches=defaultdict(list);self.atlas=Atlas()
        self.pieces=[];self.tally=0
    def node(self,origin,bearing=180,role='decor'):
        return Node(self,origin,orient(bearing),role)
    def write(self):
        projection=self.atlas.layout()if self.atlas.textures else {}
        stats={};count=0
        for (mat,role,tex,group),items in sorted(self.batches.items()):
            v=[];f=[];c=[];st=[];n=0
            for verts,faces,cols,key,uv in items:
                v.append(verts);f.append(faces+n);c.append(cols);n+=len(verts)
                if tex:
                    add,scale=projection[key];st.append(uv*scale+add)
            v=np.concatenate(v).astype('float64')
            f=np.concatenate(f).astype('int32')
            c=np.concatenate(c).astype('uint8')
            name='_'.join(filter(bool,['mo',role,mat,tex,group]))
            if not np.all(np.isfinite(v)) or len(c)!=len(v)or int(f.min())<0 or int(f.max())>=len(v):raise ValueError(name)
            tri=v[f]
            area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2.
            if area.min()<=1e-10:raise ValueError('Faces dégénérées '+name+' '+str(area.min()))
            payload=dict(vertices=v,faces=f,color=c,role=np.array(role),material=np.array(mat))
            if tex:
                st=np.concatenate(st).astype('float32')
                if not(np.isfinite(st).all()and st.min()>=0 and st.max()<=1):raise ValueError(name)
                payload.update(uv=st,texture=np.array(tex))
            if group:payload['group']=np.array(group)
            out=io.BytesIO();np.savez_compressed(out,**payload)
            save(C/'meshes'/(name+'.npz'),out.getvalue())
            stats[name]={'vertices':len(v),'faces':len(f),'min':v.min(0).tolist(),'max':v.max(0).tolist(),'area_min':float(area.min())}
            count+=len(f)
        if count!=self.tally:raise ValueError('Nombre de triangles incorrect')
        dump(C/'controle-maillages.json',dict(faces=count,batches=stats))
        return count,len(stats)
class Node:
    def __init__(self,scene,pos,rot,role):
        self.scene=scene;self.pos=np.asarray(pos,dtype='float64');self.rot=rot;self.role=role
    def tr(self,pts):
        return np.asarray(pts,dtype='float64')@self.rot.T+self.pos
    def child(self,x=0,y=0,z=0,bearing=180,tip=0,roll=0,role=None):
        return Node(self.scene,self.tr([x,y,z]),self.rot@orient(bearing,tip,roll),role or self.role)
    def az(self,bearing):
        return Node(self.scene,self.pos,orient(bearing),self.role)
    def mesh(self,verts,faces,col=STEEL,mat='metal',role=None,group='',key='',uv=None):
        assert mat in MAT
        v=self.tr(verts);f=np.asarray(faces,dtype='int32')
        c=np.asarray(col,dtype='uint8')
        if c.ndim==1:c=np.broadcast_to(c,(len(v),3))
        if key:
            assert key in self.scene.atlas.textures and np.all(c==255)
            uv=np.asarray(uv,dtype='float32')
            assert uv.shape==(len(v),2)
        self.scene.batches[mat,role or self.role,TEX if key else '',group].append((v,f,c,key,uv))
        self.scene.tally+=len(f)
    def stack(self,x,y,profile,col=STEEL,mat='metal',n=12,scale=(1,1),cap=(True,True),**kw):
        """Surface de révolution, profil (z, rayon) du bas au sommet."""
        rings=[]
        for z,r in profile:
            ring=np.empty((n,3))
            ring[:,:2]=circle(n)*(np.asarray(scale)*r)+[x,y];ring[:,2]=z
            rings.append(ring)
        self.mesh(np.concatenate(rings),shell_faces(n,len(rings),*cap),col,mat,**kw)
    def pole(self,x,y,z0,z1,r,col=STEEL,mat='metal',n=12,r2=None,**kw):
        self.stack(x,y,[(z0,r),(z1,r if r2 is None else r2)],col,mat,n,**kw)
    def tube(self,a,b,r,col=STEEL,mat='metal',n=8,r2=None,cap=(True,True),**kw):
        a=np.array(a);b=np.array(b)
        xy=circle(n)@basis(b-a)[:,:2].T
        self.mesh(np.concatenate([a+xy*r,b+xy*(r if r2 is None else r2)]),shell_faces(n,2,*cap),col,mat,**kw)
    def path(self,pts,r,col=STEEL,mat='metal',n=6,loop=False,**kw):
        """Tube continu à section circulaire le long d'une courbe arbitraire."""
        p=np.array(pts,float)
        if loop:p=np.vstack([p,p[0]])
        seg=np.diff(p,axis=0);seg=seg/np.linalg.norm(seg,axis=1,keepdims=True)
        avg=seg[1:]+seg[:-1];avg=avg/np.linalg.norm(avg,axis=1,keepdims=True)
        start=seg[0]+seg[-1]if loop else seg[0];start/=np.linalg.norm(start)
        tang=np.vstack([start,avg,start if loop else seg[-1]])
        u=basis(start)[:,0];allrings=[]
        for pt,s in zip(p,tang):
            u=u-(u@s)*s;u/=np.linalg.norm(u)
            allrings.append(pt+(circle(n)@np.stack([u,np.cross(s,u)]))*r)
        if loop:allrings[-1]=allrings[0]
        self.mesh(np.concatenate(allrings),shell_faces(n,len(p),not loop,not loop),col,mat,**kw)
    def slab(self,ring,y0,y1,col=STEEL,mat='metal',**kw):
        """Extrusion convexe, contour CCW en (x,z) vu de l'avant. Y0 vers Y1."""
        assert y1>y0
        n=len(ring);a=np.empty((2,n,3));a[:,:,0]=ring[:,0];a[:,:,2]=ring[:,1]
        a[0,:,1]=y1;a[1,:,1]=y0
        self.mesh(a.reshape(-1,3),shell_faces(n,2),col,mat,**kw)
    def box(self,x,y,z,w,d,h,col=STEEL,mat='metal',r=0.,k=2,**kw):
        self.slab(rounded(w,h,r,k)+[x,z],y-d/2,y+d/2,col,mat,**kw)
    def screen(self,ring,y,key,mat='paint',uv=None,**kw):
        """Image dans un plan frontal, contour convexe (x,z) vu de l'avant."""
        ring=np.asarray(ring)
        if uv is None:
            uv=(ring-ring.min(0))/np.ptp(ring,axis=0);uv[:,1]=1-uv[:,1]
        v=np.empty((len(ring),3));v[:,0]=ring[:,0];v[:,2]=ring[:,1];v[:,1]=y
        a=np.arange(1,len(ring)-1)
        self.mesh(v,np.stack([a*0,a,a+1],axis=1),WHITE,mat,key=key,uv=uv,**kw)
    def decal(self,x,y,z,w,h,key,mat='paint',r=.0,**kw):
        self.screen(rounded(w,h,r)+[x,z],y,key,mat,**kw)
    def beam(self,a,b,w,d,col=STEEL,mat='metal',**kw):
        p=np.array(a);q=np.array(b);mid=(p+q)/2
        Node(self.scene,self.tr(mid),self.rot@basis(q-p),self.role).box(0,0,0,w,d,np.linalg.norm(q-p),col,mat,**kw)

