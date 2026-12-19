"""Contrôle d'altitude par intersections verticales avec les surfaces générées."""
from controle import *
from shapely import STRtree
from collections import defaultdict

def samples():
    rng=np.random.default_rng(2023)
    all_points=[]
    for f in relevant():
        a=np.load(OUT/f'{f}.npy',mmap_mode='r')
        p=a[rng.integers(0,len(a),size=max(1,len(a)//18))]
        x,y,z,c=p.T
        keep=(c==2)&(z>163.05)&(z<172.)&(x>-355)&(x<74)&(y>-120)&(y<478)
        all_points.append(p[keep,:3])
    return np.concatenate(all_points)
def intersect(t,q,mode='top'):
    t=t[np.abs(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2])>1.e-7]
    tree=STRtree(sh.polygons(t[:,:,:2]))
    i,j=tree.query(sh.points(q[:,:2]),predicate='intersects')
    A=t[j,0]
    normal=np.cross(t[j,1]-A,t[j,2]-A)
    z=A[:,2]-np.sum(normal[:,:2]*(q[i,:2]-A[:,:2]),axis=1)/normal[:,2]
    h=np.full(len(q),-1.e6)
    if mode=='top':np.maximum.at(h,i,z)
    else:
        d=abs(q[i,2]-z)
        k=np.argsort(d)[::-1]
        h[i[k]]=z[k]
    return np.where(h>-1.e5,h,np.nan)
def measure():
    p=samples()
    mask=sh.union_all([geometry(f) for f in json.loads((OUT/'masque.geojson').read_text('utf-8'))['features']])
    raw=body()
    bridge=sh.union_all([geometry(f) for f in json.loads((ROOT/'Cache/pont/masque.geojson').read_text('utf8'))['features']])
    target=mask.difference(raw).difference(bridge.buffer(1.)).buffer(-.2)
    sh.prepare(target)
    p=p[sh.contains_xy(target,*p[:,:2].T)]
    print(len(p),'impacts contrôlés',flush=True)
    t=np.concatenate([v[f] for name,v,f,role,mat,col in files(OUT/'meshes') if role=='ground'])
    h=intersect(t,p)
    x,y,z=p.T
    valid=np.isfinite(h)
    dz=h-z
    data={}
    def add(k,ids):
        d=dz[valid&ids]
        if len(d):
            data[k]=[int(len(d)),*np.percentile(np.abs(d),[50,80,90,95,99]).round(3).tolist(),round(float(np.median(d)),3)]
            print(k,*data[k],flush=True)
    add('tous',valid)
    add('ouest',x<-130)
    for i in range(-20,480,20):
        add(f'est {i}',(x>-120)&(y>i)&(y<i+20))
    (OUT/'comparaison-lidar.json').write_text(json.dumps(data,indent=2))
    np.save(OUT/'ecarts-h.npy',np.c_[p,h][valid])
    trees_file=ROOT/'Cache/arbres/instances.json'
    if trees_file.exists():
        records=json.loads(trees_file.read_text('utf-8-sig'))
        xyh=np.array([[a['e'],a['n'],a['h']] for a in records],dtype='f8').reshape(-1,3)-[*XY,0.]
        control=intersect(t,xyh)
        gaps=np.abs(control-xyh[:,2])
        gaps=gaps[np.isfinite(gaps)]
        if len(gaps):
            check=dict(troncs=len(gaps),mediane_m=float(np.median(gaps)),max_m=float(gaps.max()),
                       plus_de_20cm=int(np.sum(gaps>.20)))
            (OUT/'raccord-arbres.json').write_text(json.dumps(check,indent=2))
if __name__=='__main__':measure()


