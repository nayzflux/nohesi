"""Comparaison exhaustive aux points laser du sol, par cellules de cinq mètres."""
from altitude import intersect, files, ROOT, OUT, relevant, XY, geometry, body, np, sh, json

def compare():
    def mask(path):
        fc=json.loads(path.read_text('utf-8-sig'))
        return sh.union_all([geometry(f) for f in fc['features']])
    target=mask(OUT/'masque.geojson').difference(body())
    target=target.difference(mask(ROOT/'Cache/pont/masque.geojson').buffer(1.)).buffer(-.2)
    sh.prepare(target)
    floor=np.concatenate([v[f] for name,v,f,role,mat,col in files(OUT/'meshes') if role=='ground'])
    valid=[]
    for tile in relevant():
        a=np.load(OUT/f'{tile}.npy',allow_pickle=False,mmap_mode='r')
        for start in range(0,len(a),250000):
            x,y,z,c=q=a[start:start+250000].T
            k=(c==2)&(z>163.05)&(z<172.)&(x>-355)&(x<74)&(y>-120)&(y<478)
            p=q[:3,k].T
            p=p[sh.contains_xy(target,*p[:,:2].T)]
            if not len(p):continue
            h=intersect(floor,p)
            valid.append(np.c_[p[:,:2],h-p[:,2]])
        del a
        print(tile,sum(map(len,valid)),flush=True)
    data=np.concatenate(valid)
    def stats(x):
        z=x[np.isfinite(x)]
        ret={'impacts':len(x),'sur_sol':len(z)}
        if not len(z):return ret
        ret.update(mediane_signee_m=round(float(np.median(z)),4),
                   plus_de_50cm=int(np.count_nonzero(np.abs(z)>.5)))
        ret.update({f'p{q}_abs_m':round(float(v),4) for q,v in
            zip([50,90,95,99],np.percentile(np.abs(z),[50,90,95,99]))})
        return ret
    report={'tous':stats(data[:,2]),'rive_droite':stats(data[data[:,0]<-130,2]),
            'rive_gauche':stats(data[data[:,0]>=-130,2])}
    ij=np.floor(data[:,:2]/5).astype('i4')
    order=np.lexsort(ij.T)
    breaks=np.flatnonzero(np.any(np.diff(ij[order],axis=0),axis=1))+1
    features=[]
    for group in np.split(order,breaks):
        x,y=XY+5*ij[group[0]]
        ring=[[x,y],[x+5,y],[x+5,y+5],[x,y+5],[x,y]]
        prop=stats(data[group,2])
        features.append(dict(type='Feature',geometry=dict(type='Polygon',coordinates=[ring]),properties=prop))
    fc=dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=features)
    report['cellules_5m']=len(features)
    report['cellules_100_impacts_comparables']=sum(f['properties']['sur_sol']>=100 for f in features)
    report['cellules_100_impacts_mediane_sup_25cm']=sum(
        f['properties']['sur_sol']>=100 and f['properties']['p50_abs_m']>.25 for f in features)
    (OUT/'comparaison-zones.geojson').write_text(json.dumps(fc,ensure_ascii=False),encoding='utf-8')
    (OUT/'comparaison-complete.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(report)
if __name__=='__main__':compare()
