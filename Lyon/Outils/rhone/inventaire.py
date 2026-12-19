"""Extraction des blocs de granit dans le miroir et contrôle des grands mâts."""
from promenade import *
from decoupes import axes
import rasterio,cv2
from scipy.spatial import cKDTree
from rasterio.windows import from_bounds
def frame(name):
    ori,ex,bounds=axes[name];ex=unit(np.array(ex));ey=np.array([-ex[1],ex[0]])
    return np.array(ori),ex,ey
def world(name,pos):
    ori,x,y=frame(name)
    return ori+np.asarray(pos)@np.array([x,y])
def local(name,p):
    ori,x,y=frame(name)
    return (np.asarray(p)[...,:2]-ori)@np.column_stack([x,y])
def rocks():
    m=Meshes();parts=sections()
    paths,lakes=make(m,parts)
    bb=(-30,102,45,261)
    with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
        win=from_bounds(*(np.asarray(bb)+[*XY,*XY]),ds.transform).round_offsets().round_lengths()
        transform=ds.window_transform(win)
        col=ds.read([1,2,3],window=win).transpose(1,2,0)
    gray=cv2.cvtColor(col,cv2.COLOR_RGB2GRAY)
    delta=gray.astype(float)-cv2.blur(gray,(25,25))
    isolated=((gray>147)&(delta>20.)).astype(np.uint8)
    isolated=cv2.morphologyEx(isolated,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    _,_,stats,centers=cv2.connectedComponentsWithStats(isolated)
    hits=(stats[:,4]>31)&(stats[:,4]<370)&(stats[:,2]<25)&(stats[:,3]<25)&(stats[:,2]>5)&(stats[:,3]>5)
    c=np.column_stack(transform*(centers[hits,0]+.5,centers[hits,1]+.5))-XY
    p=np.c_[c,stats[hits,2:4]*.05,stats[hits,4]]
    for name in ['N','N2']:
        shor,end=lakes[name]
        erode=-.11 if name=='N' else .2
        g=sh.Polygon(np.vstack([shor[:,:2],end[::-1,:2]])).buffer(erode)
        q=p[sh.contains_xy(g,*p[:,:2].T)]
        steps=q[np.argsort(q[:,1])]
        print(name,len(steps))
        print(np.c_[local('est-1' if name=='N' else 'est-2',steps),steps[:,2:]].round(2).tolist())
def poles():
    sample=[]
    for f in relevant():
        a=np.load(OUT/f'{f}.npy',mmap_mode='r')
        x,y,z,c=a.T
        f=a[(x>-67)&(x<76)&(y>-22)&(y<474)&(z>165)&(z<181)&(c!=2)&(c!=9)]
        sample.append(f)
    pts=np.concatenate(sample)[:,:3]
    tree=cKDTree(pts[:,:2])
    lamps=[('est-1',[(6,24),(20,16),(20,46),(8,76),(19,92)]),('est-2',[(4.7,22),(13,48)]),('est-sud',[(10,26),(10,68),(28,36),(29,65)])]
    for name,points in lamps:
        for i,p in enumerate(world(name,points)):
            hit=tree.query_ball_point(p,2.)
            if len(hit)<2:continue
            local_points=pts[hit]
            labels,g=np.unique(np.rint(local_points[:,:2]*4),return_inverse=True,axis=0)
            n=np.bincount(g)
            coverage=np.bincount(np.unique(np.c_[g,(local_points[:,2]*2).astype(int)],axis=0)[:,0])
            k=np.argsort(coverage)[-1]
            xy=labels[k]/4
            height=pts[tree.query_ball_point(xy,.42)]
            print(name,points[i],local(name,[xy]).round(2).tolist(),xy.tolist(),len(height),np.percentile(height[:,2],[3,94,100]).round(2),coverage[k])
if __name__=='__main__':rocks();poles()
