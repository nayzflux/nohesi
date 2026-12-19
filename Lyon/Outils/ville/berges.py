"""Découpe le terrain nu au nu des murs, à partir des ouvrages réellement construits.
Les sommets et les UV situés hors de la découpe sont conservés sans remise en grille.
"""
from functools import lru_cache
import json
import numpy as np
import shapely as sh
from shapely.geometry import shape
from repere import ROOT,unit
R=ROOT/'Cache/rhone'

def surfaces(p,t):
    # Polygones par arêtes n'appartenant qu'à une face.
    edges=np.vstack([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]])
    edges,n=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    b=p[edges[n==1],:2]
    faces=sh.get_parts(sh.polygonize(sh.linestrings(b)))
    return sh.union_all(faces)
@lru_cache(None)
def limites():
    return [np.asarray(f['geometry']['coordinates'],dtype='f8') for f in json.loads((R/'limites-hautes.geojson').read_text(encoding='utf-8-sig'))['features']]
@lru_cache(None)
def fond():
    with np.load(R/'meshes/water_decor.npz',allow_pickle=False) as a:
        surface=surfaces(a['vertices'],a['faces'])
    assert 400000<surface.area<445000
    reconstitue=sh.union_all([shape(f['geometry']) for f in json.loads((R/'masque.geojson').read_text(encoding='utf-8-sig'))['features']])
    # La surface d'eau dépasse de 1,70 m sous le quai. Ne pas couper dans cette marge.
    # Les péniches et tabliers restent des objets indépendants, pas des morceaux de sol.
    g=sh.union_all([reconstitue,sh.buffer(surface,-1.70,join_style='mitre',mitre_limit=1.30)])
    # Zone reconstruite : pas de relief de terrain au-delà du nu des parements.
    w,e=limites()
    centre=sh.Polygon(np.vstack([w[:,:2],e[::-1,:2]]))
    assert centre.is_valid
    g=sh.union_all([g,centre])
    g=sh.simplify(sh.make_valid(g),.001,preserve_topology=True)
    sh.prepare(g)
    return g
def calculer_bords(xy,h):
    z=h.copy()
    for line in limites():
        courbe=sh.LineString(line[:,:2])
        band=sh.buffer(courbe,.035)
        use=sh.intersects_xy(band,xy[:,0],xy[:,1])
        if use.any():
            d=sh.line_locate_point(courbe,sh.points(xy[use]))
            ref=np.r_[0,np.cumsum(np.linalg.norm(np.diff(line[:,:2],axis=0),axis=1))]
            cap=np.interp(d,ref,line[:,2])
            z[use]=np.minimum(cap-.035,z[use])
    return z
