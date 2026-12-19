"""Petits ouvrages et modèles du quai, en mètres, repère terrain absolu à la sortie."""
from releves import *
from collections import defaultdict,Counter
import io,shapely as sh
sys.path.append(str(R/'Outils/mobilier'))
from volume import Scene,Node,orient,angle,basis,circle,rounded,shell_faces,variation
from emplacements import Surface
from cycles import cycle,rack
from survey import ground
INOX=(171,174,171)
COAL=(49,53,55)
FER=(64,69,67)
GRIS=(94,99,102)
NOIR=(28,30,31)
PNEU=(31,32,34)
CIRE=(39,42,45)
CREME=(207,201,187)
BLANC=(218,217,207)
FEU=(181,41,33)
LENTILLE=(191,202,198)
BORD=(162,161,154)
Z=np.array([0.,0.,1.])
Origin=np.r_[O,0.]
def ecrire(path,data):
 tmp=path.with_suffix(path.suffix+'.tmp')
 tmp.write_bytes(data)
 tmp.replace(path)
def sauvegarder(path,data):
 ecrire(path,(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8'))
def misechelle(m,facteur):
 return Node(m.scene,m.pos,m.rot@np.diag(np.broadcast_to(np.array(facteur,dtype='float64'),3)),m.role)
def paquets(scene):
 for (mat,role,tex,grp),lots in sorted(scene.batches.items()):
  assert not tex and not grp
  v=[];f=[];c=[];n=0
  for verts,faces,couleurs,key,uvs in lots:
   v.append(verts);f.append(faces+n);c.append(couleurs);n+=len(verts)
  V=np.concatenate(v).astype('float64')
  F=np.concatenate(f).astype('int32')
  Cc=np.concatenate(c).astype('uint8')
  assert np.isfinite(V).all() and len(Cc)==len(V) and F.max()<len(V) and F.min()>=0
  tri=V[F]
  area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)*.5
  if area.min()<=1.e-10:raise ValueError((mat,role,area.min(),tri[area.argmin()]))
  yield mat,role,V,F,Cc,float(area.min())
def sauver_lots(scene,repertoire,prefixe):
 lots=[]
 for mat,role,v,f,c,m in paquets(scene):
  name=f'{prefixe}_{role}_{mat}.npz'
  buf=io.BytesIO()
  np.savez_compressed(buf,vertices=v,faces=f,color=c,role=np.array(role),material=np.array(mat))
  raw=buf.getvalue()
  ecrire(repertoire/name,raw)
  lots.append(dict(fichier=name,role=role,matiere=mat,triangles=len(f),sommets=len(v),aire_min_m2=m,sha256=hashlib.sha256(raw).hexdigest(),
                   min=v.min(0).round(5).tolist(),max=v.max(0).round(5).tolist()))
 assert sum(b['triangles']for b in lots)==scene.tally
 return lots
class Sol(Surface):
 def __init__(self):
  super().__init__()
  for k in ['marches-hotel-dieu']:
   with np.load(R/'Cache/voirie/meshes'/(k+'.npz'),allow_pickle=False)as data:
    v=data['vertices'].copy()-Origin
    t=v[data['faces']]
   mask=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2]>1.e-8
   t=t[mask]
   self.layers.insert(0,(k,t,sh.STRtree(sh.box(*t[:,:,:2].min(axis=1).T,*t[:,:,:2].max(axis=1).T))))
