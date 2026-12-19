"""Calage horizontal de l'équipement du parvis, à partir du LiDAR classé et du PCRS."""
from reconnaissance import *
from scipy.spatial import cKDTree
B=np.array([666.,222.])
TB=np.array([.935,-.354]);TB/=np.linalg.norm(TB)
NB=np.array([TB[1],-TB[0]])
def rue(u,d):return en(u,d,B,TB)
def barr(pt):return uv(pt,B,TB)
def travees():
 return [(v['aile'],np.array(v['centre_E_N'])-O,v['sol']) for v in json.loads((R/'Cache/hotel/recolement.json').read_bytes())['travees']]
def inventaire():return json.loads((R/'Cache/mobilier/implantation.json').read_bytes())['items']
@lru_cache
def ruepts():
 p=nuage()
 m=(p[:,0]>655)&(p[:,0]<752)&(p[:,1]>183)&(p[:,1]<231)&(p[:,2]>165)&(p[:,2]<181)
 c=p[m]
 b=barr(c[:,:2])
 pick=(b[:,1]>-3)&(b[:,1]<10)
 return np.column_stack([b[pick],c[pick,2:]])
def zone(lims,r=False):
 u0,d0,u1,d1=lims
 p=ruepts()if r else pts()
 return p[(p[:,0]>u0)&(p[:,0]<u1)&(p[:,1]>d0)&(p[:,1]<d1)]
def au_sol(pts,minz=0,maxz=4):
 sol=pts[pts[:,3]==2]
 if len(sol)==0:raise ValueError('Aucune mesure de sol')
 distances,idx=cKDTree(sol[:,:2]).query(pts[:,:2],k=min(8,len(sol)),workers=1)
 hz=pts[:,2]-np.median(sol[idx,2],axis=1)
 return np.column_stack([pts,hz])[(hz>=minz)&(hz<=maxz)]
def cartepts(nom,lims,echelle=25,r=False,minz=.27,maxz=3.1):
 p=au_sol(zone(lims,r),minz,maxz)
 x0,y0,x1,y1=lims
 w=round((x1-x0)*echelle);h=round((y1-y0)*echelle)
 im=np.full((h,w,3),[14,22,22],dtype='uint8')
 x,y=((p[:,:2]-np.array([x0,y0]))*echelle).astype(int).T
 colors=cv.applyColorMap(np.uint8(255*np.clip(p[:,5]/3,0,1)),cv.COLORMAP_TURBO)[:,0]
 im[y,x]=colors
 pix=lambda u,d:(round((u-x0)*echelle),round((d-y0)*echelle))
 for u in range(math.ceil(x0),math.ceil(x1)):
  x,_=pix(u,0)
  col=(250,230,200)if u%5==0 else (95,98,105)
  cv.putText(im,str(u),(x-8,11),cv.FONT_HERSHEY_DUPLEX,.36,col)
  cv.putText(im,str(u),(x-8,h-4),cv.FONT_HERSHEY_DUPLEX,.36,col)
  for d in range(math.ceil(y0),math.ceil(y1)):
   x,y=pix(u,d);cv.drawMarker(im,(x,y),col,cv.MARKER_CROSS,5,1)
   cv.putText(im,str(d),(2,y+5),cv.FONT_HERSHEY_DUPLEX,.4,(215,210,210))
 for _,_,xy,props in mobilier('habillage'):
  u,d=barr(xy) if r else uv(xy)
  if x0<u<x1 and y0<d<y1:cv.circle(im,pix(u,d),5,(220,245,80),1)
 for it in inventaire().values():
  xy=np.array([it['E'],it['N']])-O;u,d=barr(xy) if r else uv(xy)
  if x0<u<x1 and y0<d<y1:cv.circle(im,pix(u,d),4,(45,70,230),2)
 for k,xy,s in travees():
  u,d=barr(xy) if r else uv(xy)
  if x0<u<x1 and y0<d<y1:cv.drawMarker(im,pix(u,d),(160,240,40),cv.MARKER_TILTED_CROSS,12,2)
 cv.imwrite(str(C/(nom+'.png')),im)
if __name__=='__main__':
 for i,ls in enumerate([(-1,-2,44,8),(41,-3,79,8)]):cartepts('rue'+str(i),ls,32,True)
 for i,ls in enumerate([(-56,-8,-21,8),(-22,-7,15,8),(11,-1,50,12),(45,-1,88,11),(84,-1,123,12),(154,-1,205,12)]):cartepts('quai'+str(i),ls,30)
 for n,p,z in travees()[:13]:print(n,p.round(3),barr(p).round(2),z)
 for n,p,z in travees()[21:]:print(n,uv(p).round(2),z)

