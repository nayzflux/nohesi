"""Ajustement des profils mesurés. Conserve des points de contrôle hors ajustement."""
import json,sys
import numpy as np
from scipy.interpolate import RectBivariateSpline
from scipy.ndimage import gaussian_filter1d
from scipy.stats import binned_statistic_2d
from measure import O,L,W,world,local,DATA,CACHE,ROOT

# PCRS limitevoiriepcrs, 12024082, 12164556, 13635141 (aval)
# 12018396, 12164558, 13634939 (amont). Coordonnées locales en mètres.
SOUTH=np.array([[-.444,-10.6491],[15.9404,-10.6595],[33.6037,-10.6247],[54.4125,-10.5064],[72.7413,-10.6201],[91.0747,-10.6386],[108.404,-10.6222],[128.7871,-10.6471],[147.0771,-10.6536],[169.6093,-10.6572],[187.3873,-10.6681],[205.1929,-10.6705],[217.2595,-10.9105]])
NORTH=np.array([[-12.3508,8.2064],[.585,8.2031],[15.477,9.7277],[16.7002,9.8557],[16.9061,10.0471],[16.9927,10.2779],[22.6662,10.2314],[34.4434,10.2933],[54.1644,10.2989],[72.807,10.2963],[90.8753,10.2888],[128.3398,10.2722],[147.8195,10.2499],[169.4171,10.2667],[188.3695,10.25],[205.0913,10.2437],[217.7006,10.4286]])

def curb(s,side):
    a=SOUTH if side<0 else NORTH
    return np.interp(s,a[:,0],a[:,1])

def lift(s,t,z):
    x,y,z=np.broadcast_arrays(s,t,z)
    return np.concatenate([world(x,y),z[...,None]],axis=-1)

PROFILE=ROOT/'Outils/pont/section_mesuree.json'
def fit():
    raw=np.load(CACHE/'lidar.npy').astype(float)
    s,t,z,i,k=raw.T
    valid=(z>170.75)&(z<172.65)&(s>-5)&(s<L+5)
    holdout=np.arange(len(s))%7==3
    data={}
    for side in (-1,0,1):
        if side==0:
            use=(t>curb(s,-1)+.23)&(t<curb(s,1)-.23)
            tt=t
            t_edges=np.arange(-10.5,10.51,.5)
        else:
            use=(t*side>curb(s,side)*side+.12)&(t*side<14.72)
            tt=(t*side-12.5)
            t_edges=np.arange(-4.5,2.51,.5)
        s_edges=np.arange(-5,212,1.)
        sel=valid&use&~holdout
        obs=binned_statistic_2d(s[sel],tt[sel],z[sel],statistic='median',bins=[s_edges,t_edges]).statistic
        xs=(s_edges[1:]+s_edges[:-1])/2
        xt=(t_edges[1:]+t_edges[:-1])/2
        # Le profil en travers a deux pentes de chaussée et deux trottoirs surélevés.
        if side==0:
            trend=-np.abs(xt)*.011
        else:
            trend=.017*xt
        base=np.nanmedian(obs-trend[None,:],axis=1)
        for rep in range(3):
            residual=obs-(base[:,None]+trend[None,:])
            ok=np.isfinite(residual)&(np.abs(residual)<.11)
            residual[~ok]=np.nan
            bias=np.nanmedian(residual,axis=1)
            base+=np.nan_to_num(bias,nan=0.)
        obs=obs-(base[:,None]+trend[None,:])
        obs[np.abs(obs)>.085]=np.nan
        # Interpolation robuste des trous sous les véhicules. Les bords de chaussée
        # sont extrapolés jusqu'au seul relevé PCRS, jamais de l'autre côté d'une bordure.
        sm=gaussian_filter1d(np.nan_to_num(obs),3.,axis=0)
        wt=gaussian_filter1d(np.isfinite(obs)*1.,3.,axis=0)
        diff=sm/np.maximum(wt,.02)
        for j in range(len(xs)):
            good=wt[j]>.09
            diff[j]=np.interp(xt,xt[good],diff[j,good])
        diff=gaussian_filter1d(diff,1.3,axis=1)
        values=gaussian_filter1d(base,2.3)[:,None]+trend[None,:]+diff
        coords=xt if not side else (xt+12.5)*side
        if side<0:
            coords=coords[::-1]
            values=values[:,::-1]
        tag='amont' if side>0 else 'aval' if side<0 else 'chaussee'
        subset=(xs> -3)&(xs<L+3)&(np.arange(len(xs))%2==0)
        data[tag]=dict(s=xs[subset].round(4).tolist(),t=coords.round(4).tolist(),z=values[subset].round(4).tolist())
    PROFILE.write_text(json.dumps(data,separators=(',',':'))+'\n',encoding='utf-8')
    model=Surface()
    report={}
    for side in (-1,0,1):
        if side==0:
            use=(t>curb(s,-1)+.23)&(t<curb(s,1)-.23)
        else:
            use=(t*side>curb(s,side)*side+.12)&(t*side<14.72)
        sel=valid&use&holdout&(s>0)&(s<L)
        err=z[sel]-model.height(s[sel],t[sel],side)
        quant=np.percentile(np.abs(err),[50,90,95,98,99])
        report[str(side)]={'n':len(err),'p50_p90_p95_p98_p99_m':quant.round(4).tolist(),'median_m':round(float(np.median(err)),4)}
        print(side,report[str(side)])
    (CACHE/'erreurs_mesure.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

class Surface:
    def __init__(self):
        raw=json.loads(PROFILE.read_bytes())
        self.tables={}
        for side,tag in [(-1,'aval'),(0,'chaussee'),(1,'amont')]:
            a=raw[tag]
            self.tables[side]=RectBivariateSpline(a['s'],a['t'],a['z'])
    def height(self,s,t,side=0):
        s,t=np.broadcast_arrays(s,t)
        table=self.tables[side]
        low,high=table.get_knots()[1][[0,-1]]
        safe=np.clip(t,low,high)
        return table.ev(s,safe)+(t-safe)*table.ev(s,safe,dy=1)
    def world(self,s,t,side=0,offset=0):
        return lift(s,t,self.height(s,t,side)+offset)
    def seams(self):
        data={}
        for s,tag in [(0,'ouest'),(L,'est')]:
            c0=curb(s,-1); c1=curb(s,1)
            edges=[self.world(s,[-W/2,-14,-13,-12,-11,c0],-1),
                   self.world(s,[c0,*np.arange(-10.,8.1),c1]),
                   self.world(s,[c1,11,12,13,14,W/2],1)]
            data[tag]=np.concatenate(edges,axis=0).round(5).tolist()
        (CACHE/'raccords.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
        for side,name in [(1,'route_inverse'),(-1,'route')]:
            s=np.linspace(0,L,207)[::(-1 if side==1 else 1)]
            # Intégrale d'une transition cubique sur les douze mètres de part
            # et d'autre des débuts de déport. Tangente et courbure continues.
            def transition(x,w=12.):
                u=np.clip((x+w)/(2.*w),0.,1.)
                return np.where(x>=w,x,2.*w*u**3*(1.-.5*u))
            d=(transition(s-67.)-transition(s-137.))/70.
            t=(1.87 if side==1 else -7.20) + 2.63*d
            route=self.world(s,t).round(5)
            (CACHE/f'{name}.json').write_text(json.dumps(route.tolist()),encoding='utf-8')
            print(name,route[[0,-1]])

if __name__=='__main__':
    if '--fit' in sys.argv:fit()
    Surface().seams()

