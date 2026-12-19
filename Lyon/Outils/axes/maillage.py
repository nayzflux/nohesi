"""Surfaces des voies. Calcul métrique local, écriture EPSG:2154 et IGN69."""
from __future__ import annotations
from pathlib import Path
from collections import defaultdict
import json
import numpy as np
import shapely as sh
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / 'Cache' / 'axes'
O = np.array([843000., 6519000.])
O3 = np.array([*O, 0.])
TILE = 500
EPS = .001
POLY = sh.Polygon()


def det(a, b):
    return a[..., 0]*b[..., 1] - a[..., 1]*b[..., 0]


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-14)


def left(a):
    return np.stack([-a[..., 1], a[..., 0]], axis=-1)


def smooth(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def shifted(g, o=O):
    return sh.transform(g, lambda xy: xy + o)


def json_out(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    t = path.with_suffix(path.suffix + '.tmp')
    t.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(',', ':')), encoding='utf-8')
    t.replace(path)


def geom_in(path):
    if not path.is_file():
        return POLY
    return clean(shifted(sh.from_geojson(path.read_bytes()), -O))


def polygons(g):
    """Enlève les arêtes isolées de géométries mixtes."""
    if g is None or g.is_empty:
        return
    if g.geom_type == 'Polygon':
        yield g
    else:
        for p in getattr(g, 'geoms', ()):
            yield from polygons(p)


def clean(g):
    if g is None or g.is_empty or g.area < 1e-7:
        return POLY
    if not g.is_valid:
        g = sh.make_valid(g)
    if g.geom_type not in ('Polygon', 'MultiPolygon'):
        g = sh.union_all(list(polygons(g)), grid_size=EPS)
    return sh.set_precision(g, EPS)


def union(gs):
    gs = np.asarray(list(gs), dtype=object)
    if not len(gs):
        return POLY
    # N'arrondir qu'une fois. L'arrondi à chaque nœud de l'union GEOS varie
    # légèrement avec le contenu du halo et crée un écart entre deux dalles.
    try:
        g = sh.union_all(gs, grid_size=0.)
    except sh.errors.GEOSException:
        g = sh.union_all(sh.make_valid(gs),grid_size=EPS)
    return clean(g)


def unique_xy(flat, tol=1e-6):
    # Le tri évite les collisions à 10⁻⁶ m jusque dans les 35 km de l'agglomération.
    n = np.rint(flat/tol).astype('int64')
    k = np.lexsort((n[:, 1], n[:, 0]))
    sel = np.r_[True, (np.diff(n[k], axis=0) != 0).any(axis=1)]
    inv = np.empty(len(k), dtype='int32')
    inv[k] = np.cumsum(sel) - 1
    return flat[k[sel]], inv


def split_large(p, f, step):
    """Bissections conformes. Une arête est soit découpée dans les deux faces,
    soit laissée intacte dans les deux. Les frontières sont déjà segmentées."""
    accepted = []
    for _ in range(10):
        if not len(f):
            break
        a, b = f, f[:, [1, 2, 0]]
        flag = ((p[b]-p[a])**2).sum(axis=2) > (step + .0002)**2
        n = flag.sum(axis=1)
        accepted.append(f[n == 0])
        if n.max() == 0:
            f = np.empty((0,3), dtype='int32')
            break
        # hash unique des deux indices 32 bits
        i = a[flag].astype('int64')
        j = b[flag].astype('int64')
        h, ix = np.unique((np.minimum(i, j) << 32) + np.maximum(i, j), return_inverse=True)
        mid = np.zeros_like(f)
        mid[flag] = len(p) + ix
        p = np.vstack([p, .5*(p[h >> 32] + p[h & 0xffffffff])])
        todo = []
        # 1 arête AB coupée, ou 2 arêtes AB et BC coupées, ou les 3.
        for m in (1, 2, 3):
            r = np.where(n == m)[0]
            if not len(r):
                continue
            k = (flag[r].argmax(axis=1) if m == 1 else
                 (flag[r].argmin(axis=1)+1) % 3 if m == 2 else np.zeros(len(r), int))
            rr = (r[:, None], (k[:, None] + np.arange(3)) % 3)
            x, y, z = f[rr].T
            u, v, w = mid[rr].T
            if m == 1:
                parts = [(x,u,z), (u,y,z)]
            elif m == 2:
                # diagonale la plus courte du quadrilatère XUVZ
                d1 = ((p[u]-p[z])**2).sum(axis=1)
                d2 = ((p[x]-p[v])**2).sum(axis=1)
                sel = d1 < d2
                parts = [(u,y,v), (x,u,np.where(sel,z,v)), (np.where(sel,u,x),v,z)]
            else:
                parts = [(x,u,w), (u,y,v), (w,v,z), (u,v,w)]
            todo.extend(np.stack(tri,axis=-1) for tri in parts)
        f = np.vstack(todo)
    if len(f):
        raise ArithmeticError('Bissections non convergentes')
    return p, np.vstack(accepted)


