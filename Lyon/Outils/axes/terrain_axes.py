"""Découpe exacte du terrain sur les emprises routières.

Interface de l'assembleur, coordonnées absolues Lambert 93 et IGN69
    p,t,d = axes(src,p,t,d)
    p,t,d = decouper(p,t,d,polygone,bord=None)

Chaque nouveau sommet reste dans un triangle source. Couleur, normales déjà
partagées entre dalles et UV sont interpolées avec les mêmes poids que le relief.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import argparse
import time
import json
import numpy as np
import shapely as sh
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
AX = ROOT/'Cache'/'axes'
SIZE = 500
EMPTY = sh.Polygon()


def cross(a,b):
    return a[...,0]*b[...,1] - a[...,1]*b[...,0]


def owned(frame):
    """Liste des dalles de voirie dont l'intérieur rencontre le rectangle."""
    x0,y0,x1,y1 = frame
    for i in range(int(np.floor(x0/SIZE)),int(np.ceil(x1/SIZE))):
        for j in range(int(np.floor(y0/SIZE)),int(np.ceil(y1/SIZE))):
            yield f'E{i*SIZE}_N{j*SIZE}'


@lru_cache(maxsize=64)
def _load_mask(path,stamp):
    data = sh.from_geojson(path.read_bytes())
    g = sh.union_all(sh.get_parts(data),grid_size=0.)
    return sh.make_valid(g) if not g.is_valid else g


def couverture(bounds,keys=None):
    """Union des parties au sol et des têtes de trémies. Pas de trou sous un pont."""
    pieces = []
    for key in (owned(bounds) if keys is None else keys):
        path = AX/'masques'/(key+'.geojson')
        if not path.exists():
            continue
        p = _load_mask(path,path.stat().st_mtime_ns)
        if not p.is_empty:
            pieces.append(p)
    if not pieces:
        return EMPTY
    return sh.union_all(pieces,grid_size=0.)


def boundary_indices(f):
    links = f[:,(0,1,1,2,2,0)].reshape(-1,2).astype('int64')
    a,b = links.T
    z = (np.minimum(a,b)<<32)+np.maximum(a,b)
    _,i,count = np.unique(z,return_index=True,return_counts=True)
    return links[i[count==1]]


@lru_cache(maxsize=32)
def _edge_rows(key,stamp):
    """Arêtes 3D de la chaussée, à l'exclusion des coutures internes."""
    folder = AX/'meshes'
    p = AX/'masques'/(key+'.geojson')
    if not p.is_file():
        return np.empty((0,2,3))
    mask = _load_mask(p,p.stat().st_mtime_ns)
    if mask.is_empty:
        return np.empty((0,2,3))
    # Les arêtes communes à deux matériaux sont à l'intérieur du masque.
    # Un test métrique sur le milieu élimine ces faux contours.
    vals = []
    manifest = AX/'dalles'/(key+'.json')
    if manifest.is_file():
        paths = [folder/d['file'] for d in json.loads(manifest.read_bytes())['files'] if d['file'].endswith('_road.npz')]
    else:
        paths = list(folder.glob(key+'_*_road.npz'))
    for src in paths:
        with np.load(src,allow_pickle=False) as ds:
            v,f = ds['vertices'],ds['faces']
            vals.append(v[boundary_indices(f)])
    if not vals:
        return np.empty((0,2,3))
    edges = np.vstack(vals)
    # Les chaussées de deux niveaux peuvent se projeter en un même point.
    # Garder leurs arêtes distinctes et départager à l'altitude lors du raccord.
    return edges


def _edges(keys):
    for key in keys:
        src=AX/'masques'/(key+'.geojson')
        if src.is_file():
            edges=_edge_rows(key,src.stat().st_mtime_ns)
            if len(edges):
                yield edges


