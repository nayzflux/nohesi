"""Tests locaux, sans ouverture de fichier du jeu, sans requête réseau."""
from io import BytesIO
import sys, os, math
from pathlib import Path
import cv2, fast_simplification, geopandas as gpd, laspy, lazrs, numpy as np
import osmium, osqp, pymupdf, pyproj, rasterio, requests, safetensors, scipy, shapefile, shapely, urllib3
from PIL import Image
from shapely.geometry import Point
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from scipy.spatial import cKDTree
from scipy import sparse

if not __debug__:
    raise RuntimeError("Ce test doit être lancé sans -O.")
print("Python", sys.version.split()[0], "PROJ", pyproj.proj_version_str, "GDAL", rasterio.__gdal_version__)
t = pyproj.Transformer.from_crs(4326, 2154, always_xy=True)
cc = pyproj.Transformer.from_crs(2154, 3946, always_xy=True)
x,y = t.transform(4.83365,45.7578)
assert math.hypot(x-842523.353365948,y-6519232.335506919)<.005
u,v = cc.transform(x,y)
assert math.dist((x,y),cc.transform(u,v,direction='INVERSE'))<.001
x2,y2 = t.transform(4.83365+5000/77800,45.7578)
print("Bellecour E,N",x,y,"5 km ancien x -> dx,dy Lambert-93",round(x2-x,2),round(y2-y,2))
series=gpd.GeoSeries([Point(x,y)],crs=2154).to_crs(3946)
assert series.iloc[0].distance(Point(u,v))<.001 and series.buffer(3).area[0]>28
print("PROJ, Shapely, GeoPandas OK")
data=np.arange(36,dtype=np.float32).reshape(6,6)
with MemoryFile() as f:
    with f.open(driver='GTiff',width=6,height=6,count=1,dtype='float32',crs='EPSG:2154',transform=from_origin(x,y,.5,.5),compress='deflate') as dst:
        dst.write(data,1)
    with f.open() as src:
        assert src.crs.to_epsg()==2154 and np.array_equal(src.read(1),data)
cloud=laspy.create(point_format=3,file_version='1.2')
cloud.x=np.array([1.,2.,3.])
cloud.y=np.array([1.,3.,5.])
cloud.z=np.array([17.1,17.2,17.3])
cloud.classification=np.array([2,6,9],dtype=np.uint8)
buffer=BytesIO()
cloud.write(buffer, do_compress=True)
buffer.seek(0)
res=laspy.read(buffer, closefd=False)
assert res.header.are_points_compressed and np.allclose(res.z,cloud.z) and list(res.classification)==[2,6,9]
print("GeoTIFF et LAZ en mémoire OK")
class Reader(osmium.SimpleHandler):
    seen=0
    def node(self,n): self.seen+=1
r=Reader()
r.apply_buffer(b'<osm version="0.6"><node id="1" lat="1" lon="2"/></osm>','osm')
assert r.seen==1
img=cv2.cvtColor(data.astype(np.uint8),cv2.COLOR_GRAY2BGR)
assert cv2.imencode('.png',img)[0] and Image.fromarray(img).size==(6,6)
assert cKDTree(np.array([[1.,2.],[3.,4.]])).query([1.,2.])[0]==0
prob=osqp.OSQP()
prob.setup(P=sparse.eye(1,format='csc'),q=np.array([-2.]),A=sparse.eye(1,format='csc'),l=np.array([0.]),u=np.array([1.]),verbose=False)
assert abs(prob.solve().x[0]-1.)<.003
print("OSM, OpenCV, Pillow, SciPy, OSQP OK")
if '--sans-torch' not in sys.argv:
    import torch
    from safetensors.torch import save, load
    p=torch.arange(16,dtype=torch.float32).reshape(4,4)
    assert torch.equal(load(save({'p':p}))['p'], p)
    print("Torch",torch.__version__,"CUDA",torch.version.cuda, "disponible",torch.cuda.is_available())
    if torch.cuda.is_available():
        assert torch.allclose((p.cuda()@p.cuda()).cpu(),p@p)
        print("GPU",torch.cuda.get_device_name(0),"OK")
print("Tests de préparation terminés.")
