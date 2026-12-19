"""Construction des maillages géoréférencés et des ouvertures dans les plans CityGML."""
from array import array
from collections import defaultdict, Counter
import json, math, hashlib
import numpy as np
import shapely as sh
from shapely.geometry import Polygon
from scipy.spatial import cKDTree
from batie import CACHE
from atlas import rgb

# +X va vers la droite en regardant le mur depuis la rue, +Y monte et +Z sort du mur.
WHITE=(255,255,255)
PALETTE=('asphalt','concrete','paint','stone','metal','glass','grass','brick','wood','leaf','bark','earth','roof')
BOX_INDICES=(0,2,1, 0,3,2, 4,5,6, 4,6,7, 0,1,5, 0,5,4, 1,2,6, 1,6,5, 2,3,7, 2,7,6, 3,0,4, 3,4,7)
BOX_OPEN=BOX_INDICES[6:] # face cachée contre son support
def tone(c,a=1.):
    return tuple(min(255,max(0,round(a*x))) for x in rgb(c))

def valid_parts(g):
    if g.is_empty:return
    if g.geom_type=='Polygon':
        if g.area>1e-8:yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:yield from valid_parts(p)

def tri(g):
    """Triangles XY de toutes les composantes, sens CCW, trous respectés."""
    if g.is_empty:return np.empty((0,3,2))
    if not g.is_valid:g=sh.make_valid(g)
    out=[]
    for p in valid_parts(g):
        if not len(p.interiors) and len(p.exterior.coords)==4:
            out.append(np.asarray(p.exterior.coords)[:3,:2].reshape(1,3,2))
            continue
        try:
            triangles=sh.constrained_delaunay_triangles(p)
        except sh.errors.GEOSException:
            # Un angle de baie peut être confondu avec le segment voisin à
            # la précision flottante. Grille micronique locale avant reprise.
            triangles=sh.constrained_delaunay_triangles(sh.set_precision(p,.000001))
        coords=sh.get_coordinates(triangles)
        if len(coords):out.append(coords.reshape(-1,4,2)[:,:3].copy())
    if not out:return np.empty((0,3,2))
    xy=np.concatenate(out)
    a=xy[:,1]-xy[:,0];b=xy[:,2]-xy[:,0]
    signed=a[:,0]*b[:,1]-a[:,1]*b[:,0]
    if np.any(signed<0):xy[signed<0]=xy[signed<0,::-1]
    return xy[np.abs(signed)>1e-8]

class Soup:
    def __init__(self,needs_uv):
        self.v=array('d'); self.f=array('i'); self.c=bytearray()
        self.uv=array('f') if needs_uv else None
    def add(self,xyz,indices,color,uv=None):
        start=len(self.v)//3
        self.v.extend(xyz)
        count=len(xyz)//3
        self.f.extend(start+i for i in indices)
        self.c.extend(bytes(rgb(color))*count)
        if self.uv is not None:
            if uv is None or len(uv)!=2*count:raise ValueError('UV obligatoires')
            self.uv.extend(uv)
    def quad(self,a,b,c,d,color):
        self.add((*a,*b,*c,*d),(0,1,2,0,2,3),color)
    def triangles(self,xyz,color,uv=None):
        if xyz.size==0:return
        n=xyz.size//3
        self.add(xyz.ravel().tolist(),range(n),color,None if uv is None else uv.ravel().tolist())
    def arrays(self):
        n=len(self.v)//3
        return (np.frombuffer(self.v,dtype='d').reshape(n,3),np.frombuffer(self.f,'i').reshape(-1,3),
                np.frombuffer(self.c,'u1').reshape(n,3),
                np.frombuffer(self.uv,'f').reshape(n,2) if self.uv is not None else None)

