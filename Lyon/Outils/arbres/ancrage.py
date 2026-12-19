"""Sample the actual triangle surfaces that receive the tree roots.

With --appliquer, updates only the IGN69 H component of existing poses.
The original 'sol_lidar' stays available to make this step idempotent.
"""
import argparse
from collections import Counter
import numpy as np
import shapely
from sources import ROOT,CACHE,BBOX,load,save_json
from implantation import layers

def ground_files():
    for path in sorted((ROOT/'Cache'/'terrain'/'meshes').glob('T_*.npz')):
        _,x,y,size=path.stem.split('_')
        x,y,size=map(float,(x,y,size))
        if x>BBOX[2] or y>BBOX[3] or x+size<BBOX[0] or y+size<BBOX[1]: continue
        yield 'terrain',path
    for folder in ('voirie','rhone'):
        for path in sorted((ROOT/'Cache'/folder/'meshes').glob('*.npz')):
            yield folder,path

def mask(name):
    g=shapely.union_all(layers(ROOT/'Cache'/name/'masque.geojson'))
    if not shapely.is_valid(g):g=shapely.make_valid(g)
    shapely.prepare(g)
    return g

def intersect(trees,index,vertices,faces):
    # A point query against arbitrary irregular road triangulations, including
    # large narrow triangles. Skip projected vertical walls.
    for block in np.array_split(faces,max(1,(len(faces)+24999)//25000)):
        q=vertices[block]
        boxes=shapely.box(q[:,:,0].min(axis=1)-1e-6,q[:,:,1].min(axis=1)-1e-6,
                          q[:,:,0].max(axis=1)+1e-6,q[:,:,1].max(axis=1)+1e-6)
        ti,ii=index.query(boxes)
        if not len(ii): continue
        a,b,c=q[ti].transpose(1,0,2)
        u=b-a;v=c-a
        d=trees[ii]-a[:,:2]
        det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
        present=np.abs(det)>1.e-10
        det=np.where(present,det,1.)
        s=(d[:,0]*v[:,1]-d[:,1]*v[:,0])/det
        t=(u[:,0]*d[:,1]-u[:,1]*d[:,0])/det
        inside=present&(s>=-1e-7)&(t>=-1e-7)&(s+t<=1.+1e-7)
        z=a[:,2]+u[:,2]*s+v[:,2]*t
        for i,h in zip(ii[inside],z[inside]):
            yield int(i),float(h)

def main(apply=False):
    inst=load(CACHE/'instances.json')
    xy=np.array([(t['e'],t['n']) for t in inst])
    index=shapely.STRtree(shapely.points(xy))
    hits=[[] for _ in inst]
    masks={k:mask(k) for k in ('rhone','voirie')}
    used=[]
    for group,path in ground_files():
        with np.load(path,allow_pickle=False) as m:
            role=str(m['role'])
            if role not in ('terrain','ground','road'): continue
            v=m['vertices'].astype(np.float64);f=m['faces']
        if not len(f): continue
        if group=='terrain':
            # Match the structural underlay in Outils/ville/assembler.py.
            for k,zone in masks.items():
                affected=shapely.intersects_xy(zone,v[:,0],v[:,1])
                if k=='rhone': v[affected,2]=np.minimum(v[affected,2],162.02)
                else: v[affected,2]-=.08
        for i,h in intersect(xy,index,v,f):
            hits[i].append((group,path.name,role,round(h,3)))
        used.append(str(path.relative_to(ROOT).as_posix()))
    unresolved=[]; sample=[]; stats=Counter()
    for item,candidates in zip(inst,hits):
        z=item['sol_lidar']
        # A nearby constructed pavement takes priority over an underlay.
        valid=[r for r in candidates if abs(z-r[3])<=.85]
        if not valid and len(candidates)==1 and candidates[0][0]=='terrain':
            # At the outer edge of the Rhône underlay, lowering adjacent
            # vertices can introduce a local drop of nearly a metre.
            centre=shapely.Point(item['e'],item['n'])
            if centre.distance(masks['rhone'])<.45 and abs(z-candidates[0][3])<=1.: valid=candidates
        if valid:
            g,path,role,target=min(valid,key=lambda q:(q[0]=='terrain',abs(q[3]-z),q[1]))
            source=g+'/'+path
            stats[g]+=1
            sample.append(target-z)
        else:
            unresolved.append(dict(source_id=item['source_id'],e=item['e'],n=item['n'],lidar=z,candidats=candidates))
            source='lidar'
            stats[source]+=1
            target=z
        item['h']=target
        item['surface']=source
    alerts=[dict(source_id=t['source_id'],e=t['e'],n=t['n'],surface=t['surface'],z=t['h'],sol_lidar=t['sol_lidar']) for t in inst if abs(t['h']-t['sol_lidar'])>.25]
    result=dict(poses=len(inst),sources=dict(stats),non_resolus=len(unresolved),a_verifier=unresolved,ecarts_sup_25cm=alerts,
                ecart_absolu_lidar_m=np.percentile(np.abs(sample),[50,90,95,99,100]).round(3).tolist() if sample else [],
                quantiles=[50,90,95,99,100],applique=apply,maillages=used)
    print({k:v for k,v in result.items() if k not in ('a_verifier','maillages','ecarts_sup_25cm')})
    save_json(CACHE/'ancrage.json',result,2)
    if apply:
        assert len(sample) and len(unresolved)<len(inst)*.12
        save_json(CACHE/'instances.json',inst)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--appliquer',action='store_true',help='write H and surface to instances.json after validation')
    main(parser.parse_args().appliquer)

