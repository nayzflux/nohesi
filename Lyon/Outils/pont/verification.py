"""Contrôle des trajets et des deux raccords sur les triangles réellement exportés."""
from pathlib import Path
import numpy as np
from level import ROOT,CACHE,local,curb,L,W
from structure import soffit
import json

MESHES=CACHE/'meshes'

def routes():
    # Intersection verticale directe avec les triangles de la chaussée.
    data=np.load(MESHES/'guillotiere_asphalt_road.npz')
    tr=data['vertices'][data['faces']]
    lower=tr[:,:,:2].min(axis=1)-.00002
    upper=tr[:,:,:2].max(axis=1)+.00002
    result={}
    for key in ['route','route_inverse']:
        route=np.array(json.loads((CACHE/(key+'.json')).read_bytes()))
        s,t=local(*route.T[:2])
        margin=np.minimum(t-curb(s,-1),curb(s,1)-t)
        errors=[]
        for x,y,z in route:
            point=np.array([x,y])
            use=((lower<=point)&(point<=upper)).all(axis=1)
            candidates=tr[use]
            a,b,c=candidates.transpose(1,0,2)
            mat=np.stack([b[:,:2]-a[:,:2],c[:,:2]-a[:,:2]],axis=2)
            ab=np.linalg.solve(mat,(point-a[:,:2])[:,:,None])[:,:,0]
            barycentric=np.column_stack([1.-ab.sum(axis=1),ab])
            # Tolérance du dernier chiffre sur des positions arrondies à 1e-5 m.
            ok=(barycentric>-.0002).all(axis=1)
            if not ok.any():raise RuntimeError(('Trajet hors tablier',x,y,z))
            ht=(candidates[ok,:,2]*barycentric[ok]).sum(axis=1)
            errors.append(abs(np.median(ht)-z))
        dp=np.diff(route,axis=0)
        slope=np.abs(dp[:,2])/np.linalg.norm(dp[:,:2],axis=1)
        heading=np.unwrap(np.arctan2(dp[:,1],dp[:,0]))
        length=np.linalg.norm(dp[:,:2],axis=1)
        curvature=np.abs(np.diff(heading))/(.5*(length[1:]+length[:-1]))
        result[key]=dict(points=len(route),ecart_z_max_m=round(float(max(errors)),5),
                         rayon_horizontal_min_m=round(float(1./curvature.max()),2),
                         marge_bordure_m=round(float(margin.min()),3),
                         pente_max_pct=round(float(slope.max()*100),3))
    return result

def ends():
    root=ROOT/'Cache/voirie/meshes'
    if not (root/'chaussees.npz').exists() or not (root/'trottoirs.npz').exists():return None
    def edge(paths,x,band):
        ring=[]
        for path in paths:
            p=np.load(path)['vertices']
            s,t=local(*p.T[:2])
            sel=(abs(s-x)<.0025)&(t>band[0]-.01)&(t<band[1]+.01)
            ring.extend(np.stack([s[sel]-x,t[sel],p[sel,2]],axis=1).tolist())
        q=np.array(sorted(ring,key=lambda v:v[1]))
        return q
    result={}
    for x,end in [(0,'ouest'),(L,'est')]:
        for name,tag,lo,hi,label in [('chaussees','road',curb(x,-1),curb(x,1),'chaussee'),
                                    ('trottoirs','ground',-W/2,curb(x,-1),'aval'),
                                    ('trottoirs','ground',curb(x,1),W/2,'amont')]:
            our=edge(list(MESHES.glob('*_'+tag+'.npz')),x,(lo,hi))
            band=(lo if label!='aval' else -17.,hi if label!='amont' else 17.)
            other=edge([root/f'{name}.npz'],x,band)
            if not len(other):raise RuntimeError(('Raccord absent',end,label))
            g=np.linspace(lo,hi,1000)
            dz=np.interp(g,*our.T[1:])-np.interp(g,*other.T[1:])
            ds=np.interp(g,other[:,1],other[:,0])
            result[end+'_'+label]=dict(ecart_z_max_m=round(float(abs(dz).max()),6),
                    ecart_axe_max_m=round(float(abs(ds).max()),6),
                    couverture_laterale_manquante_m=round(float(max(0,other[0,1]-lo,hi-other[-1,1])),6))
    return result

def girders():
    if not (CACHE/'lidar.npy').exists():return None
    s,t,z,_,_=np.load(CACHE/'lidar.npy').astype(float).T
    # Retours proches des semelles uniquement. Le contrôle réutilise des points
    # de l'ajustement et exclut ceux éloignés de plus de quinze centimètres.
    edge=(abs(t+.13)>14.33)&(abs(t+.13)<14.99)&(z<170)&(z>167.8)&(s>0)&(s<L)
    diff=z[edge]-soffit(s[edge])
    valid=abs(diff)<.15
    return dict(n=int(valid.sum()),ecart_abs_p50_p95_m=np.round(np.percentile(abs(diff[valid]),[50,95]),4).tolist())

def review():
    report=dict(routes=routes(),raccords=ends(),poutres=girders())
    path=CACHE/'erreurs_mesure.json'
    if path.exists():report['lidar_reserve']=json.loads(path.read_bytes())
    return report

if __name__=='__main__':print(json.dumps(review(),indent=2))

