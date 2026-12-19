"""Petites primitives métriques pour la pierre de taille et les couvertures de l'Hôtel-Dieu.
Repère de façade direct (u vers la droite en regardant le mur, z vers le haut, d vers la rue).
Les faces des ouvertures sont coupées dans la maçonnerie, jamais plaquées sur un mur plein.
"""
from releves import *
from math import sin,cos,pi,sqrt,hypot
from collections import defaultdict
from functools import lru_cache

# Teintes sRGB de base. La patine, les joints fins et les reflets sont ajoutés par le matériau UE.
PIERRE=(210,201,181)
CRAIE=(222,212,191)
IVOIRE=(229,220,201)
SOCLE=(196,185,165)
TAILLE=(207,196,176)
OMBRE=(150,137,118)
JOINT=(104,98,88)
ARDOISE=(65,64,69)
ZINC=(113,119,124)
PLOMB=(92,97,103)
FONTE=(56,57,57)
NOIR=(35,39,43)
BRONZE=(102,91,67)
OR=(208,159,74)
PATINE=(108,142,130)
CUIVRE=(138,163,148)
VERRE=(79,102,118)
TOILE=(199,194,181)
TERRE=(160,103,79)

def nuance(c,k=1.):
 return tuple(max(0,min(255,round(x*k)))for x in c)
def boucle(n,a=0,b=2*pi):
 return np.linspace(a,b,n,endpoint=False)
def rectangle(l,r,z,h):
 return [(l,z),(r,z),(r,h),(l,h)]
def cintre(x,w,z,h,n=18):
 r=w/2
 return [(x-r,z),(x+r,z)]+[(x+r*cos(a),h-r+r*sin(a))for a in np.linspace(0,pi,n+1)]
def ellipse(x,z,r,s=None,n=28):
 if s is None:s=r
 return [(x+r*cos(a),z+s*sin(a))for a in boucle(n)]
def aire(p):
 return sum(a[0]*b[1]-a[1]*b[0]for a,b in zip(p,p[1:]+p[:1]))*.5
def propre(p):
 p=list(p)
 if np.linalg.norm(np.asarray(p[0])-p[-1])<1e-8:p=p[:-1]
 return p if aire(p)>0 else p[::-1]
def perimetre(p,d):
 return np.array([(x,z,d)for x,z in p],dtype=np.float64)
@lru_cache(maxsize=256)
def eventail(n):
 return np.array([(0,i,i+1)for i in range(1,n-1)],'i')
@lru_cache(maxsize=128)
def ruban(n,ferme=True):
 b=np.arange(n if ferme else n-1,dtype='i')
 c=(b+1)%n
 return np.vstack([np.column_stack([b,c,c+n]),np.column_stack([b,c+n,b+n])])
def triangles(poly):
 """Triangulation contrainte, en conservant les trous de toutes les portes et baies."""
 if poly.is_empty or poly.area<1e-7:return
 p=sh.get_coordinates(sh.constrained_delaunay_triangles(poly))
 if not len(p):return
 p=p.reshape(-1,4,2)[:,:3]
 orient=(p[:,1,0]-p[:,0,0])*(p[:,2,1]-p[:,0,1])-(p[:,2,0]-p[:,0,0])*(p[:,1,1]-p[:,0,1])
 p[orient<0]=p[orient<0,::-1]
 return p
