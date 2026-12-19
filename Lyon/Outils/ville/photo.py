"""Conversion locale des tuiles Lyon b3dm/glTF 1 + CESIUM_RTC vers RIV2."""
import argparse,struct,json,logging,time,os,hashlib
import numpy as np
from pathlib import Path
from repere import *
from collecte import Source
from collections import Counter

def decode(b,geo):
    hdr=struct.unpack_from('<4s6I',b)
    assert hdr[:3]==(b'b3dm',1,len(b))
    offset=28+sum(hdr[3:])
    magic,rev,length,dsize,form=struct.unpack_from('<4s4I',b,offset)
    if (magic,rev,form)!=(b'glTF',1,0) or length+offset>len(b):raise ValueError('glTF non pris en charge')
    begin=offset+20
    gl=json.loads(b[begin:begin+dsize].strip(b' \n\r\0'))
    binary=memoryview(b)[begin+dsize:offset+length]
    base=np.array(gl['extensions']['CESIUM_RTC']['center'],float)
    for node in gl['nodes'].values():
        assert node.get('matrix',[]) in [[],np.eye(4).ravel().tolist(),[1,0,0,0,0,0,-1,0,0,1,0,0,0,0,0,1]]
    def view(v):
        info=gl['bufferViews'][v];o=info.get('byteOffset',0)
        return binary[o:o+info['byteLength']]
    def accessor(k):
        a=gl['accessors'][k]
        dim={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        fmt=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
        return np.ndarray((a['count'],dim),fmt,view(a['bufferView']),a.get('byteOffset',0),
                          strides=(a.get('byteStride') or dim*fmt.itemsize,fmt.itemsize))
    prims=[q for m in gl['meshes'].values() for q in m['primitives']]
    J=geo.jacobian(base)
    for q in prims:
        assert q.get('mode',4)==4
        attrs=q['attributes']
        points=geo.absolute(accessor(attrs['POSITION'])+base)
        uv=accessor(attrs['TEXCOORD_0'])
        norm=unit(accessor(attrs['NORMAL'])@np.linalg.inv(J.T))
        tri=accessor(q['indices']).reshape(-1,3).astype('<i4')
        key=gl['materials'][q['material']]['values']['diffuse']
        ref=gl['textures'][key]['source']
        img=gl['images'][ref]['extensions']['KHR_binary_glTF']
        texture=view(img['bufferView'])
        yield points,tri,uv,norm,texture

def prepare(p,t,uv,n,texture,path,clip=None):
    if clip is not None and len(t):
        p,t=clip(p,t)
    if not len(t):return 0
    save(path,ue(p),t,uv,n*AXES,texture=texture)
    return len(t)

def example():
    geo=Geodesie()
    for path in [D/'pyramid/p-00000.b3dm',D/'Tile-103-166-1-1/m-00077.b3dm',D/'Tile-103-166-1-1/u-00000.b3dm']:
        parts=list(decode(path.read_bytes(),geo))
        for p,t,uv,n,j in parts:
            a,b,c=p[t].transpose(1,0,2)
            calc=np.cross(b-a,c-a)
            print(path.name,'ranges',p.min(0).round(2),p.max(0).round(2),len(t),'CCW',np.mean(np.sum(calc*n[t[:,0]],axis=1)>0),'Up',np.mean(n[:,2]>0),'UV',uv.min(0),uv.max(0),len(j))
            dest=C/'test.riv'
            prepare(p,t,uv,n,j,dest)
            b,f,tex=readmesh(dest)
            assert np.array_equal(f,t) and np.allclose(enu(b['pos']),p,rtol=0,atol=.005)
            assert tex==j
if __name__=='__main__':example()

