"""Volumes des corps secondaires. L'immeuble CityGML est recalé sur les parements visibles.
Les cours sont évidées et les couvertures conservent leurs faîtages 3D.
"""
from dome import *
import rasterio
from rasterio.windows import from_bounds
from functools import lru_cache

# Remplacés par les façades et dômes relevés ou supprimés (abri provisoire sur le quai en 2018).
W_EXCL={0,1,2,3,183,184,186,229,230,231,238,240,241,252,253,254,
 312,323,324,325,326,327,328,329,330,331,352,353,354,355} |set(range(71,92))|set(range(173,181))|set(range(23,31))|set(range(10,18))
R_EXCL={0,287,462}|set(range(196,203))|set(range(376,383))|set(range(322,337))|set(range(428,436))|set(range(442,450))
def normale(a):
 n=np.cross(a[:-1]-a[0],a[1:]-a[0]).sum(0)
 return n/max(np.linalg.norm(n),1e-10)
def mur_local(M,S):
 p=S[0]
 n=normale(p)
 if np.linalg.norm(n[:2])<.001:return None,None
 # CityGML des murs vers l'extérieur
 t=np.array([-n[1],n[0]])/np.linalg.norm(n[:2])
 u=(p[:,:2]-p[0,:2])@t
 if np.ptp(u)<.01:return None,None
 P=Plan(M,p[0,:2]+u.min()*t,p[0,:2]+u.max()*t)
 def local(r):
  return np.column_stack([(r[:,:2]-P.a)@P.t, r[:,2]])
 poly=sh.Polygon(local(p),[local(r)for r in S[1:]])
 if not poly.is_valid:poly=poly.buffer(0)
 return P,poly

def murs(M,data,ailes):
 nb=0
 for i,S in enumerate(data['Wall']):
  if i in W_EXCL:continue
  P,poly=mur_local(M,S)
  if P is None or poly.is_empty or poly.area<.0005:continue
  if i==239:poly=poly.intersection(sh.box(-1,166,P.L+1,189.88))
  extr=poly.bounds
  lo,hi=extr[1],extr[3]
  if lo<167.25 and hi>173:
   nb+=1
   # désaffleurements réguliers des ailes du XXe et des façades intérieures
   moderne=i in (243,308,290,289,242,306)
   nord=i in (275,260,259)
   if P.L>5.09:
    trous=[]
    vides=[]
    if i==321:
     Q,_,_,passages=ailes['sud3']
     for x,z,h,w,prof,arc in passages:
      # Le porche s'ouvre sur la cour. On prolonge son intrados jusqu'au parement opposé.
      e=Q.xy(x,0)-P.a
      dep=-np.dot(e,P.n)/np.dot(Q.n,P.n)
      u=float((Q.xy(x,dep)-P.a)@P.t)
      k=cintre(u,w,z-.032,h+.05)
      vides.append(sh.Polygon(k))
      if dep<-prof:
       Q.retourne(cintre(x,w,z,h),dep-.04,-prof,PIERRE,'stone','barrier')
    count=max(1,round(P.L/(3.08 if nord else 4.81 if moderne else 4.59)))
    step=P.L/count
    sol=167.63
    if P.a[1]<255:sol=168.18
    haut=hi-sol
    if moderne:
     c=(115,117,118);fl=(47,52,54)
     divisions=[(sol+.11,sol+5.73)]
     n=max(1,round((haut-7)/3.72))
     divisions.extend([(sol+6.84+j*(haut-7.81)/n,sol+6.84+(j+1)*(haut-7.81)/n-.093)for j in range(n)])
    elif nord:
     c=(196,185,172);fl=(115,115,107)
     divisions=[(sol+.08,sol+3.46),(sol+4.41,sol+7.86)]+[(sol+9.084+j*3.97,sol+11.73+j*3.97) for j in range(4)]
    else:
     c=nuance(PIERRE,.946+(i%7)*.006);fl=(71,74,72)
     divisions=[(sol+.073,sol+4.687)]
     n=max(1,round((haut-6.49)/4.971))
     divisions.extend([(sol+6.159+j*(haut-6.45)/n,sol+6.159+j*(haut-6.45)/n+min(3.432,(haut-6.45)/n*.65)) for j in range(n)])
    for j in range(count):
     u=(j+.5)*step
     for k,(z,h) in enumerate(divisions):
      if h-z<.876 or h>hi-.317:continue
      w=step*(.781 if moderne else .607 if nord else .599 if k==0 else .44)
      tr=sh.box(u-w/2-.078,z-.043,u+w/2+.078,h+.096)
      if not poly.buffer(.001).contains(tr) or any(tr.intersects(v)for v in vides):continue
      if k==0 and not moderne and not nord:
       b=cintre(u,w,z,h,9)
       P.vitre(b,-.217,teinte(i+j,(72,90,100)))
       P.retourne(b,-.217,.023,SOCLE,'stone','barrier')
       P.reglet(u-w*.5,u+w*.5,h-w/2-.102,h-w/2-.028,-.18,fl,'metal')
       P.reglet(u-.041,u+.041,z,h-.027,-.182,fl,'metal')
       P.reglet(u-w*.5,u+w*.5,z,z+.147,-.151,fl,'metal')
      else:
       b=fenetre(P,u,z,h,w,0,2 if not moderne else 3,
        3 if not moderne else 1,teinte(i+j+k),False,.159,fl,.054,False)
       if not moderne:
        P.bloc(u-w*.5-.125,u+w*.5+.125,z-.103,z+.02,-.023,.133,TAILLE)
       if nord and k>=2:
        P.reglet(u-w*.5,u+w*.5,z-1.149,z-.121,.012,(171,175,166),'metal')
      trous.append(sh.Polygon(b))
     if moderne:
      x=j*step
      for m in range(4):
       v=x+step*m/4
       if lo+.23<hi and v>=0 and v<=P.L:P.reglet(v,v+.026,lo+.21,hi-.421,.012,(66,68,71),'metal')
    if trous or vides:poly=poly.difference(sh.union_all(trous+vides))
    if hi-sol>8.177 and poly.buffer(.1).contains(sh.Point(P.L*.5,sol+5.247)):
     if not moderne:
      P.bloc(.01,P.L-.01,sol+5.173,sol+5.324,-.016,.134,TAILLE)
   else:c=PIERRE
   if i==239:
    corniche(P,-.092,P.L+.092,189.914,0,1.22,.683)
   P.plane(poly,0,c,'stone','barrier')
  else:
   if hi>195 and i in (140,141,142,143):poly=poly.intersection(sh.box(-1,165,P.L+1,201.1))
   P.plane(poly,0,nuance(PIERRE,.952))
 return nb