class Atelier:
 def __init__(self):
  self.parts=defaultdict(list)
  self.count=defaultdict(int)
  self.phase='ensemble'
 def ajoute(self,v,f,c,m='stone',r='decor',uv=None):
  if len(f)==0:return
  assert (m=='glass')==(uv is not None)
  key=(m,r)
  self.parts[key].append((v,f+self.count[key],np.broadcast_to(c,(len(v),3)),uv))
  self.count[key]+=len(v)
 def export(self):
  stats={}
  for (m,r),donnees in self.parts.items():
   nom=f'hotel_{r}_{m}'
   vert,faces,couleurs,uv=zip(*donnees)
   pos=np.vstack(vert).astype('f8')
   col=np.vstack(couleurs).astype('u1')
   f=np.vstack(faces).astype('i4')
   assert np.isfinite(pos).all()
   if m=='glass':
    t=np.vstack(uv).astype('f4')
    assert np.isfinite(t).all() and t.min()>=-.00001 and t.max()<=1.00001
   # Soude uniquement à attributs égaux y compris les UV des fenêtres.
   index=np.column_stack([np.rint(pos*1e5),col]+([np.rint(t*1e6)]if m=='glass' else []))
   _,i,inv=np.unique(index,axis=0,return_index=True,return_inverse=True)
   pos=pos[i];col=col[i];f=inv.reshape(-1)[f].astype('i4')
   a,b,d=pos[f].transpose(1,0,2)
   f=f[np.linalg.norm(np.cross(b-a,d-a),axis=1)>1.e-7]
   _,i2=np.unique(np.sort(f,axis=1),axis=0,return_index=True)
   f=f[np.sort(i2)]
   used,remap=np.unique(f,return_inverse=True)
   f=remap.reshape(-1,3).astype('i4')
   extra={'uv':t[i][used]}if m=='glass' else {}
   np.savez_compressed(CACHE/'meshes'/(nom+'.npz'),vertices=pos[used]+O,faces=f,color=col[used],material=np.array(m),role=np.array(r),**extra)
   stats[nom]=[len(used),len(f)]
   print(nom,*stats[nom])
  print('Total',np.sum(list(stats.values()),axis=0))
  return stats

