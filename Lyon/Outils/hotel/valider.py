"""Contrôle du format de livraison, des emprises et des cotes observées.
La distance aux relevés ne constitue pas un certificat d'exactitude de tout l'édifice.
"""
from hotel import *
from toiture import nuage
from panoramas import records
import hashlib

def distances(tris,origine,direction):
 # Intersection rayon-triangle à double face (Möller-Trumbore), en mètres.
 e1=tris[:,1]-tris[:,0];e2=tris[:,2]-tris[:,0]
 dot=lambda u,v:np.sum(u*v,axis=1)
 p=np.cross(direction,e2)
 det=dot(p,e1)
 ok=np.abs(det)>1.e-9
 inv=np.divide(1.,det,out=np.zeros_like(det),where=ok)
 rel=origine-tris[:,0]
 s=dot(rel,p)*inv
 q=np.cross(rel,e1)
 t=dot(q,direction)*inv
 d=dot(q,e2)*inv
 hit=ok&(s>=-1.e-9)&(t>=-1.e-9)&(s+t<=1.+1.e-9)&(d>=0)
 return d[hit]
def verifier():
 out={};noeuds=0;tri=0
 sommets=[]
 obstacle=[]
 meshes={}
 for p in sorted((CACHE/'meshes').glob('hotel_*.npz')):
  a=np.load(p,allow_pickle=False)
  v=a['vertices'];f=a['faces'];c=a['color']
  mater=str(a['material']);role=str(a['role'])
  assert mater in {'stone','glass','roof','metal','ardoise','zinc','paint'}
  assert role in {'decor','barrier'}
  assert p.stem==f'hotel_{role}_{mater}'
  assert v.ndim==2 and f.ndim==2 and v.shape[1]==f.shape[1]==3
  assert f.min()>=0 and f.max()<len(v)
  assert c.shape==v.shape and c.dtype=='u1'
  assert v.dtype=='f8' and f.dtype=='i4'
  assert np.isfinite(v).all()
  assert np.all(v.min(0)>=[842653,6519191,165])and np.all(v.max(0)<=[842823,6519502,230])
  t=v[f]
  sommets.append(v-O)
  if role=='barrier':obstacle.append(t-O)
  norm=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
  s=np.linalg.norm(norm,axis=1)*.5
  assert s.min()>1e-8
  if mater=='glass':
   assert a['uv'].dtype=='f4' and a['uv'].shape==(len(v),2)
   assert a['uv'].min()>=0 and a['uv'].max()<=1
   uv=a['uv'][f]
   ds=np.linalg.det(uv[:,1:]-uv[:,:1])
   assert ds.max()<=0
  if mater=='roof':assert np.min(norm[:,2])>0
  meshes[p.stem]=dict(vertices=len(v),triangles=len(f),aire_min_m2=float(s.min()),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
  noeuds+=len(v);tri+=len(f)
  print(p.stem,len(v),len(f),'minimum',s.min().round(9))
 out['meshes']=meshes
 out['totaux']=dict(sommets=noeuds,triangles=tri)
 geo=json.loads((CACHE/'masque.geojson').read_text('utf-8'))
 mask=sh.geometry.shape(geo['features'][0]['geometry'])
 assert mask.is_valid and len(mask.interiors)==10
 out['emprise']=dict(surface_m2=float(mask.area),cours_interieures=len(mask.interiors),bornes=list(mask.bounds))
 pts=nuage()
 p=pts[pts[:,3]==6]
 releves=[]
 obstacle=np.vstack(obstacle);sommets=np.vstack(sommets)
 parcours=[]
 for nom,j,profondeur in [('sud3',1,19.5),('galerie',3,13.2)]:
  a=next(k for k in AILES if k.variante==nom)
  P=a.plan(None)
  x=a.positions()[j]
  for distance in [-.63,0,.63]:
   deb=np.array([*P.xy(x+distance,1.2),SOL[nom][j]+1.4])
   ray=np.array([*-P.n,0.])
   dst=distances(obstacle,deb,ray)
   assert not len(dst) or min(dst)>profondeur,(nom,distance,min(dst))
  parcours.append({'aile':nom,'passage_libre_verifie_m':profondeur-1.2})
 out['passages']=parcours
 for nom,x,y,z in [('Soufflot',776.448,352.200,226.81),('Pascalon',702.926,254.213,229.83),('Quatre-Rangs',759.236,433.633,214.75)]:
  b=p[(abs(p[:,0]-x)<3.2)&(abs(p[:,1]-y)<3.2)]
  u=b[b[:,2].argmax()]
  model=sommets[(abs(sommets[:,0]-x)<3.2)&(abs(sommets[:,1]-y)<3.2)]
  cible=model[model[:,2].argmax()]
  assert abs(u[2]-z)<.1 and abs(u[2]-cible[2])<.1
  releves.append({'nom':nom,'sommet_lidar':(u[:3]+O).tolist(),'sommet_modele':(cible+O).tolist()})
 out['sommets']=releves
 P=AILES[9].plan(None)
 sel=p[(p[:,2]>201.4)&(p[:,2]<210.6)&(abs(p[:,0]-776.44)<13)&(abs(p[:,1]-352.2)<14)]
 xy=np.abs((sel[:,:2]-P.xy(P.L*.5+.065,-10.335))@np.column_stack([P.t,P.n]))
 profil=np.array(COURBURE)
 demi_axes=np.column_stack([np.interp(sel[:,2],profil[:,0],profil[:,k]) for k in (1,2)])
 residual=np.abs(np.max(xy-demi_axes,axis=1))
 out['calotte']={'points':len(xy),'ecart_median_en_plan_m':round(float(np.median(residual)),3),'ecart_p95_m':round(float(np.quantile(residual,.95)),3)}
 print('Grand dôme',out['calotte'])
 assert np.median(residual)<.08
 # Analyse sommaire de l'altitude au droit des axes de vitrine.
 p=pts[(pts[:,2]>166)&(pts[:,2]<170.4)]
 cand=[]
 for a in AILES:
  P=a.plan(None)
  test=p[(abs(p[:,0]-P.a[0])<P.L+3.1)&(abs(p[:,1]-P.a[1])<P.L+3.1)]
  u=(test[:,:2]-P.a)@P.t;d=(test[:,:2]-P.a)@P.n
  w=(d>.017)&(d<1.53)
  for axis,z in zip(a.positions(),SOL[a.variante]):
   sel=test[w&(abs(u-axis)<.63)]
   if len(sel):
    cand.append({'aile':a.variante,'centre_E_N':(P.xy(axis,0)+O[:2]).round(3).tolist(),'sol':z,'sol_observe':round(float(np.median(sel[:,2])),3)})
 out['travees']=cand
 out['ecart_median_pied_m']=float(np.median([abs(a['sol']-a['sol_observe'])for a in cand]))
 assert out['ecart_median_pied_m']<.16
 out['vues_de_controle']=[json.loads(p.read_text('utf-8'))for p in sorted(DATA.glob('*.json'))if p.name.endswith(('_hd.json','_sd.json'))]
 (CACHE/'recolement.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
 print('Total',out['totaux'],'emprise',out['emprise'],'axes',len(cand),'écart au sol',out['ecart_median_pied_m'])
if __name__=='__main__':verifier()

