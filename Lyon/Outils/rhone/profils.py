"""Mesure de profils, contrôle des parements et des sols."""
from hautes import *
from surface import *
from scipy.spatial import cKDTree
class Survey:
    def __init__(self,minx=-390,maxx=90,miny=-140,maxy=500):
        p=points()
        x,y,z,c=p.T
        self.raw=p[(x>minx)&(x<maxx)&(y>miny)&(y<maxy)]
        del p,x,y,z,c
        self.ground=self.raw[self.raw[:,3]==2,:3]
        self.kd=cKDTree(self.ground[:,:2])
    def sample(self,xy,n=11,return_distance=False):
        a=np.asarray(xy)[...,:2]
        d,l=self.kd.query(a,k=n)
        z=np.median(self.ground[l,2],axis=-1).astype('f8')
        if return_distance:return z,d.max(axis=-1)
        return z
    def profile(self,a,b,d=.5):
        a,b=np.array(a)[:2],np.array(b)[:2]
        n=round(np.linalg.norm(b-a)/d)
        xy=np.linspace(a,b,n+1)
        h,r=self.sample(xy,7,True)
        print(' '.join(str(v) for v in [a.round(1),b.round(1),'L',round(chain(xy)[-1],1),'D',round(np.max(r),2)]))
        print(' '.join([str(int(round(z*100-16000))) if rr<.8 else '-' for z,rr in zip(h,r)]))
def across(y,*ids):
    def at(k):
        a=fpc(k)
        if a[0,1]>a[-1,1]:a=a[::-1]
        return np.array([np.interp(y,a[:,1],v) for v in a.T])
    return np.array([at(k) for k in ids])
if __name__=='__main__':
    s=Survey()
    for y,ids in ((18,(152327,152908,152310,151984)),(138,(151802,153325,153452,153269,152409,152566)),(180,(151802,153325,153452,153269,152409,152566))):
        v=across(y,*ids)
        edge=axis_shore([y])[0,1]
        print('y',y,'x',np.r_[edge,v[:,0]].round(1))
        s.profile([edge,y],[v[-1,0]+1,y])
    for y in [275,340,425,80]:
        edge=axis_shore([y])[0,1]
        s.profile([edge,y],[(-17 if y==80 else 68),y],.7)