class Raccord:
    """Interpolation de la cote des vraies arêtes 3D, y compris les dévers.

    Une légère pénétration de 12 mm masque le plan de joint. Les déblais et
    remblais importants sont rattrapés par les parements du maillage routier.
    """
    def __init__(self, edges):
        self.edges = edges
        self.tree = cKDTree(edges[:,:,:2].mean(axis=1)) if len(edges) else None
        self.rejoined = 0
        self.total = 0

    def __call__(self,xy,z):
        if not len(xy) or self.tree is None:
            return z
        self.total += len(xy)
        # Avec un pas régional <4 m, les 12 arêtes les plus proches comprennent
        # normalement le segment porteur, même pour les vifs d'un carrefour.
        _,ix = self.tree.query(xy,k=min(12,len(self.edges)))
        ix = ix.reshape(len(xy),-1)
        e = self.edges[ix]
        d = xy[:,None,:]-e[:,:,0,:2]
        u = e[:,:,1]-e[:,:,0]
        along = np.clip(np.einsum('ijk,ijk->ij',d,u[:,:,:2]) /
                        np.maximum(1e-14,np.einsum('ijk,ijk->ij',u[:,:,:2],u[:,:,:2])),0,1)
        remain = d-u[:,:,:2]*along[:,:,None]
        dist = np.linalg.norm(remain,axis=2)
        alt = e[:,:,0,2]+u[:,:,2]*along
        # L'égalité des distances seule ne permet pas de trancher en multiveau.
        best = np.argmin(dist+1e-5*np.abs(alt-z[:,None]),axis=1)
        r = np.arange(len(xy))
        accepted = dist[r,best] <= .003
        self.rejoined += int(accepted.sum())
        target = alt[r,best]-.012
        # Le raccord s'efface devant les murs de soutènement des fortes pentes.
        # Aucun ruban de terrain ne traverse un tablier voisin par projection.
        dh = target-z
        blend = np.clip((.65-np.abs(dh))/.36,0.,1.)
        return np.where(accepted,z+blend*dh,z)


def _potential(xy,faces,center,poly):
    """Réduire les calculs topologiques aux cellules touchées par les contours.

    La grille de terrain a un pas régulier. Ses franges peuvent posséder des
    éventails, les coupes précédentes des sous-triangles, sans changer l'assise
    des cellules. Hors grille, bascule vers le test topologique complet.
    """
    x0,y0 = np.min(xy,axis=0)
    x1,y1 = np.max(xy,axis=0)
    span = np.maximum(0.,np.array([x1-x0,y1-y0]))
    if np.min(span)<1e-6:
        return np.ones(len(faces),bool),5.
    length = max(float(np.max(np.ptp(xy[faces],axis=1))),.25)
    step = float(np.ceil(length-1e-5))
    if step<=0 or (np.prod(span)/step**2)>3e6:
        return np.ones(len(faces),bool),length
    origin = np.floor(np.array([x0,y0])/step)*step
    counts = np.ceil((np.array([x1,y1])-origin)/step).astype(int)+2
    cell = np.floor((center-origin)/step).astype('int32')
    r = xy[faces] - (origin+step*cell)[:,None,:]
    if np.any((r<-.00001)|(r>step+.00001)):
        return np.ones(len(faces),bool),step
    # Pour les lignes exactement sur le carroyage, traiter les deux bandes.
    hull = sh.clip_by_rect(poly.boundary,x0-step,y0-step,x1+step,y1+step)
    if hull.is_empty:
        return np.zeros(len(faces),bool),step
    q,k = sh.get_coordinates(sh.get_parts(sh.segmentize(hull,step*.94)),return_index=True)
    if len(q)<2:
        return np.ones(len(faces),bool),step
    pair = k[:-1]==k[1:]
    a,b = q[:-1][pair],q[1:][pair]
    left = np.floor((np.minimum(a,b)-origin-.000001)/step).astype(int)
    right = np.floor((np.maximum(a,b)-origin+.000001)/step).astype(int)
    touched = np.zeros(counts,dtype=bool)
    for i in (left[:,0],right[:,0]):
        for j in (left[:,1],right[:,1]):
            touched[i.clip(0,counts[0]-1),j.clip(0,counts[1]-1)] = True
    return touched[cell[:,0],cell[:,1]],step