class Plan:
 def __init__(self,atelier,a,b):
  self.M=atelier
  self.a=np.array(a[:2]);self.b=np.array(b[:2])
  self.L=np.linalg.norm(self.b-self.a)
  self.t=(self.b-self.a)/self.L
  self.n=np.array([self.t[1],-self.t[0]])
  self.origine=np.array([*self.a,0])
  self.base=np.array([[*self.t,0],[0,0,1],[*self.n,0]])
 def xy(self,x,d):return self.a+self.t*x+self.n*d
 def sub(self,x1,d1,x2,d2):return Plan(self.M,self.xy(x1,d1),self.xy(x2,d2))
 def xyz(self,p):
  return np.asarray(p)@self.base+self.origine
 def mesh(self,v,f,c=PIERRE,m='stone',r='decor',uv=None):
  self.M.ajoute(self.xyz(v),np.asarray(f,dtype='i4'),c,m,r,uv)
 def fan(self,v,c=PIERRE,m='stone',r='decor',uv=None):
  self.mesh(v,eventail(len(v)),c,m,r,uv)
 def plane(self,poly,d,c=PIERRE,m='stone',r='decor'):
  a=triangles(poly)
  if a is None:return
  a=a.reshape(-1,2)
  self.mesh(np.column_stack([a,np.full(len(a),d)]),np.arange(len(a),dtype='i').reshape(-1,3),c,m,r)
 def plat(self,p,d,c=PIERRE,m='stone',r='decor'):
  self.fan(perimetre(propre(p),d),c,m,r)
 def vitre(self,p,d,c=VERRE):
  p=np.array(propre(p))
  uv=(p-p.min(0))/np.ptp(p,axis=0)
  uv[:,1]=1-uv[:,1]
  self.fan(np.column_stack([p,np.full(len(p),d)]),c,'glass','decor',uv)
 def pont(self,a,b,c=PIERRE,m='stone',r='decor',ferme=True):
  assert len(a)==len(b)
  self.mesh(np.vstack([a,b]),ruban(len(a),ferme),c,m,r)
 def epais(self,p,d1,d2,c=PIERRE,m='stone',r='decor',dos=False):
  p=propre(p)
  assert d2>d1
  a=perimetre(p,d1);b=perimetre(p,d2)
  self.pont(a,b,c,m,r)
  self.fan(b,c,m,r)
  if dos:self.fan(a[::-1],c,m,r)
 def bloc(self,l,h,z1,z2,d1,d2,c=PIERRE,m='stone',r='decor',dos=False):
  assert h>l and z2>z1 and d2>d1,(l,h,z1,z2,d1,d2)
  p=[[l,z1,d1],[h,z1,d1],[h,z2,d1],[l,z2,d1],[l,z1,d2],[h,z1,d2],[h,z2,d2],[l,z2,d2]]
  self.mesh(p,boite_faces if dos else boite_faces[:-2],c,m,r)
 def retourne(self,p,d1,d2,c=SOCLE,m='stone',r='decor'):
  # Paroi intérieure de l'embrasure, d extérieur -> d intérieur
  self.pont(perimetre(p,d2),perimetre(p,d1),c,m,r)
 def profil(self,p,q,d1,d2,c=PIERRE,m='stone',r='decor'):
  # p contour intérieur, q contour extérieur (même ordre, sens trigonométrique)
  self.pont(perimetre(q,d2),perimetre(p,d1),c,m,r)
 def reglet(self,l,h,z1,z2,d,c=PIERRE,m='stone'):
  self.fan([[l,z1,d],[h,z1,d],[h,z2,d],[l,z2,d]],c,m)
 def moulure(self,l,h,section,c=PIERRE,m='stone',bouts=True):
  # section (altitude, projection), du bas vers le haut, parement vu depuis la rue
  v=np.array([(x,z,d)for x in (l,h)for z,d in section])
  self.mesh(v,ruban(len(section),False)[:,::-1],c,m)
  if bouts:
   a=triangles(sh.Polygon(section))
   if a is None:return
   a=a.reshape(-1,2)
   ix=np.arange(len(a),dtype='i4').reshape(-1,3)
   for x,f in [(l,ix[:,::-1]),(h,ix)]:
    self.mesh(np.column_stack([np.full(len(a),x),a]),f,c,m)
 def tige(self,a,b,r,c=PIERRE,m='stone',n=6,r2=None,ferme=True):
  if r2 is None:r2=r
  a,b=np.array(a),np.array(b)
  v=b-a;v=v/np.linalg.norm(v)
  p=np.cross(v,[0,1,0]if abs(v[1])<.9 else [0,0,1])
  p/=np.linalg.norm(p)
  q=np.cross(v,p)
  ring=cosn(n)*p+sinn(n)*q
  self.pont(a+r*ring,b+r2*ring,c,m)
  if ferme:
   self.fan((a+r*ring)[::-1],c,m)
   self.fan(b+r2*ring,c,m)
 def tour(self,x,d,sections,c=PIERRE,m='stone',n=12,plat=False,cap=False):
  rings=[]
  for z,rx,*autres in sections:
   ry=autres[0]if autres else rx
   if plat:
    rings.append(self.rectxy(x,d,rx,ry,z))
   else:
    rings.append(np.column_stack([x+sinn(n)*rx,np.full(n,z),d+cosn(n)*ry]))
  for a,b in zip(rings,rings[1:]):self.pont(a,b,c,m)
  if cap:
   self.fan(rings[0][::-1],c,m)
   self.fan(rings[-1],c,m)
 @staticmethod
 def rectxy(x,d,rx,ry,z):
  return np.array([[x-rx,z,d+ry],[x+rx,z,d+ry],[x+rx,z,d-ry],[x-rx,z,d-ry]])
 def oeuf(self,x,z,d,rx,rz,rd,c=PIERRE,m='stone',n=10,k=6):
  self.tour(x,d,[(z+sin(a)*rz,max(0.,cos(a))*rx,max(0.,cos(a))*rd)for a in np.linspace(-pi/2,pi/2,k+1)],c,m,n,cap=True)
@lru_cache
def cosn(n):return np.cos(boucle(n))[:,None]
@lru_cache
def sinn(n):return np.sin(boucle(n))[:,None]
boite_faces=np.vstack([ruban(4),[[4,5,6],[4,6,7],[0,2,1],[0,3,2]]])

