"""Contrôle orthophoto, LiDAR et emprises du Grand Hôtel-Dieu."""
from releves import *
from PIL import Image,ImageDraw
from scipy.spatial import cKDTree
import rasterio,laspy
def nuage():
 f=CACHE/'points.npy'
 if not f.exists():
  tr=Transformer.from_crs(3946,2154,always_xy=True)
  rev=Transformer.from_crs(2154,3946,always_xy=True)
  a,b,c,d=rev.transform_bounds(842624,6519175,842841,6519510)
  clouds=[]
  for key in ['18425_51745','18425_51750']:
   with laspy.open(ROOT/f'Donnees/releves/{key}.laz') as src:
    for pts in src.chunk_iterator(1000000):
     x,y=np.asarray(pts.x),np.asarray(pts.y)
     select=(x>a)&(x<c)&(y>b)&(y<d)
     if not select.any():continue
     xy=tr.transform(x[select],y[select])
     clouds.append(np.column_stack([xy[0]-O[0],xy[1]-O[1],np.asarray(pts.z)[select],np.asarray(pts.classification)[select],pts.intensity[select]]))
  pts=np.vstack(clouds)
  np.save(f,pts,allow_pickle=False)
 return np.load(f,mmap_mode='r')
def ortho(x0,y0,x1,y1,res,save,rings=False):
 from rasterio.windows import from_bounds
 with rasterio.open(ROOT/'Cache/releves/ortho.tif') as src:
  w=from_bounds(x0+O[0],y0+O[1],x1+O[0],y1+O[1],transform=src.transform)
  color=src.read([1,2,3],window=w,out_shape=(3,int((y1-y0)/res),int((x1-x0)/res)),resampling=rasterio.enums.Resampling.bilinear)
 im=Image.fromarray(np.moveaxis(color,0,2))
 if rings:
  draw=ImageDraw.Draw(im)
  for q in extract()['Ground'][1]:
   draw.line([(round((x-x0)/res),round((y1-y)/res)) for x,y,z in q],fill='#ffaa11',width=1)
 im.save(CACHE/(save+'.jpg'),quality=96)
def dome():
 p=nuage()
 p=p[(p[:,0]>750)&(p[:,0]<800)&(p[:,1]>316)&(p[:,1]<390)&(p[:,2]>190)]
 print('Dome',p.shape,p[:,:3].max(0),p[np.argmax(p[:,2])],np.unique(p[:,3],return_counts=True))
 # principal plane using the wall tangent, origin near the roof centre
 origin=np.array([775,352])
 t=np.array([.25,1.]);t/=np.linalg.norm(t)
 n=np.array([t[1],-t[0]])
 q=(p[:,:2]-origin)@np.column_stack([t,n])
 for i in np.arange(190,223,1):
  sel=(p[:,2]>i)&(p[:,2]<=i+1)
  if sel.sum()<4:continue
  pp=q[sel]
  print(i,len(pp),np.quantile(pp,[.005,.995],axis=0).round(2).ravel(),np.mean(pp,axis=0).round(2))
 return p
if __name__=='__main__':
 p=nuage()
 print(p.shape)
 dome()
 ortho(640,185,842,505,.2,'ilot',True)
 ortho(747,323,808,385,.05,'dome',True)
 ortho(660,185,771,266,.09,'sud',True)