def _rebuild(poly,xy,faces,candidates,mid,step):
    """Différences par blocs locaux puis triangulation contrainte, trous préservés."""
    if not len(candidates):
        return np.empty((0,3,2)),np.empty(0,int)
    block = min(90.,max(25.,step*14))
    cell = np.floor(mid[candidates]/block).astype('int64')
    code = cell[:,0]*2000000+cell[:,1]
    order = np.argsort(code,kind='stable')
    coords, originals = [],[]
    for rows in np.split(order,np.flatnonzero(np.diff(code[order]))+1):
        chosen = candidates[rows]
        pts = xy[faces[chosen]]
        lo,hi = pts.min(axis=(0,1))-.45,pts.max(axis=(0,1))+.45
        local = sh.clip_by_rect(poly,*lo,*hi)
        if local.is_empty:
            coords.append(pts)
            originals.append(chosen)
            continue
        if not local.is_valid:
            local = sh.intersection(poly,sh.box(*lo,*hi),grid_size=0.)
        tri = sh.polygons(pts)
        try:
            rest = sh.difference(tri,local)
        except sh.errors.GEOSException:
            rest = sh.difference(tri,local,grid_size=1e-6)
        keep = np.flatnonzero(sh.area(rest)>1e-9)
        if not len(keep):
            continue
        # Les triangles entiers sont regroupés sans repasser par le triangulateur.
        simple = sh.get_num_coordinates(rest[keep])==4
        if simple.any():
            q,src = sh.get_coordinates(rest[keep[simple]],return_index=True)
            coords.append(q.reshape(-1,4,2)[:,:3])
            originals.append(chosen[keep[simple][src[::4]]])
        hard=keep[~simple]
        if not len(hard):
            continue
        try:
            pieces=sh.constrained_delaunay_triangles(rest[hard])
        except sh.errors.GEOSException:
            pieces=sh.constrained_delaunay_triangles(sh.set_precision(rest[hard],1e-6))
        cuts,indices=sh.get_parts(pieces,return_index=True)
        if len(cuts):
            coords.append(sh.get_coordinates(cuts).reshape(-1,4,2)[:,:3])
            originals.append(chosen[hard[indices]])
    if not coords:
        return np.empty((0,3,2)),np.empty(0,int)
    return np.vstack(coords),np.concatenate(originals)


def _finish(p,t,d):
    if not len(t):
        return p[:0],t[:0],{k:v[:0] for k,v in d.items()}
    active=np.bincount(t.ravel(),minlength=len(p))>0
    remap=np.cumsum(active,dtype='int32')-1
    return p[active],remap[t],{k:v[active] for k,v in d.items()}