def boundary(f):
    edges = f[:, (0,1,1,2,2,0)].reshape(-1, 2)
    a, b = edges.T.astype('int64')
    h = (np.minimum(a,b) << 32) + np.maximum(a,b)
    key, i, counts = np.unique(h, return_index=True, return_counts=True)
    if counts.max(initial=0) > 2:
        raise ArithmeticError('Triangle à plus de trois voisins')
    return edges[i[counts == 1]]


def triangulate(g, step):
    """CDT dans les limites exactes des chaussées, y compris les îlots."""
    if not g.area:
        return None
    # Le retour au double après les booléens métriques évite l'arrondi des
    # sommets internes de la triangulation contrainte.
    g = sh.set_precision(g, 0.)
    dense = sh.segmentize(g, max_segment_length=step-.001)
    try:
        tri = sh.constrained_delaunay_triangles(dense)
    except sh.errors.GEOSException:
        tri = sh.constrained_delaunay_triangles(sh.set_precision(dense,.000002))
    if tri.is_empty:
        return None
    xyz = sh.get_coordinates(tri).reshape(-1,4,2)[:, :3]
    xy, ix = unique_xy(xyz.reshape(-1, 2))
    f = ix.reshape(-1,3)
    p = xy[f]
    area = det(p[:,1]-p[:,0], p[:,2]-p[:,0])
    f[area < 0] = f[area < 0, ::-1]
    f = f[np.abs(area)>1e-8]
    if not len(f):
        return None
    xy, f = split_large(xy, f, step)
    return xy, f, boundary(f)


def rectangles(a, b, widths):
    """Rectangles ou trapèzes autour de lignes, bouts sans débord."""
    n = left(unit(b-a))
    w = np.asarray(widths)
    if w.ndim == 2:
        u, v = n*w[:,0,None], n*w[:,1,None]
    else:
        u = v = n*w[...,None]
    return sh.polygons(np.stack([a-u, b-v, b+v, a+u], axis=1))


