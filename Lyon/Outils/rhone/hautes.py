"""Limites d'assemblage du quai haut, en Lambert-93. Altitudes corrigées par le sol LiDAR."""
from nuage import *
from scipy.spatial import cKDTree
from functools import lru_cache

@lru_cache
def lines():
    return {f['properties']['gid']:sh.get_coordinates(shape(f['geometry']),include_z=True)-[*XY,0.]
        for f in load('fpclignerupture') if f['properties']['type']=='MUR'}
def fpc(k):return lines()[k].copy()
def cat(*arr):
    p=np.vstack(arr)
    return p[np.r_[True,np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1)>.0005]]
def approaches():
    # Deux chaînes continues de chaque côté, incluant la projection de la culée.
    return {
        'west':cat(fpc(152742)[29::-1],fpc(152887)[::-1],fpc(152059),fpc(152042)[:6:-1]),
        'east':cat(fpc(151984)[::-1],fpc(152245)[-2::-1],fpc(153449)[:-1],fpc(152566),
            fpc(152630)[::-1],fpc(152268)[30::-1]),
    }
def normals(xy):
    d=np.diff(xy[:,:2],axis=0)
    v=d/np.linalg.norm(d,axis=1)[:,None]
    n=np.vstack([v[0],v[1:]+v[:-1],v[-1]])[:,::-1]*[1.,-1.]
    return n/np.linalg.norm(n,axis=1)[:,None]
def fix(data):
    q=points()
    p=q[(q[:,3]==2)&(q[:,2]>166.)]
    del q
    kd=cKDTree(p[:,:2])
    for bank,line in data.items():
        inward=normals(line)*(1 if bank=='east' else -1)
        for i,v in enumerate(inward):
            checks=line[i,:2]+v[None,:]*np.array([1.15,1.8,2.4,3.2,4.0,5.2])[:,None]
            nearby=kd.query_ball_point(checks,.72)
            for ll in nearby:
                if len(ll)>=5:
                    line[i,2]=np.median(p[ll,2])
                    break
            else:
                raise RuntimeError(f'{bank} pas de points LiDAR à {line[i]}')
    return data
def write(data):
    features=[]
    for bank,line in data.items():
        print(bank,len(line),line[0],line[-1],sh.is_simple(sh.LineString(line)))
        slope=np.abs(np.diff(line[:,2])/np.linalg.norm(np.diff(line[:,:2],axis=0),axis=1))
        if (slope>.12).any():print('fortes pentes',line[:-1][slope>.12])
        features.append(dict(type='Feature',properties=dict(bank=bank,source='FPC rupture MUR, sol LiDAR 2023'),
            geometry=dict(type='LineString',coordinates=(line+[*XY,0.]).tolist())))
    fc=dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=features)
    (OUT/'limites-hautes.geojson').write_text(json.dumps(fc,ensure_ascii=False),encoding='utf-8')
def limits():
    data=json.loads((OUT/'limites-hautes.geojson').read_text('utf-8'))
    return {f['properties']['bank']:np.asarray(f['geometry']['coordinates'])-[*XY,0.] for f in data['features']}
if __name__=='__main__':write(fix(approaches()))