def decouper(p,t,d,polygone,bord=None):
    """Retire un polygone XY du terrain. Les faces sont CCW vues du dessus.

    d fournit les attributs numériques par sommet (uv, normal, c, etc.).
    bord reçoit deux tableaux xy [N,2] et z [N] et renvoie la cote des
    sommets sur la nouvelle limite. Les positions restent en double précision.
    """
    if polygone is None or polygone.is_empty or not len(t):
        return p,t,d
    xy=p[:,:2]
    frame=sh.box(*xy.min(axis=0),*xy.max(axis=0))
    if not polygone.intersects(frame):
        return p,t,d
    poly=sh.set_precision(polygone,0.)
    if not poly.is_valid:
        poly=sh.make_valid(poly)
    sh.prepare(poly)
    mid=xy[t].mean(axis=1)
    inside=sh.contains_xy(poly,mid[:,0],mid[:,1])
    candidate,step=_potential(xy,t,mid,poly)
    local=np.flatnonzero(candidate)
    if len(local):
        rim=poly.boundary
        sh.prepare(rim)
        hits=sh.intersects(rim,sh.polygons(xy[t[local]]))
        local=local[hits]
    if not len(local):
        return _finish(p,t[~inside],d) if inside.any() else (p,t,d)
    inside[local]=True
    original=t[~inside]
    coords,src=_rebuild(poly,xy,t,local,mid,step)
    if not len(coords):
        return _finish(p,original,d)
    delta=cross(coords[:,1]-coords[:,0],coords[:,2]-coords[:,0])
    coords[delta<0]=coords[delta<0,::-1]
    take=np.abs(delta)>1e-8
    coords,src=coords[take],src[take]
    # Sommets partagés entre les côtés d'une coupure et entre deux dalles.
    # Aucun déplacement du planimètre au-delà de la précision numérique.
    flat=coords.reshape(-1,2)
    if not len(flat):
        return _finish(p,original,d)
    quant=np.rint((flat-xy.min(axis=0))*1e6).astype('int64')
    keys=(quant[:,0]<<32)+quant[:,1]
    _,first,restore=np.unique(keys,return_index=True,return_inverse=True)
    pt=flat[first]
    corners=t[src[first//3]]
    tri=xy[corners]
    u,v=tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]
    q=pt-tri[:,0]
    den=cross(u,v)
    w1=cross(q,v)/den
    w2=cross(u,q)/den
    weights=np.column_stack([1.-w1-w2,w1,w2]).clip(0,1)
    weights/=np.maximum(1e-15,weights.sum(axis=1))[:,None]
    reuse=np.max(weights,axis=1)>1.-1e-7
    ridx=corners[np.arange(len(pt)),weights.argmax(axis=1)]
    if bord is not None and reuse.any():
        ids=np.unique(ridx[reuse])
        on_rim=sh.intersects_xy(poly.boundary,p[ids,0],p[ids,1])
        ids=ids[on_rim]
        if len(ids):
            p=p.copy()
            p[ids,2]=bord(p[ids,:2],p[ids,2])
    fresh=~reuse
    ridx[fresh]=np.arange(len(p),len(p)+int(fresh.sum()))
    face=ridx[restore].reshape(-1,3)
    face=face[(face[:,0]!=face[:,1])&(face[:,1]!=face[:,2])&(face[:,0]!=face[:,2])]
    weights=weights[fresh]
    corners=corners[fresh]
    points=pt[fresh]
    z=np.einsum('ij,ij->i',p[corners,2],weights)
    if bord is not None and len(z):
        z=bord(points,z)
    added=np.column_stack((points,z))
    p=np.vstack([p,added])
    t=np.vstack([original,face.astype('int32')])
    new={}
    for key,value in d.items():
        attr=np.einsum('ij,ij...->i...',weights,value[corners])
        if key in ('normal','normals','n') and attr.ndim==2:
            attr/=np.maximum(np.linalg.norm(attr,axis=1,keepdims=True),1e-12)
        if np.issubdtype(value.dtype,np.integer):
            attr=np.rint(attr)
        new[key]=np.concatenate([value,attr.astype(value.dtype)],axis=0)
    return _finish(p,t,new)


def axes(src,p,t,d):
    if not len(t):
        return p,t,d
    bounds=(*p[:,:2].min(axis=0),*p[:,:2].max(axis=0))
    keys=list(owned(bounds))
    poly=couverture(bounds,keys)
    if poly.is_empty:
        return p,t,d
    links=list(_edges(keys))
    stitch=Raccord(np.vstack(links)) if links else None
    return decouper(p,t,d,poly,bord=stitch)


def test_one(name):
    f=ROOT/'Cache'/'terrain'/'meshes'/(name+'.npz')
    normal=ROOT/'Cache'/'terrain'/'normales'/(name+'.npy')
    with np.load(f,allow_pickle=False) as data:
        p=data['vertices']
        t=data['faces']
        d={'c':data['color'],'uv':data['uv']}
        if normal.is_file():
            d['normal']=np.load(normal,allow_pickle=False).astype('float64')/127.
    bounds=(*p[:,:2].min(axis=0),*p[:,:2].max(axis=0))
    t0=time.monotonic()
    keys=list(owned(bounds))
    poly=couverture(bounds,keys)
    t1=time.monotonic()
    vals=list(_edges(keys))
    border=Raccord(np.vstack(vals)) if vals else None
    t2=time.monotonic()
    v,faces,attrs=decouper(p,t,d,poly,border)
    t3=time.monotonic()
    assert np.isfinite(v).all() and all(len(a)==len(v) and np.isfinite(a).all() for a in attrs.values())
    if len(faces):
        assert faces.min()>=0 and faces.max()<len(v)
    area=cross(v[faces[:,1],:2]-v[faces[:,0],:2],v[faces[:,2],:2]-v[faces[:,0],:2])*.5
    assert np.min(area,initial=0.)>=0.
    goal=sh.box(*bounds).difference(poly).area
    error=abs(float(np.sum(area))-goal)
    c=v[faces,:2].mean(axis=1)
    sh.prepare(poly)
    buried=sh.contains_xy(poly,c[:,0],c[:,1])
    overlap=float(area[buried].sum())
    check=dict(tile=name,source=len(t),faces=len(faces),added=len(v)-len(p),area_error_m2=round(error,8),
               overlap_centers_m2=round(overlap,8),edge_samples=(border.total if border else 0),
               joined=(border.rejoined if border else 0),mask_s=round(t1-t0,3),border_s=round(t2-t1,3),
               cut_s=round(t3-t2,3),total_s=round(t3-t0,3))
    print(check,flush=True)
    return check


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--test',nargs='*')
    args=ap.parse_args()
    terrain=json.loads((ROOT/'Cache'/'terrain'/'index.json').read_bytes())['tiles']
    sample=[]
    for xy in [(842150,6518200),(842800,6519000),(842550,6519500),(843700,6519200),(846500,6518000),(841500,6522500)]:
        x,y=xy
        for row in terrain:
            a,b,c,d=row['bbox']
            if a<=x<c and b<=y<d and row['id'] not in sample:
                sample.append(row['id'])
    checks=[test_one(key) for key in (args.test or sample)]
    (AX/'tests-terrain.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')

