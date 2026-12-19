"""Contrôles CPU rapides, sans chargement de moteur de jeu ni de Blender."""
from atelier import *
def assemblage(lots):
 if not isinstance(lots,(list,tuple)):lots=list(lots)
 vv=[];ff=[];cc=[];s=0
 for v,f,c in lots:
  vv.append(v);ff.append(f+s);cc.append(c);s+=len(v)
 return np.concatenate(vv),np.concatenate(ff),np.concatenate(cc)
def mesh(scene):
 return assemblage([(v,f,c)for mat,role,v,f,c,m in paquets(scene)])
def fichiers(noms):
 lots=[]
 for p in noms:
  with np.load(p,allow_pickle=False)as data:
   v=data['vertices']-Origin
   col=data['color']
   if not col.ndim or col.ndim==1:col=np.broadcast_to(col,(len(v),3))
   lots.append((v,data['faces'],col))
 return assemblage(lots)
def normal(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-12)
def proj(scene,cam,cible,largeur,px=(920,550),sol=0.,shadow=True,persp=False,ss=2):
 W,H=px;W*=ss;H*=ss
 cible=np.array(cible);cam=np.array(cam);axe=normal(cible-cam);dist=np.linalg.norm(cible-cam)
 droite=normal(np.cross(axe,Z));haut=np.cross(droite,axe)
 v,f,c=mesh(scene)if isinstance(scene,Scene)else scene
 img=np.full((H,W,3),[222,225,222],np.uint8)
 if persp:
  horizon=H*.5+(axe[2]/max(.001,haut[2]))*(dist*W/largeur)
  img[:int(max(0,horizon)),:]=[224,212,190]
 sun=normal(np.array([.56,-.44,1.]))
 def pixel(pts):
  en_cam=(pts-cam)@np.column_stack([droite,-haut,axe])
  size=(dist/np.maximum(.05,en_cam[:,2:]))if persp else 1.
  return (np.clip(en_cam[:,:2]*(W/largeur)*size+np.array([W/2,H/2]),-3*W,3*W)+.5).astype('int32'),en_cam[:,2]
 def dessine(points,f,c,xy):
  chevauche=(points[:,:,0].max(axis=1)>=0)&(points[:,:,0].min(axis=1)<W)&(points[:,:,1].max(axis=1)>=0)&(points[:,:,1].min(axis=1)<H)
  i=np.flatnonzero(chevauche)
  index=i[np.argsort(-xy[i],kind='stable')]
  for k in index.tolist():cv.fillConvexPoly(img,points[k],tuple(int(x)for x in c[k][::-1]))
 if shadow:
  pp,zz=pixel(v-sun*((v[:,2:]-sol)/sun[2]))
  s=np.zeros((H,W),np.uint8)
  for t in pp[f]:cv.fillConvexPoly(s,t,255)
  img[:]=(img*(1.-cv.GaussianBlur(s,(11,11),2.3)[...,None]*.24/255)).astype('u1')
 pp,zz=pixel(v)
 rho=zz[f];mask=(rho.min(axis=1)>.021)&(rho.mean(axis=1)<dist*8)
 f=f[mask]
 t=v[f]
 n=normal(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]))
 vue=normal(cam-t.mean(axis=1))if persp else -axe
 facing=(n*vue).sum(-1)>1.e-7
 lum=.64+np.clip(n@sun,0.,1.)*.56+np.clip(n[:,2],0.,1.)*.085
 espec=.085*np.clip(np.sum(n*normal(sun+vue),axis=-1),0.,1.)**12
 col=np.clip(c[f].mean(axis=1)*lum[:,None]+espec[:,None]*255,0,255).astype('uint8')
 dessine(pp[f[facing]],f[facing],col[facing],zz[f[facing]].mean(axis=1))
 return cv.resize(img,px,interpolation=cv.INTER_AREA)
def ecrit(nom,im):
 assert cv.imwrite(str(C/('controle-'+nom+'.png')),im)
if __name__=='__main__':
 from motos import two_wheeler,trottinette,ROUGE,BLEU,BLANC
 for genre,col,c,v in [('sport',ROUGE,False,True),('retro',BLANC,True,False),('route',BLEU,False,False),('trottinette',BLEU,False,False)]:
  s=Scene()
  if genre=='trottinette':trottinette(s.node([0,0,0]))
  else:two_wheeler(s.node([0,0,0]),genre,col,c,v,steer=5)
  a=proj(s,[2.1,-3.3,1.52],[0.,0.,.61],2.42,(620,445),persp=True)
  b=proj(s,[3.2,1.6,1.71],[0.,0.,.52],2.49,(620,445),persp=True)
  ecrit(genre,np.hstack([a,b]))

