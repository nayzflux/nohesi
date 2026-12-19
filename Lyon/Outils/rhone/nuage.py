"""Contrôles des cotes du Rhône et de ses berges. Aucun accès réseau."""
from pathlib import Path
import json
import numpy as np
from pyproj import Transformer
import shapely as sh
from shapely.geometry import shape, mapping
import laspy

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Cache/rhone'
SRC=ROOT/'Donnees/voirie'
LAS=ROOT/'Donnees/releves'
XY=np.array([843000.,6519000.])
TRANSFORM=Transformer.from_crs(3946,2154,always_xy=True)

def load(k):
    return json.loads((SRC/(k+'.geojson')).read_text('utf-8'))['features']

def geometry(f):
    g=f['geometry']
    if g['type']=='MultiLineString':
        return sh.MultiLineString([[np.asarray(pt[:2])-XY for pt in ln] for ln in g['coordinates'] if len(ln)>=2])
    return sh.transform(shape(g),lambda xyz:xyz-XY)
def absolute(geom):
    return sh.transform(geom,lambda xy:xy+XY)
def water_body():
    poly=geometry(next(f for f in load('fpcplandeau') if f['properties']['gid']==30))
    return max(sh.get_parts(sh.make_valid(poly)),key=lambda p:p.area)
def axis_shore(yp,water=None):
    if water is None: water=water_body()
    ys=np.asarray(yp,float)
    row=sh.linestrings(np.stack([np.column_stack([np.full(len(ys),x),ys]) for x in [-1800.,1000.]],axis=1))
    section=sh.intersection(row,water)
    return sh.bounds(section)[:,[0,2]]
def relevant():
    return ['18425_51740','18425_51745','18430_51740','18430_51745','18430_51750']
def digest(path):
    import hashlib
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
def valid_slice(dst,reference):
    side=dst.with_suffix('.npy.json')
    if not dst.is_file() or not side.is_file():return False
    try:
        index=json.loads(side.read_text('utf-8'))
    except (OSError,ValueError):
        return False
    return isinstance(index,dict) and index.get('source')==reference and index.get('cache')==digest(dst)
def scan_inputs():
    # Garder les centimètres en retirant l'origine avant le passage en float32.
    # Les dates des fichiers ne suffisent pas lorsque le projet change de machine.
    config={'format':1,'xy':XY.tolist(),'fpcplandeau':digest(SRC/'fpcplandeau.geojson')}
    ys=np.arange(-500,1030)
    borders=axis_shore(ys)
    OUT.mkdir(parents=True,exist_ok=True)
    for name in relevant():
        dst=OUT/f'{name}.npy'
        old=LAS/(name+'.laz')
        reference={**config,'laz':digest(old)}
        if valid_slice(dst,reference):continue
        buckets=[]
        with laspy.open(old,laz_backend=laspy.LazBackend.Lazrs) as f:
            for a in f.chunk_iterator(1_000_000):
                x,y,z,c=np.asarray(a.x),np.asarray(a.y),np.asarray(a.z),np.asarray(a.classification)
                east,north=TRANSFORM.transform(x,y)
                east-=XY[0];north-=XY[1]
                wx,ex=borders[np.rint(north-ys[0]).astype(int).clip(0,len(ys)-1)].T
                keep=(east>wx-33)&(east<ex+86)&(z>155)&(z<181)
                buckets.append(np.column_stack([east[keep],north[keep],z[keep],c[keep]]).astype('f4'))
        cloud=np.concatenate(buckets)
        print(name,len(cloud),flush=True)
        tmp=dst.with_suffix('.partial')
        with tmp.open('wb') as stream:
            np.save(stream,cloud,allow_pickle=False)
        tmp.replace(dst)
        index={'source':reference,'cache':digest(dst)}
        dst.with_suffix('.npy.json').write_text(json.dumps(index,indent=2),encoding='utf-8')
def points():
    return np.concatenate([np.load(OUT/f'{name}.npy') for name in relevant()])
def level(points):
    data=points[(points[:,3]==9)&(points[:,2]>161.8)&(points[:,2]<162.8)]
    water=water_body()
    inland=sh.buffer(water,-8)
    sh.prepare(inland)
    data=data[sh.contains_xy(inland,*data[:,:2].T)]
    bins=[]
    for y in range(-450,1050,100):
        z=data[np.abs(data[:,1]-y)<50,2]
        if len(z)>100:
            bins.append([float(y),len(z),*list(map(float,np.percentile(z,[10,50,90])))])
    x=np.array(bins)
    a,b=map(float,np.polyfit(x[:,0],x[:,3],1))
    return dict(samples=len(data),slope=a,origin=b,slices=bins)
if __name__=='__main__':
    scan_inputs()
    levels=level(points())
    print(levels)
    (OUT/'eau.json').write_text(json.dumps(levels,indent=2))