def decoupe(p,t,d,g=None,calage=calculer_bords):
    """Soustraction géométrique des triangles sans projeter de triangle à travers le mur."""
    if g is None:g=fond()
    box=sh.box(*p[:,:2].min(0),*p[:,:2].max(0))
    if not sh.intersects(g,box):return p,t,d
    g=sh.intersection(g,sh.buffer(box,1.))
    sh.prepare(g)
    # Repérer les triangles de bord y compris si aucun de leurs sommets n'est dans le masque.
    # Un tampon de largeur diagonale limite les opérations booléennes à quelques bandes.
    xy=p[t,:2]
    centre=xy.mean(axis=1)
    diag=np.sqrt(np.max(np.sum((xy-centre[:,None])**2,axis=2)))
    bande=sh.buffer(sh.boundary(g),diag+.02)
    sh.prepare(bande)
    candidats=np.flatnonzero(sh.intersects_xy(bande,*centre.T))
    interne=sh.contains_xy(g,*centre.T)
    if not len(candidats):return p,t[~interne],d
    polys=sh.polygons(xy[candidats])
    croise=sh.intersects(sh.boundary(g),polys)
    ix=candidats[croise]
    if not len(ix):return p,t[~interne],d
    interne[ix]=True
    restants=t[~interne]
    parts=sh.difference(polys[croise],g)
    tris,src=sh.get_parts(sh.constrained_delaunay_triangles(parts),return_index=True)
    good=sh.area(tris)>1.e-10
    q=sh.get_coordinates(tris[good]).reshape(-1,4,2)[:,:3].copy()
    if not len(q):return p,restants,d
    original=t[ix[src[good]]]
    signed=(q[:,1,0]-q[:,0,0])*(q[:,2,1]-q[:,0,1])-(q[:,1,1]-q[:,0,1])*(q[:,2,0]-q[:,0,0])
    q[signed<0]=q[signed<0,::-1]
    frame=p[original,:2]
    axes=frame[:,1:]-frame[:,:1]
    coord=(q-frame[:,:1])@np.linalg.inv(axes)
    w=np.concatenate([1.-coord.sum(2,keepdims=True),coord],axis=2)
    assert w.min()>-.001 and w.max()<1.001,(w.min(),w.max())
    new=(w@p[original]).reshape(-1,3)
    new[:,:2]=q.reshape(-1,2)
    if calage is not None:new[:,2]=calage(new[:,:2],new[:,2])
    s=len(p)
    newdata={}
    for k,v in d.items():
        dest=(w@v[original].astype('f8')).reshape(-1,v.shape[1])
        if k=='normal':dest=unit(dest)
        if v.dtype.kind=='u':dest=np.clip(np.rint(dest),0,255)
        newdata[k]=np.concatenate([v,dest.astype(v.dtype)])
    p=np.vstack([p,new])
    t=np.vstack([restants,(np.arange(len(new),dtype='i4')+s).reshape(-1,3)])
    # Les points devenus inutilisés ne doivent ni fausser les boîtes ni gonfler les buffers.
    keep,indices=np.unique(t.reshape(-1),return_inverse=True)
    return p[keep],indices.reshape(-1,3).astype('i4'),{k:v[keep] for k,v in newdata.items()}

def diagnostic(nom):
    from repere import GAME,readmesh,enu
    from assembler import ecrire,lire
    geo=sh.LineString(limites()[0][:,:2])
    n_values=np.arange(6519189.,6519460.,.20)
    e_values=np.array([sh.intersection(geo,sh.LineString([(842550,y),(842990,y)])).x for y in n_values])
    x=e_values[:,None]+np.arange(.32,1.52,.04)[None,:]
    pts=np.column_stack([x.ravel(),np.broadcast_to(n_values[:,None],x.shape).ravel()])
    h=np.full(len(pts),np.nan)
    points=sh.points(pts)
    for row in lire(GAME/'terrain.json')['lots']:
        if row['b'][0]>-120 or row['b'][3]<-220 or row['b'][1]>-180 or row['b'][4]<-465:continue
        v,t,_=readmesh(GAME/row['f']);p=enu(v['pos'])
        xy=p[t,:2]
        keep=(xy[:,:,0].min(1)<842885)&(xy[:,:,0].max(1)>842780)&(xy[:,:,1].min(1)<6519462)&(xy[:,:,1].max(1)>6519185)
        tri=t[keep]
        shape=sh.polygons(p[tri,:2])
        pi,ti=sh.STRtree(shape).query(points,predicate='intersects')
        if not len(pi):continue
        frame=p[tri[ti]]
        A=frame[:,1:,:2]-frame[:,:1,:2]
        c=np.einsum('ij,ijk->ik',pts[pi]-frame[:,0,:2],np.linalg.inv(A))
        h[pi]=frame[:,0,2]+np.sum(c*(frame[:,1:,2]-frame[:,:1,2]),axis=1)
    relatif=h-(162.301+.00003072*(pts[:,1]-6519000))
    rapport={'rive':'quai Jules-Courmont','nord':[6519189,6519460],'distance_depuis_parement_m':[.32,1.52],
             'points':len(pts),'couverts_par_terrain':int(np.sum(np.isfinite(h))),
             'au_dessus_eau':int((relatif>.02).sum()),'max_m':round(float(np.max(np.nan_to_num(relatif,nan=0.))),3)}
    print(rapport)
    ecrire(ROOT/'Cache/ville'/('courmont-'+nom+'.json'),rapport)

if __name__=='__main__':
    import sys
    diagnostic(sys.argv[1] if len(sys.argv)>1 else 'controle')