@lru_cache(maxsize=1)
def mosa():
 with rasterio.open(ROOT/'Cache/releves/ortho.tif') as src:
  w=from_bounds(842650,6519190,842830,6519510,transform=src.transform)
  ortho=src.read([1,2,3],window=w,out_shape=(3,640,360),resampling=rasterio.enums.Resampling.bilinear)
 return np.moveaxis(ortho,0,2)
def teinte_toit(i,poly,z):
 x,y=poly.representative_point().coords[0]
 if i in range(117,128):return (135,154,166),'metal'
 if y>469 and z>186:return CUIVRE,'zinc'
 if i in range(276,285)or (y<245 and x>714):return (64,63,69),'ardoise'
 if z>195:return ARDOISE,'ardoise'
 if y<222 and x<714:return TERRE,'roof'
 if y<259 and x>739:return (76,77,83),'ardoise'
 if x>748 and 255<y<444 and z>188:
  return (153,123,98)if y>344 else (164,104,82),'roof'
 j,k=int((x-650)*2),int((510-y)*2)
 rgb=mosa()[max(0,k-2):k+3,max(0,j-2):j+3].mean((0,1))
 if rgb[0]-rgb[2]>17:return nuance((157,107,81),.917+(i%4)*.024),'roof'
 if rgb[1]-rgb[0]>11:return CUIVRE,'zinc'
 if rgb.mean()>136:return (158,161,157),'zinc'
 return (98,96,98),'ardoise'
def vitrail(M,verts,i):
 # Faces de la verrière en facettes alternées, jamais besoin d'UV d'intérieur ici.
 a,b,c=verts
 N=min(9,max(1,round(max(np.linalg.norm(b-a),np.linalg.norm(c-a),np.linalg.norm(c-b))/2.783)))
 def point(i,j):return a+(b-a)*i/N+(c-a)*j/N
 def tri(A,B,C,k):
  col=np.array([126,145,159])*(.9+.034*(k%6))
  M.ajoute(np.vstack([A,B,C]),eventail(3),col,'metal')
  for x,y in [(A,B),(B,C),(C,A)]:
   t=(y-x)[:2]
   r=np.array([t[1],-t[0],0.])
   if np.linalg.norm(r)<1.e-6:continue
   r=r/np.linalg.norm(r)*.025
   v=np.array([x+r,y+r,y-r,x-r])+[0,0,.022]
   M.ajoute(v,eventail(4),ZINC,'metal')
 for u in range(N):
  for v in range(N-u):
   a0,b0,c0=point(u,v),point(u+1,v),point(u,v+1)
   tri(a0,b0,c0,3*u+v+i)
   if v<N-u-1:tri(b0,point(u+1,v+1),c0,i+4*v+u)
