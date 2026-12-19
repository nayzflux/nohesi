"""PUBLIC12 appartient à la maquette 2018 sur le quai face au Grand Hôtel-Dieu.
Vérification par emprise des constructions présumées, indépendante du maillage du monument.
"""
from toiture import *
import re
def controler(ident='69382_PUBLIC12'):
 text=city.read_text('utf8').split(f'<bldg:Building gml:id="{ident}">')[1].split('</bldg:Building>')[0]
 tr=Transformer.from_crs(3946,2154,always_xy=True)
 A=nuage()
 A=A[(A[:,0]>789)&(A[:,0]<816)&(A[:,1]>193)&(A[:,1]<251)]
 result=[]
 res=.05;xmin=786;ymax=252
 ortho(xmin,191,818,ymax,res,'public12-detail')
 im=Image.open(CACHE/'public12-detail.jpg')
 draw=ImageDraw.Draw(im)
 for s in re.findall(r'<bldg:RoofSurface.*?</bldg:RoofSurface>',text,re.DOTALL):
  line=re.findall(r'<gml:posList>(.*?)</gml:posList>',s,re.DOTALL)[0]
  p=np.fromstring(line,sep=' ').reshape(-1,3)
  p[:,:2]=np.column_stack(tr.transform(*p[:,:2].T))
  poly=sh.Polygon((p-O)[:,:2])
  sel=A[sh.contains_xy(poly,A[:,0],A[:,1])]
  c,n=np.unique(sel[:,3],return_counts=True)
  z=float(p[:,2].mean())
  feature={'type':'Feature','geometry':sh.geometry.mapping(sh.Polygon(p[:,:2])),'properties':{'id':ident,'toit2018_m':z,
   'surface_m2':poly.area,'points':len(sel),'classes':dict(zip([int(k) for k in c],n.tolist())),
   'classe6':int(np.sum(sel[:,3]==6)),
   'z_quantiles_50_95_100_m':np.quantile(sel[:,2],[.5,.95,1]).round(2).tolist(),
   'retours_a_50cm_du_toit':int((abs(sel[:,2]-z)<.5).sum())}}
  print(feature['properties'])
  result.append(feature)
  xy=[(round((x-xmin)/res),round((ymax-y)/res))for x,y in poly.exterior.coords]
  draw.line(xy,fill='#ffdc00',width=3)
 im.save(CACHE/'public12-traces.png')
 (CACHE/'public12-controle.geojson').write_text(json.dumps({'type':'FeatureCollection','crs':{'type':'name','properties':{'name':'urn:ogc:def:crs:EPSG::2154'}},'features':result},indent=2),encoding='utf8')
if __name__=='__main__':controler()

