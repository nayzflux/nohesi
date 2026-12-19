"""Aperçu GLB autonome de l’opération To-Lyon, repère local de mètres pour Blender."""
import json, struct
import numpy as np
from citydata import CACHE,atomic_bytes,atomic_json
from export import load

BASE=CACHE/'actualisations'/'to-lyon'
ORIGIN=np.array([844500.,6519450.,168.])
NAMES={1275866178:'To-Lyon',1480415906:'Galerie de la gare',1480415915:'Hôtel',1480415916:'Porte-à-faux'}
METAL={'metal':(.54,.31),'glass':(.67,.14),'roof':(.07,.82)}

def chunk(data,kind):
    padding=b' ' if kind==b'JSON' else b'\0'
    buf=data+padding*((-len(data))%4)
    return struct.pack('<I4s',len(buf),kind)+buf

def build():
    buffer=bytearray()
    doc=dict(asset=dict(version='2.0',generator='Lyon, surfaces hors-sol mesurées et complétées',
                   copyright='Métropole de Lyon 2023 / IGN BD TOPO 2026, Licence Ouverte 2.0'),
             scene=0,scenes=[dict(nodes=[])],nodes=[],meshes=[],materials=[],
             accessors=[],bufferViews=[],buffers=[],extras=dict(crs='EPSG:2154',origin_ENH=ORIGIN.tolist(),
                      world_to_gltf='x=E-E0, y=H-H0, z=N0-N'))
    def access(arr,kind,position=False):
        data=np.ascontiguousarray(arr,dtype='<f4')
        item=dict(bufferView=len(doc['bufferViews']),componentType=5126,count=len(data),type=kind)
        if position:
            item['min']=data.min(axis=0).tolist()
            item['max']=data.max(axis=0).tolist()
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(buffer),byteLength=data.nbytes,target=34962))
        buffer.extend(data.tobytes())
        doc['accessors'].append(item)
        return len(doc['accessors'])-1
    inputs={}
    for path in sorted((BASE/'meshes').glob('*.npz')):
        d=load(path)
        key=str(d['material'])
        metal,rough=METAL[key]
        doc['materials'].append(dict(name=key,pbrMetallicRoughness=dict(metallicFactor=metal,roughnessFactor=rough)))
        inputs[key]=d
    total=0
    for bid,name in NAMES.items():
        prim=[]
        for i,(mat,d) in enumerate(inputs.items()):
            tri=d['faces'][d['building_id']==bid]
            if not len(tri):continue
            local=d['vertices'][tri]-ORIGIN
            xyz=local[:,:,[0,2,1]]*np.array([1.,1.,-1.])
            normal=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
            normal/=np.linalg.norm(normal,axis=1)[:,None]
            color=d['color'][tri].reshape(-1,3)/255.
            linear=np.where(color<.04045,color/12.92,((color+.055)/1.055)**2.4)
            attributes=dict(POSITION=access(xyz.reshape(-1,3),'VEC3',True),
                            NORMAL=access(np.repeat(normal,3,axis=0),'VEC3'),
                            COLOR_0=access(linear,'VEC3'),
                            TEXCOORD_0=access(d['uv'][tri].reshape(-1,2),'VEC2'))
            prim.append(dict(attributes=attributes,material=i,mode=4))
            total+=len(tri)
        if not prim:raise ValueError(name)
        doc['scenes'][0]['nodes'].append(len(doc['nodes']))
        doc['nodes'].append(dict(mesh=len(doc['meshes']),name=name,extras={'building_id':bid}))
        doc['meshes'].append(dict(name=name,primitives=prim))
    doc['buffers'].append(dict(byteLength=len(buffer)))
    js=chunk(json.dumps(doc,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8'),b'JSON')
    raw=chunk(bytes(buffer),b'BIN\0')
    source=struct.pack('<4sII',b'glTF',2,12+len(js)+len(raw))+js+raw
    path=BASE/'To-Lyon.glb'
    atomic_bytes(path,source)
    verify(path,total)
    print(path,total,len(source),flush=True)

def verify(path,expected):
    data=path.read_bytes()
    sig,version,size=struct.unpack_from('<4sII',data)
    if sig!=b'glTF' or version!=2 or len(data)!=size:raise ValueError('En-tête GLB')
    n=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+n])
    start=28+n
    counts=0
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            nverts=[]
            for field,idx in p['attributes'].items():
                a=doc['accessors'][idx]
                v=doc['bufferViews'][a['bufferView']]
                arr=np.frombuffer(data,dtype='<f4',count=v['byteLength']//4,offset=start+v['byteOffset']).reshape(a['count'],-1)
                if not np.isfinite(arr).all():raise ValueError(field)
                if field=='NORMAL' and not np.allclose(np.linalg.norm(arr,axis=1),1.,atol=.00001):raise ValueError('Normales GLB')
                nverts.append(len(arr))
            if len(set(nverts))!=1 or nverts[0]%3:raise ValueError('Attributs GLB')
            counts+=nverts[0]//3
    if counts!=expected:raise ValueError('Faces GLB manquantes')

if __name__=='__main__':build()

