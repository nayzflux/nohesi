"""Reprojection Lambert 93 et contrôles des enveloppes de Fourvière."""
from sources import *
import re
O=np.array([841600.,6519600.,0.])
ids={'B':(385001183,'69385AL145','E841500_N6519500','16_BASILIQUE_FOURVIERE'),'T':(385001319,'69385AD29','E841500_N6519750','63_TOUR_METALLIQUE')}
def forme(k):
    n,_,d,_=ids[k]
    return next(f for f in read_json(ROOT/'Cache/bati/empreintes'/(d+'.geojson'))['features'] if f['id']==n)
def surs(k,special=False):
    n,id_,tile,name=ids[k]
    cache=C/(name+('_special' if special else '')+'.json')
    if not cache.exists():
        doc=(D/(name+'.gml') if special else ROOT/'Donnees/bati/LYON_5EME_BATI_2018.gml').read_text('utf-8')
        b=doc.split('<bldg:Building gml:id="'+(name if special else id_)+'">')[1].split('</bldg:Building>')[0]
        gm={}
        for cat in ('Roof','Wall','Ground'):
            series=[]
            for surface in re.findall(r'<bldg:'+cat+r'Surface.*?</bldg:'+cat+r'Surface>',b,re.DOTALL):
                for part in re.findall(r'<gml:Polygon.*?</gml:Polygon>',surface,re.DOTALL):
                    rings=[]
                    for seq in re.findall(r'<gml:posList.*?>(.*?)</gml:posList>',part,re.DOTALL):
                        xyz=np.fromstring(seq,sep=' ').reshape(-1,3)
                        xyz[:,:2]=np.column_stack(tr.transform(*xyz[:,:2].T))
                        rings.append(np.round(xyz[:-1]-O,6).tolist())
                    if rings:series.append(rings)
            gm[cat]=series
        write_json(cache,gm)
    return {cat:[[np.array(ring) for ring in p]for p in polys] for cat,polys in read_json(cache).items()}
def nuages():
    import laspy
    b=C/'points.npy'
    if not b.exists():
        cloud=[]
        with laspy.open(D/(TILES+'.laz'),laz_backend=laspy.LazBackend.Lazrs) as f:
            for pts in f.chunk_iterator(600000):
                x,y=np.asarray(pts.x),np.asarray(pts.y)
                ix=(x>1841640)&(x<1841850)&(y<5175465)&(y>5175050)
                if not ix.any():continue
                e,n=tr.transform(x[ix],y[ix])
                cloud.append(np.column_stack([e-O[0],n-O[1],np.asarray(pts.z)[ix],np.asarray(pts.classification)[ix],np.asarray(pts.point_source_id)[ix]]))
        v=np.vstack(cloud)
        print('Étendue locale',v.shape,v.min(0),v.max(0))
        np.save(b,v)
    return np.load(b,mmap_mode='r')
def subset(k='B',extra=0):
    v=nuages()
    x,y,z,c,s=v.T
    i,j=(0,160) if k=='B' else (257,366)
    return v[(x>-20-extra)&(x<120+extra)&(y>i-extra)&(y<j+extra)]
def resume(k='B'):
    v=subset(k)
    x,y,z,c,s=v.T
    print(k,v.shape,v[np.argmax(z)],np.unique(c,return_counts=True),np.unique(s,return_counts=True))
    for special in (False,True):
        if special and not (D/(ids[k][3]+'.gml')).exists():continue
        for cat,items in surs(k,special).items():
            if items:
                p=np.vstack([q[0] for q in items])
                print('spécial' if special else 'bâti',cat,len(items),p.min(0).round(2),p.max(0).round(2))
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components
    for h in ([328,322] if k=='B' else [335]):
        a=v[(z>h)]
        tree=cKDTree(a[:,:2]);graph=tree.sparse_distance_matrix(tree,.4,output_type='coo_matrix')
        _,labels=connected_components(graph,directed=False)
        for l in np.flatnonzero(np.bincount(labels)>15):
            b=a[labels==l,:3];mid=np.mean([b.min(0),b.max(0)],axis=0)
            print(h,len(b),b.min(0).round(2),b.max(0).round(2),mid[:2].round(2))
if __name__=='__main__':
    for k in ids:resume(k)
