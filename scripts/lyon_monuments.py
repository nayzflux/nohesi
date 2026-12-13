"""Reduce the Métropole's individual CityGML monuments to indexed triangles."""
import re,sys
from lyon_models import *
from lyon_dem import shared
import zlib,base64,json

def mesh(path):
    rings=re.findall(rb'<gml:posList[^>]*>(.*?)</gml:posList>',path.read_bytes(),flags=re.S)
    points=[]
    for ring in rings:
        r=np.fromstring(ring,sep=' ').reshape(-1,3)
        if len(r)>2 and np.allclose(r[0],r[-1],rtol=0,atol=.001):r=r[:-1]
        for j in range(1,len(r)-1):
            points.extend((r[0],r[j],r[j+1]))
    a=np.array(points)
    x,z=local(*to_geo.transform(a[:,0],a[:,1]))
    vertices,idx=np.unique(np.rint(np.stack([x,a[:,2],z],axis=1)*10).astype(int),axis=0,return_inverse=True)
    faces=idx.reshape(-1,3)
    faces=faces[(faces[:,0]!=faces[:,1])&(faces[:,1]!=faces[:,2])&(faces[:,2]!=faces[:,0])]
    print(path.name,len(faces),vertices.min(0)/10,vertices.max(0)/10)
    return vertices.ravel().tolist(),faces.ravel().tolist()

folder=shared.parent/'lyon-citygml'
items=[]
districts={'1ER':('03','25','43','45','297','60','61','68'),'3EME':('05','07','123','62','64','66','87','49'),
           '5EME':('16','46','55','56','58_EGLISE','128'),
           '2EME':('04','06','10','13','27','44','52','57','59','69','299','300','309','311')}
for area, numbers in districts.items():
    for number in numbers:
        items.append((int(number.split('_')[0]),*mesh(next((folder/('LYON_'+area+'_2018')).glob(number+'_*.gml')))))
data=json.dumps(items,separators=(',',':')).encode()
encoded=base64.b64encode(zlib.compress(data,9)).decode()
Path('src/map/monuments.js').write_text('// Métropole de Lyon, CityGML 2018. See public/licences/lyon.txt\nexport default "'+encoded+'"\n',encoding='utf8')