def toits(M,data):
 n=0
 for i,S in enumerate(data['Roof']):
  if i in R_EXCL:continue
  poly=sh.Polygon(S[0],[s for s in S[1:]])
  if not poly.is_valid:poly=poly.buffer(0)
  t=triangles(poly)
  if t is None:continue
  ref=np.vstack(S)
  # Les altitudes d'origine sont conservées aux sommets des versants irréguliers.
  ix=np.square(ref[None,:,:2]-t.reshape(-1,2)[:,None,:]).sum(2).argmin(1)
  v=ref[ix]
  col,mat=teinte_toit(i,poly,v[:,2].mean())
  if i in (1,29):
   # Gouttière dissimulée derrière le garde-corps. La projection 2018 descendait
   # jusqu'à l'extrémité de la corniche, traversant les ajours.
   P=AILES[7 if i==29 else 11].plan(None)
   depth=(v[:,:2]-P.a)@P.n
   v[:,:2]-=np.maximum(0,depth+.78)[:,None]*P.n
  if i in range(117,128):
   for vi in v.reshape(-1,3,3):vitrail(M,vi,i)
  else:M.ajoute(v,np.arange(len(v),dtype='i4').reshape(-1,3),col,mat)
  n+=1
 return n

def raccord(P,h1,h2,complet=True):
 if P.L<.002:return
 h=max(h1,h2)
 z0=166.49 if complet else min(h1,h2)-.312
 P.reglet(-.012,P.L+.012,z0,h,0,PIERRE)
 if complet:
  P.fan(perimetre(rectangle(-.012,P.L+.012,166.42,175.428),-.008),PIERRE,'stone','barrier')
  joints(P,0,P.L,167.72,175.541,.005,[])
  cordon(P,0,P.L,175.542)
  if P.L>.62:refend(P,0,P.L,176.747,h-1.181,-.034,.353)
 corniche(P,-.015,P.L+.015,h,0,1.239,.478,False)
def liaison(M,ailes,data):
 # Raccord des ressauts et pans coupés du quai. Les deux arrondis reprennent les points PCRS.
 limite=[];prec=None;zprecedent=None
 for nom,(P,xs,z,portes)in ailes.items():
  if prec is not None:
   chain=[prec.b]
   if nom=='sud3':
    a=ailes['sud'][0];u=data['PCRS'][303][0][:,:2]
    arc=u[((u-a.a)@a.t>a.L-.06)&((u-a.a)@a.n>.16)&((u-a.a)@a.n<2.012)]
    chain+=list(arc[::3])
   if nom=='nord':
    a=ailes['nord'][0];u=data['PCRS'][310][0][:,:2]
    arc=u[((u-a.a)@a.t<.10)&((u-a.a)@a.n>.18)&((u-a.a)@a.n<2.26)]
    chain+=list(arc[::3])
   chain.append(P.a)
   for u,v in zip(chain,chain[1:]):
    if np.linalg.norm(v-u)>.003:
     R=Plan(M,u,v)
     raccord(R,zprecedent,z)
   limite.extend(chain[1:-1])
   # Retour en tableau du retrait supérieur et fermeture sous les corniches
   u=prec.xy(prec.L,-.143 if prec is not ailes['porte'][0]else -1.157)
   v=P.xy(0,-.143 if nom!='porte' else -1.157)
   if np.linalg.norm(u-v)>.001:
    R=Plan(M,u,v)
    R.reglet(-.013,R.L+.013,175.59,max(z,zprecedent),-.016,TAILLE)
  limite.extend([P.a,P.b])
  # sous-face des rives. Le CityGML 2018 a été mesuré au larmier, la façade au nu de la pierre.
  P.bloc(-.026,P.L+.026,z-.267,z-.013,-1.89,-.167,TAILLE,dos=True)
  prec=P;zprecedent=z
 A=ailes['ouest'][0];B=ailes['est'][0]
 R=Plan(M,q[43],A.a)
 courante(R,0,R.L,np.array([R.L*.305,R.L*.695]),'ouest',[168.02,168.23])
 for R,z,b in [(A.sub(A.L,-.66,A.L,-13.21),185.418,181.431),(B.sub(0,-13.228,0,-.74),190.133,181.431)]:
  raccord(R,z,b,False)
 R=Plan(M,prec.b,q[19])
 raccord(R,zprecedent,188.211)
 # Cours du lot principal, sans l'ouvrage provisoire indépendant sur le quai.
 rings=data['Ground'][1]
 ext=[*limite,*q[19::-1],*q[-2:42:-1]]
 holes=[r[:,:2]for r in rings[1:]]
 mask=sh.Polygon(ext,holes)
 if not mask.is_valid:
  print('ajustement enveloppe',sh.is_valid_reason(mask))
  mask=mask.buffer(0)
 return mask
def ecrire_masque(poly):
 poly=sh.orient_polygons(poly)
 assert poly.is_valid
 poly=sh.transform(poly,lambda x:x+O[:2])
 f={'type':'FeatureCollection','name':'Grand Hôtel-Dieu','crs':{'type':'name','properties':{'name':'urn:ogc:def:crs:EPSG::2154'}},
   'features':[{'type':'Feature','properties':{'id':'69382AL5','source':'GrandLyon 3D 2018, PCRS, LiDAR','holes':len(k.interiors)},'geometry':sh.geometry.mapping(k)}for k in sh.get_parts(poly)]}
 (CACHE/'masque.geojson').write_text(json.dumps(f,ensure_ascii=False),encoding='utf-8')
 print('emprise',poly.area,len(f['features']),sum(a['properties']['holes']for a in f['features']))

