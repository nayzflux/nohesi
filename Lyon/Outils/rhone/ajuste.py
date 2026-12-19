"""Ajustement des girons du théâtre et du skatepark sur profils du sol laser."""
import gradins
from altitude import *
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d,median_filter

def adjust():
    groups=[]
    for f in relevant():
        v=np.load(OUT/f'{f}.npy',mmap_mode='r')
        x,y,z,c=v.T
        groups.append(v[(c==2)&(x>-55)&(x<65)&(y>-23)&(y<265)&(z>163.3)&(z<171.4),:3])
    p=np.concatenate(groups)
    kd=cKDTree(p[:,:2])
    profiles={}
    for name,q in gradins.sections().items():
        if name not in ('S','N','N2'):continue
        for i in range(0,q.shape[1],2):
            a,b=q[:,i],q[:,i+1]
            n=(10,8)[i//2] if name=='S' else (3,5,8)[i//2]
            width=np.linalg.norm(b[:,:2]-a[:,:2],axis=1)
            station=np.linspace(0,1,145)
            xy=a[:,None,:2]*(1-station[None,:,None])+b[:,None,:2]*station[None,:,None]
            d,k=kd.query(xy,k=9)
            h=np.median(p[k,2],axis=2)
            h=median_filter(h,size=(1,5),mode='nearest')
            h=gaussian_filter1d(h,.75,axis=0,mode='nearest')
            hz=np.maximum.accumulate(h,axis=1)
            raw=np.full((len(q),n),0.)
            for m,(low,high) in enumerate(zip(a[:,2],b[:,2])):
                z=np.minimum(low+np.arange(n+1)*max(.42,(high-low)/n),high)
                if z[-1]<high:z[-1]=high
                mid=.5*(z[1:]+z[:-1])
                nominal=np.minimum(np.arange(n)*max(.42,(high-low)/n)/max(.2,high-low-.42),1.)
                fit=np.interp(mid,hz[m],station)
                fit=np.where((z[1:]-z[:-1])>.03,fit,1.)
                raw[m]=np.clip(fit,nominal-1.6/width[m],nominal+1.6/width[m])
            raw=gaussian_filter1d(raw,.82,axis=0,mode='nearest')
            raw[:,0]=0.;raw[:,-1]=1.
            for j in range(1,n):raw[:,j]=np.maximum(raw[:,j],raw[:,j-1]+.025/width)
            raw[:,-1]=1.
            for j in range(n-2,-1,-1):raw[:,j]=np.minimum(raw[:,j],raw[:,j+1]-.025/width)
            # Lissage longitudinal limité aux stations proches (échantillonnage irrégulier).
            s=chain(a)
            for _ in range(2):
                new=raw.copy()
                for r in range(1,len(q)-1):
                    smooth=((s[r]-s[r-1])*raw[r+1]+(s[r+1]-s[r])*raw[r-1])/(s[r+1]-s[r-1])
                    new[r]=raw[r]*.25+smooth*.75
                raw=new
            # Le bord d'une marche en pierre suit une courbe de grand rayon. Écarter les
            # oscillations locales du laser dues aux nez, aux branches et aux ombres portées.
            radius={'S':6.8,'N':4.6,'N2':3.8}[name]
            weight=np.exp(-.5*((s[:,None]-s[None,:])/radius)**2)*np.gradient(s)[None,:]
            raw=weight@raw/weight.sum(axis=1)[:,None]
            raw[:,0]=0.;raw[:,-1]=1.
            assert np.all(np.diff(raw,axis=1)>0.)
            profiles[f'{name}_{i}']=raw
    return profiles
def compare(test):
    p=np.load(OUT/'ecarts-h.npy')
    for coeff in [0.,.70,1.]:
        profiles={k:v*coeff+np.linspace(0,1,v.shape[1])*(1.-coeff) for k,v in test.items()}
        m=Meshes()
        gradins.make(m,gradins.sections(),profiles)
        t=np.concatenate([v[f] for (mat,role),pieces in m.items.items() for v,f,c,uv in pieces if role=='ground'])
        h=intersect(t,p[:,:3]);d=abs(h-p[:,2])
        print('poids LiDAR',coeff)
        for label,valid in [('total',np.isfinite(h)),('sud',p[:,1]<75),('premier',(p[:,1]>100)&(p[:,1]<200)),('second',p[:,1]>200)]:
            v=d[valid&np.isfinite(h)]
            print(label,len(v),np.sqrt(np.mean(v*v)).round(3),np.percentile(v,[50,80,90,95,99]).round(3))
if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--test',action='store_true')
    a=args.parse_args()
    profiles=adjust()
    if a.test:compare(profiles)
    np.savez_compressed(OUT/'marches.npz',**profiles)

