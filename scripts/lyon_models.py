"""Extract untextured triangles from the LIRIS conversion of Métropole CityGML."""
from lyon_sources import *
import struct
import numpy as np
from collections import defaultdict
to_geo=Transformer.from_crs(3946,4326,always_xy=True)

def objects(layer):
    info=json.loads((root/(layer+'.json')).read_bytes())
    for item in info['root']['children']:
        raw=(root/layer/Path(item['content']['uri']).name).read_bytes()
        offset=28+sum(struct.unpack_from('<4I',raw,12))
        assert raw[offset:offset+4]==b'glTF'
        n=struct.unpack_from('<I',raw,offset+12)[0]
        gltf=json.loads(raw[offset+20:offset+20+n])
        data=offset+28+n
        def array(attr):
            a=gltf['accessors'][attr]
            b=gltf['bufferViews'][a['bufferView']]
            assert a['componentType']==5126
            count=a['count']*(3 if a['type']=='VEC3' else 1)
            return np.frombuffer(raw,'<f4',count,data+b.get('byteOffset',0)+a.get('byteOffset',0))
        attr=gltf['meshes'][0]['primitives'][0]['attributes']
        ids=array(attr['_BATCHID'])
        pts=array(attr['POSITION']).reshape(-1,3)+item['transform'][12:15]
        # Transform a small number of unique vertices, dropping normals and UVs.
        for group in np.split(pts,np.flatnonzero(np.diff(ids))+1):
            if len(group)<3:continue
            u,ix=np.unique(group,axis=0,return_inverse=True)
            lon,lat=to_geo.transform(u[:,0],u[:,1])
            x,z=local(lon,lat)
            yield np.stack([x,u[:,2],z],axis=1),ix.reshape(-1,3)

def models():
    output=defaultdict(list)
    footprints=[]
    stats=Counter()
    for bridge,layer in enumerate(('Lyon_2018','Lyon_2018_Bridges_TileSet')):
        for p,index in objects(layer):
            x,y,z=p.mean(axis=0)
            if not inside(x,z):continue
            # Reserve the most detailed geometry for the historic centre and skyline.
            if not bridge and not (-2000<x<2300 and -2700<z<3100):continue
            if not bridge and (np.ptp(p[:,1])<2 or np.ptp(p[:,0])<2 or np.ptp(p[:,2])<2):continue
            if not bridge and ((x-1967)**2+(z+142)**2<45**2 or (x-1706)**2+(z+116)**2<38**2):continue
            q=np.rint(p*10).astype(np.int32)
            if not bridge:
                footprint=geo.MultiPoint(p[:,[0,2]]).convex_hull
                if footprint.area<18:continue
                footprints.append(footprint)
            if len(p)>65535:raise ValueError('oversize mesh')
            # Flat record, XYZ in decimetres and local triangle indices.
            output[int(x//240)*1000+int(z//240)].append([bridge,q.ravel().tolist(),index.ravel().tolist()])
            stats[layer]+=1
            stats['faces']+=len(index)
            if len(index)>5000:print('large',round(x),round(z),len(index))
    print(stats,flush=True)
    return output,footprints
if __name__=='__main__':
    cache('models',models())
