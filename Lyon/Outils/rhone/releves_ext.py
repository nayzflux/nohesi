"""Coupe des berges et relevé des grands équipements du centre nautique."""
from diagnostic import *
from scipy.spatial import cKDTree
def cloud(k,u0,v0,u1,v1,minz=158.,maxz=181.,classes=None):
    slices=[]
    for name in relevant():
        a=np.load(OUT/f'{name}.npy',mmap_mode='r')
        p=world(k,[(u0,v0),(u1,v0),(u1,v1),(u0,v1)])
        xy=p.min(axis=0);XYp=p.max(axis=0)
        x,y,z,c=a.T
        mask=(x>=xy[0])&(x<=XYp[0])&(y>=xy[1])&(y<=XYp[1])&(z>=minz)&(z<=maxz)
        cand=a[mask]
        if classes:cand=cand[np.isin(cand[:,3],classes)]
        if len(cand):
            p=local(k,cand)
            mask=(p[:,0]>=u0)&(p[:,0]<=u1)&(p[:,1]>=v0)&(p[:,1]<=v1)
            slices.append(np.c_[p[mask],cand[mask,2:]])
    return np.concatenate(slices) if slices else np.empty((0,4))
def high():
    dst=EXT/'structures.npy'
    names=['18425_51740','18430_51740']
    import hashlib
    refs={f:digest(LAS/(f+'.laz')) for f in names}
    meta=dst.with_suffix('.npy.json')
    if not valid_slice(dst,refs):
        result=[]
        for name in names:
            with laspy.open(LAS/(name+'.laz'),laz_backend=laspy.LazBackend.Lazrs) as f:
                for a in f.chunk_iterator(1000000):
                    z=np.asarray(a.z)
                    take=(z>175)&(z<207)
                    if not take.any():continue
                    p=np.column_stack(TRANSFORM.transform(np.asarray(a.x)[take],np.asarray(a.y)[take]))-XY
                    q=local('berge-e',p)
                    mask=(q[:,0]>-55.)&(q[:,0]<10.)&(q[:,1]>-400)&(q[:,1]<0.)
                    result.append(np.c_[q[mask],z[take][mask],np.asarray(a.classification)[take][mask]])
        pts=np.concatenate(result).astype('f4')
        EXT.mkdir(parents=True,exist_ok=True)
        np.save(dst,pts)
        meta.write_text(json.dumps({'source':refs,'cache':digest(dst)},indent=2))
    return np.load(dst,allow_pickle=False)
def strip(k,u,v,r=.35,pct=50,classes=(2,)):
    a=cloud(k,min(u)-1,min(v)-1,max(u)+1,max(v)+1,classes=classes)
    tree=cKDTree(a[:,:2])
    print('x',*u)
    for y in v:
        xy=np.c_[u,np.full(len(u),y)]
        clusters=tree.query_ball_point(xy,r)
        z=[np.percentile(a[j,2],pct) if len(j) else np.nan for j in clusters]
        print(y,' '.join('---' if np.isnan(vv) else f'{vv-160:.2f}' for vv in z))
if __name__=='__main__':
    p=high()
    print('Hors-gabarit',len(p))
    for yy in [-72,-176,-297,-371]:
        a=p[(np.abs(p[:,1]-yy)<11)&(np.abs(p[:,0]+20)<13)]
        print(yy,len(a),np.percentile(a[:,2],[5,20,50,80,95,100]))
