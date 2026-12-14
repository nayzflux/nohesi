"""Check the photomesh frame against two independent surveys, without fitting it.

Example: python -B scripts/geo/mesh_check_frame.py --tiles 0 -1 -999 -1002
Requires .geo/pcrs-facades.npz (PCRS Métropole de Lyon, facade),
.geo/terrain-shared.npy (LiDAR DTM) and local 2023 observations.
Residuals are metres, positive up for terrain and outward for facades.
"""
import argparse
import pickle
from mesh_tiles import ROOT, WORK, CACHE, MeshCity
from facade_images import walls
from pyproj import Transformer
from scipy.ndimage import map_coordinates
import cv2
import numpy as np


def road_level(city,names,terrain):
    heights=[]
    for name in sorted(names):
        for points,tri,*_ in city.parts(name):
            faces=points[tri]
            normal=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
            flat=(normal[:,1]>.10)&(normal[:,1]>.995*np.linalg.norm(normal,axis=1))
            x,y,z=faces[flat].mean(axis=1).T
            h=map_coordinates(terrain,[(z+5760)/2,(x+5760)/2],order=1)
            heights.extend((y-h)[np.abs(y-h)<3])
    return np.array(heights)


def cadastral_edges():
    survey=np.load(ROOT/'.geo/pcrs-facades.npz')
    vertices=survey['coords']
    lon,lat=Transformer.from_crs(2154,4326,always_xy=True).transform(*vertices[:,:2].T)
    x,z=(lon-4.83365)*77800,(45.7578-lat)*111140
    connected=np.ones(len(x)-1,bool)
    connected[survey['offsets'][1:-1]-1]=False
    return np.stack((x[:-1],z[:-1],x[1:],z[1:]))[:,connected]


def wall_residuals(file,edges):
    survey=pickle.loads((WORK/'survey'/file.name).read_bytes())
    views=pickle.loads(file.read_bytes())
    depths=pickle.loads((CACHE/'depth'/file.name).read_bytes())
    frames={key:w for key,_,w in walls(survey) if key in views}
    if not frames:return [],set()
    x,z=np.asarray([w['origin'] for w in frames.values()]).T
    reach=max(w['width'] for w in frames.values())+5
    a,b,u,v=edges
    local=(np.maximum(a,u)>x.min()-reach)&(np.minimum(a,u)<x.max()+reach)
    local&=(np.maximum(b,v)>z.min()-reach)&(np.minimum(b,v)<z.max()+reach)
    a,b,u,v=edges[:,local]
    length=np.hypot(u-a,v-b)
    residuals=[]
    for key,w in frames.items():
        mm=cv2.imdecode(np.frombuffer(depths[key],np.uint8),cv2.IMREAD_UNCHANGED)
        if cv2.countNonZero(mm)<=.55*mm.size: continue
        dx,dz=w['direction']
        f=w['facing']
        px,pz=w['origin']
        width=w['width']
        left=(a-px)*dx+(b-pz)*dz
        right=(u-px)*dx+(v-pz)*dz
        off=f*((a+u-2*px)*-dz+(b+v-2*pz)*dx)/2
        parallel=np.abs((u-a)*dz-(v-b)*dx)<length*.03
        overlap=np.minimum(np.maximum(left,right),width)-np.maximum(np.minimum(left,right),0)
        match=(overlap>.5)&(np.abs(off)<2)&parallel
        if overlap[match].sum()<.45*width: continue
        measured=(np.median(mm[mm>0])-32768)/1000
        reference=np.average(off[match],weights=overlap[match])
        residuals.append((-dz*f,dx*f,measured-reference))
    return residuals,{name for _,names in views.values() for name in names}


def describe(title,residuals):
    if len(residuals):
        print(title,'n',len(residuals),'p10/25/50/75/90',
              np.percentile(residuals,[10,25,50,75,90]).round(3))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles',type=int,nargs='+',required=True)
    args=parser.parse_args()
    city=MeshCity()
    terrain=np.load(ROOT/'.geo/terrain-shared.npy',mmap_mode='r')
    all_edges=cadastral_edges()
    offsets=[]
    for key in args.tiles:
        walls_here,names=wall_residuals(CACHE/'walls'/f'{key}.pkl',all_edges)
        offsets.extend(walls_here)
        describe(f'{key} heights',road_level(city,names,terrain))
        describe(f'{key} walls',[v[2] for v in walls_here])
    if len(offsets)>=3:
        dx,dz,d=np.asarray(offsets).T
        describe('All walls',d)
        if np.linalg.matrix_rank(np.c_[dx,dz])==2:
            print('Diagnostic XZ translation',np.linalg.lstsq(np.c_[dx,dz],d,rcond=None)[0])


if __name__=='__main__':
    main()