class Jeu:
 def __init__(self):
  self.sol=Sol();self.world=Scene();self.proto={};self.modeles={};self.positions={};self.rapports={}
 def modele(self,k,construire,description,role='decor',**detail):
  if k not in self.proto:
   s=Scene()
   construire(s.node([0,0,0],role=role))
   self.proto[k]=list(paquets(s))
   lots=sauver_lots(s,C/'prototypes',k)
   self.modeles[k]=dict(description=description,fichiers=lots,triangles=s.tally,**detail)
  return k
 def disposer(self,nom,modele,xy,az,type,source,*,z=None,tip=0.,roll=0.,r=1.,**info):
  xy=np.asarray(xy,dtype='float64')
  h,support=self.sol.sample(*xy)
  if z is None:z=h
  assert nom not in self.positions
  ancre=np.r_[O+xy,z]
  rot=orient(az,tip,roll)@np.diag(np.broadcast_to(np.array(r,dtype='float64'),3))
  assert np.linalg.det(rot)>0
  self.positions[nom]=dict(modele=modele,type=type,source=source,E=float(ancre[0]),N=float(ancre[1]),H=float(z),support=support,
                           az=float(az%360),transformation=rot.tolist(),**info)
  m=Node(self.world,ancre,rot,'decor')
  for mat,role,v,f,c,_ in self.proto[modele]:m.mesh(v,f,c,mat,role)
  return m
 def essieux(self,nom,modele,xy,az,type,source,points,**info):
  """Deux contacts théoriques sur l'axe X du véhicule. Double interpolation sur les triangles."""
  a,b=points
  vect=orient(az)[:2,0]
  zd=self.sol.z(*(xy+vect*a));zf=self.sol.z(*(xy+vect*b))
  slope=(zf-zd)/(b-a)
  angle=-math.degrees(math.atan(slope))
  return self.disposer(nom,modele,xy,az,type,source,z=zd-a*slope,roll=angle,contacts_x_m=[a,b],**info)
 def sauver(self):
  lots=sauver_lots(self.world,C/'meshes','courmont')
  meta=dict(crs='EPSG:2154',altitude='IGN69',unite='m',
   local='X longitudinal pour les véhicules, Y gauche, Z vertical. Transformation appliquée à un vecteur colonne puis translation E,N,H.',
   avertissement='Les prototypes sont déjà instanciés dans meshes. Ne pas ajouter les deux représentations simultanément.',
   modeles=self.modeles,positions=self.positions)
  sauvegarder(C/'implantation.json',meta)
  sauvegarder(C/'implantation.geojson',dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=[
   dict(type='Feature',id=k,geometry=dict(type='Point',coordinates=[p['E'],p['N'],p['H']]),properties={'nom':k,**{j:w for j,w in p.items()if j not in ['transformation','contacts_x_m']}})
   for k,p in self.positions.items()]))
  stats=dict(triangles=self.world.tally,sommets=sum(b['sommets']for b in lots),lots=lots,modeles=len(self.modeles),
             implantations=dict(Counter(i['type']for i in self.positions.values())),**self.rapports)
  sauvegarder(C/'controle.json',stats)
  print('Courmont',self.world.tally,'triangles,',len(lots),'lots,',len(self.modeles),'modèles.',stats['implantations'])
def quad(m,a,b,c,d,clr,mat='metal',role=None):
 m.mesh([a,b,c,d],[[0,1,2],[0,2,3]],clr,mat,role)
def pale(m,origin,ex,ey,col,mat='paint'):
 a=np.asarray(origin);x=np.asarray(ex);y=np.asarray(ey)
 quad(m,a-x-y,a+x-y,a+x+y,a-x+y,col,mat)
def volume(m,rings,col,mat='metal',role=None,cap=(True,True)):
 """Anneaux en XYZ, CCW vus depuis l'extrémité positive de l'axe."""
 verts=np.concatenate(rings)
 m.mesh(verts,shell_faces(len(rings[0]),len(rings),*cap),col,mat,role)
def carrosserie(m,prof,col,mat='metal',k=3):
 """Enveloppe de sections X croissantes, profil (x, z, largeur, hauteur, rayon)."""
 rings=[]
 for x,z,w,h,r in prof:
  yz=rounded(w,h,r,k)+[0,z]
  rings.append(np.column_stack([np.full(len(yz),x),yz]))
 volume(m,rings,col,mat)
def inclinee(m,prof,col,mat='metal',k=3,role=None,cap=(True,True)):
 """Sections Z croissantes, profil (z, x, longueur, largeur, rayon)."""
 rings=[]
 for z,x,w,d,r in prof:
  xy=rounded(w,d,r,k)+[x,0]
  rings.append(np.column_stack([xy,np.full(len(xy),z)]))
 volume(m,rings,col,mat,role,cap)
def bague(m,x,y,z,r,rr,col,n=24,l=6,width=1.,mat='metal'):
 """Tore à section elliptique autour de Y. Anneaux CCW vus depuis +Y."""
 theta=np.arange(n)*math.tau/n
 phi=(np.arange(l)+.5)*math.tau/l
 a,b=np.meshgrid(theta,phi,indexing='ij')
 v=np.stack([x+(r+rr*np.cos(b))*np.cos(a),y+rr*width*np.sin(b),z+(r+rr*np.cos(b))*np.sin(a)],axis=-1).reshape(-1,3)
 i=np.arange(n*l).reshape(n,l)
 j=np.roll(i,-1,axis=1);k=np.roll(i,-1,axis=0);q=np.roll(k,-1,axis=1)
 f=np.stack([np.stack([i,j,q],-1),np.stack([i,q,k],-1)]).reshape(-1,3)
 m.mesh(v,f,col,mat)