def drape(xyz, f, marks, offset=.015):
    """Les triangles de peinture sont limités à leurs triangles d'appui.
    Leur plan est exactement celui de la chaussée sous-jacente + offset."""
    if marks is None or marks.is_empty:
        return None
    face = sh.set_precision(sh.polygons(xyz[f,:2]), 0.)
    # Conserver les polygones de marquage séparés pour accélérer la requête.
    polys = sh.get_parts(sh.set_precision(marks, 0.))
    i, j = sh.STRtree(face).query(polys, predicate='intersects')
    if not len(i):
        return None
    obj = sh.intersection(polys[i], face[j])
    ok = sh.area(obj) > 1e-7
    if not ok.any():
        return None
    try:
        small = sh.constrained_delaunay_triangles(obj[ok])
    except sh.errors.GEOSException:
        small = sh.constrained_delaunay_triangles(sh.set_precision(obj[ok],.000003))
    tri, orig = sh.get_parts(small, return_index=True)
    v = sh.get_coordinates(tri).reshape(-1,4,2)[:, :3]
    basis = xyz[f[j[ok][orig]]]
    q = np.cross(basis[:,1]-basis[:,0], basis[:,2]-basis[:,0])
    d = (v - basis[:,0:1,:2]) * q[:,None,:2]
    h = basis[:,0:1,2] - d.sum(axis=2)/q[:,2,None] + offset
    sign = det(v[:,1]-v[:,0], v[:,2]-v[:,0])
    keep = (np.abs(sign) > 1e-7)
    sign, v, h = sign[keep], v[keep], h[keep]
    p = np.concatenate([v, h[...,None]], axis=2)
    p[sign < 0] = p[sign < 0, ::-1]
    if len(p):
        return p.reshape(-1,3), np.arange(p.size//3, dtype='int32').reshape(-1,3)
    return None


def normals(p, f):
    raw = np.cross(p[f[:,1]]-p[f[:,0]], p[f[:,2]]-p[f[:,0]])
    n = np.zeros_like(p)
    for i in range(3):
        np.add.at(n, f[:,i], raw)
    return unit(n)


class Meshes:
    """Réunion des lots avec matériaux et rôles, sans mélange des repères."""
    def __init__(self):
        self.by_material = defaultdict(list)

    def put(self, material, role, p, f, color, uv=None, normal=None):
        p, f = np.asarray(p, np.float64), np.asarray(f, np.int32)
        if not len(f):
            return
        assert p.ndim == 2 and p.shape[1] == f.shape[1] == 3
        assert np.isfinite(p).all() and f.min() >= 0 and f.max() < len(p)
        color = np.broadcast_to(np.asarray(color, dtype=np.uint8), p.shape)
        if uv is not None:
            uv = np.asarray(uv, np.float32)
            assert uv.shape == (len(p),2) and np.isfinite(uv).all()
        if normal is not None:
            normal = np.asarray(normal, np.float32)
            assert normal.shape == p.shape and np.isfinite(normal).all()
        self.by_material[material,role].append((p,f,color,uv,normal))

    def quad(self, material, role, corners, color):
        v = np.asarray(corners, float).reshape(-1,4,3)
        f = np.array([[0,1,2],[0,2,3]],'int32')[None,:,:] + (np.arange(len(v),dtype='int32')*4)[:,None,None]
        self.put(material, role, v.reshape(-1,3), f.reshape(-1,3), color)

    def beam(self, material, role, a, b, width, height, color):
        """Longerons rectangulaires orientés entre centres a et b, extrémités fermées."""
        a, b = np.asarray(a).reshape(-1,3), np.asarray(b).reshape(-1,3)
        if not len(a):
            return
        axis = unit(b-a)
        n = np.c_[left(unit(axis[:,:2])), np.zeros(len(a))]
        n[np.linalg.norm(n,axis=1)<.01] = [1.,0.,0.]
        h = unit(np.cross(axis,n))*height*.5
        n *= width*.5
        q = np.stack([a-h-n, a-h+n, a+h+n, a+h-n, b-h-n, b-h+n, b+h+n, b+h-n],axis=1)
        f = np.array([[3,2,1,0],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])
        self.quad(material,role,q[:,f],color)

    def save(self, tile, outdir):
        info = []
        for (mat, role), parts in sorted(self.by_material.items()):
            v, f, c, t, n = zip(*parts)
            offsets = np.cumsum([0]+[len(a) for a in v[:-1]])
            p = np.vstack(v)
            ix = np.vstack([g + i for g,i in zip(f,offsets)]).astype('int32')
            col = np.vstack(c)
            keep = np.linalg.norm(np.cross(p[ix[:,1]]-p[ix[:,0]],p[ix[:,2]]-p[ix[:,0]]),axis=1)>1e-8
            ix = ix[keep]
            if not len(ix):
                continue
            used, fi = np.unique(ix.ravel(), return_inverse=True)
            data = dict(vertices=p[used]+O3, faces=fi.astype('int32').reshape(-1,3), color=col[used],
                        material=np.array(mat), role=np.array(role))
            if all(a is not None for a in t):
                data['uv'] = np.vstack(t)[used]
            if all(a is not None for a in n):
                data['normals'] = np.vstack(n)[used]
            path = outdir / f'{tile}_{mat}_{role}.npz'
            temp = path.with_suffix('.tmp')
            with temp.open('wb') as stream:
                np.savez_compressed(stream, **data)
            temp.replace(path)
            info.append(dict(file=path.name, vertices=len(used), faces=len(ix), bytes=path.stat().st_size))
        return info