class Scene:
    def __init__(self):
        self.parts=defaultdict(list)
        self.counter=Counter()
        self.summary=[]
    def extend(self,key,v,f,c,uv=None):
        if len(f)==0:return
        self.parts[key].append((v,f,c,uv))
    def export(self,folder=None):
        folder=folder or CACHE/'meshes'
        folder.mkdir(parents=True,exist_ok=True)
        stats=[]
        for (mat,role,tex),parts in sorted(self.parts.items()):
            assert mat in PALETTE and role in ('decor','barrier')
            v=np.vstack([q[0] for q in parts])
            counts=[len(q[0]) for q in parts]
            starts=np.cumsum([0]+counts[:-1],dtype=np.int32)
            f=np.vstack([q[1]+offset for q,offset in zip(parts,starts)]).astype(np.int32)
            c=np.vstack([q[2] for q in parts])
            uv=np.vstack([q[3] for q in parts]) if parts[0][3] is not None else None
            if not np.all(np.isfinite(v)) or not (np.all(f>=0) and np.all(f<len(v))):raise ValueError(mat)
            if uv is not None:
                if not (np.isfinite(uv).all() and uv.min()>=-.00001 and uv.max()<=1.00001):
                    raise ValueError(f'UV {mat} {tex} : {uv.min()}...{uv.max()}')
                uv=np.clip(uv,0.,1.)
            keep=np.empty(len(f),bool)
            for i in range(0,len(f),100000):
                ids=f[i:i+100000]
                e=v[ids[:,1]]-v[ids[:,0]];d=v[ids[:,2]]-v[ids[:,0]]
                keep[i:i+len(ids)]=np.linalg.norm(np.cross(e,d),axis=1)>1.e-7
            removed=int((~keep).sum())
            if removed:f=f[keep]
            file=folder/('_'.join(['lyon',mat,role]+([tex] if tex else []))+'.npz')
            payload=dict(vertices=v,faces=f,color=c,material=np.array(mat),role=np.array(role))
            if uv is not None:payload['uv']=uv.astype('f')
            if tex:payload['texture']=np.array(tex)
            tmp=file.with_suffix('.partial')
            with tmp.open('wb') as out:np.savez_compressed(out,**payload)
            tmp.replace(file)
            row=dict(file=file.name,vertices=len(v),triangles=len(f),degeneres_exclus=removed,
                     mini=np.round(v.min(axis=0),4).tolist(),maxi=np.round(v.max(axis=0),4).tolist())
            stats.append(row)
            print(file.name,len(f),'triangles',flush=True)
        report=dict(meshes=stats,triangles=sum(q['triangles'] for q in stats),
                    compteurs=dict(self.counter),facades=self.summary)
        (folder.parent/'rapport.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
        return report

    def roofs(self,b,atlas,original=None):
        region=atlas[b['id']]
        group=Soup(True)
        for i,rings in enumerate(b['Roof']):
            xy=[np.asarray(r) for r in rings]
            face=Polygon(xy[0][:,:2],[r[:,:2] for r in xy[1:]])
            t=tri(face)
            if not len(t):continue
            ref=np.vstack(xy); tree=cKDTree(ref[:,:2]);delta,ind=tree.query(t)
            z=ref[ind,2]
            if delta.max()>.005:
                # Si une face non valide doit être découpée, interpoler les nouveaux sommets.
                origin=ref[:,0:2].mean(axis=0)
                coef=np.linalg.lstsq(np.c_[ref[:,:2]-origin,np.ones(len(ref))],ref[:,2],rcond=None)[0]
                z=np.where(delta<.005,z,(t-origin)@coef[:2]+coef[2])
            xyz=np.concatenate([t,z[:,:,None]],axis=-1)
            # Les texels viennent du toit mesuré avant le recalage du pied.
            initial=np.vstack(original['Roof'][i])[ind,:2] if original is not None else t
            group.triangles(xyz,WHITE,region.uv(initial))
            self.counter['pans_toiture']+=1
        self.extend(('roof','decor',region.name),*group.arrays())

class Wall:
    def __init__(self,scene,w,b,level,atlas=None):
        self.scene=scene; self.w=w;self.b=b
        self.atlas=atlas
        self.L=w['length'];self.H=w['top']-level
        self.base=level
        self.origin=np.array([*w['left'],level])
        self.regions={}
        self.cuts=[]
        self.pieces=[];off=[]
        for piece in w.get('pieces',[w]):
            rings=b['Wall'][piece['index']]
            arr=[np.asarray(x) for x in rings]
            local=[self.local(x) for x in arr]
            p=Polygon(local[0],[r for r in local[1:]])
            self.pieces.extend(valid_parts(sh.make_valid(p)))
            for end in [piece['left'],piece['right']]:
                q=end-w['left'];off.append((q@w['u'],q@w['normal']))
        if not self.pieces:raise ValueError(w['key'])
        # Soudure exacte des deux pans du numéro 1 de la rue de la Barre.
        self.offset=np.array(sorted(off))
        self.shape=sh.union_all(self.pieces,grid_size=.00001)
        self.holes=[];self.nwindows=0;self.nshops=0
        self.mattone='d0beaa'
    def local(self,xyz):
        a=xyz-self.origin
        return np.column_stack([a[:,:2]@self.w['u'],a[:,2]])
    def world(self,local):
        depth=local[:,2]
        if len(self.offset)>2:depth=depth+np.interp(local[:,0],*self.offset.T)
        xy=self.origin[:2]+local[:,0,None]*self.w['u']+depth[:,None]*self.w['normal']
        return np.c_[xy,self.base+local[:,1]]
    def soup(self,mat,role='decor',tex=''):
        key=(mat,role,tex)
        if key not in self.regions:self.regions[key]=Soup(bool(tex) or mat=='glass')
        return self.regions[key]

    def panel(self,geom,depth,color,mat='stone',role='decor',tex=None,uvbox=None):
        xy=tri(geom)
        if not len(xy):return
        xyz=np.empty((len(xy),3,3));xyz[:,:,:2]=xy;xyz[:,:,2]=depth
        uv=None
        if tex is not None:uv=tex.uv(xy);color=WHITE
        if mat=='glass':
            a,b,c,d=geom.bounds if uvbox is None else uvbox
            # Un îlot topologique par baie. L'assembleur attribue la même graine
            # de parallaxe à tous les triangles qui partagent ces sommets.
            points,faces=np.unique(xy.reshape(-1,2),axis=0,return_inverse=True)
            glass=np.c_[points,np.full(len(points),depth)]
            if len(self.offset)>2:
                # Une baie traversant la pliure de façade garde des vitres planes.
                ends=[a,c]
                glass[:,2]+=np.interp(points[:,0],ends,np.interp(ends,*self.offset.T))-np.interp(points[:,0],*self.offset.T)
            uv=(points-[a,d])/[max(.0001,c-a),min(-.0001,b-d)]
            self.soup(mat,role).add(glass.ravel().tolist(),faces.ravel().tolist(),color,uv.ravel().tolist())
            return
        self.soup(mat,role,tex.name if tex else '').triangles(xyz,color,uv)

    def cut(self,shape):
        if not shape.is_valid or shape.area<.01 or not self.shape.buffer(.002).covers(shape):return False
        for other in self.holes:
            if shape.intersects(other):return False
        self.holes.append(shape)
        return True

    def closure(self,colour='d2c3ad'):
        total=0.
        holes=sh.union_all(self.holes)
        for original in self.pieces:
            s=original.difference(holes) if self.holes else original
            total+=s.area
            if self.atlas is None:
                self.panel(s,0,colour,role='barrier')
            else:
                z=self.atlas.y1
                left,bottom,right,top=s.bounds
                self.panel(s.intersection(sh.box(left-.1,z,right+.1,self.H+.1)),0,WHITE,role='barrier',tex=self.atlas)
                self.panel(s.intersection(sh.box(left-.1,bottom-.1,right+.1,z)),0,colour,role='barrier')
        if self.holes and abs(self.shape.area-total-holes.area)>.005:
            raise ValueError(('Découpe incohérente',self.w['key'],self.shape.area-total-holes.area))

    def publish(self):
        nt=0
        for key,s in self.regions.items():
            v,f,c,uv=s.arrays()
            if len(f):
                self.scene.extend(key,self.world(v),f,c,uv)
                nt+=len(f)
        self.scene.counter['murs']+=1
        if self.w.get('tag'):
            self.scene.summary.append(dict(tag=self.w['tag'],id=self.w['id'],indices=self.w['indices'],
               longueur=round(float(self.L),3),hauteur=round(float(self.H),3),
               niveau=round(float(self.base),3),normale=np.round(self.w['normal'],5).tolist(),
               triangles=nt,fenetres=self.nwindows,devantures=self.nshops,decoupes=len(self.holes),
               atlas=self.atlas.name if self.atlas else None))
    def box(self,x0,y0,d0,x1,y1,d1,color,mat='stone',role='decor',back=False):
        if x1-x0<.0005 or y1-y0<.0005 or d1-d0<.0005:return
        self.soup(mat,role).add((x0,y0,d0,x1,y0,d0,x1,y1,d0,x0,y1,d0,
                                 x0,y0,d1,x1,y0,d1,x1,y1,d1,x0,y1,d1),
                                 BOX_INDICES if back else BOX_OPEN,color)

    def skirt(self,points,d0,d1,color,mat='stone',role='decor',loop=True):
        s=self.soup(mat,role)
        for (x,y),(xx,yy) in zip(points,list(points[1:])+([points[0]] if loop else [])):
            if abs(x-xx)+abs(y-yy)<1e-6:continue
            s.quad((x,y,d0),(xx,yy,d0),(xx,yy,d1),(x,y,d1),color)
    def relief(self,points,d0,d1,color,mat='stone',role='decor'):
        self.skirt(points,d0,d1,color,mat,role)
        self.panel(Polygon(points),d1,color,mat,role)
    def beam(self,x,y,x1,y1,d,width,color,mat='metal',solid=False):
        """Segment mouluré dans le plan de façade, léger ou extrudé."""
        l=math.hypot(x1-x,y1-y)
        if l<.0001:return
        a=(y-y1)*.5*width/l; b=(x1-x)*.5*width/l
        poly=[(x-a,y-b),(x1-a,y1-b),(x1+a,y1+b),(x+a,y+b)]
        self.soup(mat).quad(*[(u,v,d) for u,v in poly],color)
        if solid:self.skirt(poly,d-width,d,color,mat)
    def tube(self,x,ym,yM,d,r,color,mat='metal',sides=9):
        """Descente pluviale ou garde-corps. Cylindre suivant +Y local."""
        soup=self.soup(mat)
        for i in range(sides):
            a=i*math.tau/sides;b=(i+1)*math.tau/sides
            x0=x+r*math.cos(a);d0=d+r*math.sin(a)
            x1=x+r*math.cos(b);d1=d+r*math.sin(b)
            soup.quad((x0,ym,d0),(x0,yM,d0),(x1,yM,d1),(x1,ym,d1),color)
