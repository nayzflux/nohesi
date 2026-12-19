"""Aide à la lecture des retours LiDAR des deux carrefours."""
from survey import *
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
def heights(box,low,high):
    z=clouds()[0]
    x0,y0,x1,y1=box
    filt=z[(z[:,0]>x0)&(z[:,1]>y0)&(z[:,0]<x1)&(z[:,1]<y1)]
    dh=filt[:,2]-ground(filt[:,0],filt[:,1])
    ok=(dh>=low)&(dh<=high)
    return np.column_stack((filt[ok,:3],dh[ok]))
def bright(box,low,high,r=.33,pp=4,lmax=6,lmin=.1,brief=False):
    sub=heights(box,low,high)
    kd=cKDTree(sub[:,:2])
    s=kd.sparse_distance_matrix(kd,r,output_type='coo_matrix')
    n,g=connected_components(s,directed=False)
    center=[]
    ids=np.argsort(g)
    for indices in np.split(ids,np.flatnonzero(np.diff(g[ids]))+1):
        if len(indices)<pp:continue
        row=sub[indices,:];xy=row[:,:2]
        size=np.linalg.norm(np.ptp(xy,axis=0))
        if size>lmax or size<lmin:continue
        x,y=np.mean(xy,axis=0)
        cov=np.cov(xy.T);vv,base=np.linalg.eigh(cov)
        tangent=base[:,-1];az=np.degrees(np.arctan2(*tangent))%180.
        length=np.ptp(xy@tangent)
        thickness=np.ptp(xy@base[:,0])
        li=[(math.hypot(e-x,f-y),i)for i,(_,_,e,f,_) in street().items()if abs(x-e)<3 and abs(y-f)<3]
        lab=''if not li or min(li)[0]>.95 else min(li)[1]
        point=(x,y,row[:,3].min(),row[:,3].max(),length,thickness,az,len(indices),lab)
        if brief and lab:continue
        center.append(point)
    for p in sorted(center,key=lambda r:-r[1]): print('%7.2f %6.2f %4.1f-%4.1f %4.2fx%4.2f b%3d n%-4d %s'%p)
def abribus():
    p=heights((1180,15,1184.08,18.4),2.2,2.6)
    if len(p)<100:raise ValueError('Relancer survey.py lidar pour inclure le cours Gambetta')
    center,dims,az=cv2.minAreaRect(p[:,:2].astype('float32'))
    print('Toit AB00012, centre',np.round(np.array(center)+O,3), 'dimensions',np.round(dims,3),
          'angle en degrés',round(az,3),'altitude médiane',round(float(np.median(p[:,2])),3))
if __name__=='__main__':
    abribus()
    for box in [(723,143,803,212),(1013,21,1115,111)]:
        print('Panneaux')
        bright(box,2.1,5.1,r=.39,pp=6,lmin=.3,lmax=4.5,brief=True)
        print('Mâts')
        bright(box,6,18,r=.37,pp=6,lmin=.3,lmax=6)

