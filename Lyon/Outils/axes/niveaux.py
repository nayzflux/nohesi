"""Séparation des chaussées étagées aux abords d'un ouvrage.

La cote et le niveau source ne désignent pas la même chose. Des voies du niveau
IGN 0 peuvent déjà être au-dessus d'une bretelle, quelques mètres avant la
limite conventionnelle d'un pont. Séparation locale, sans modifier le graphe
officiel ni les altitudes des axes.
"""
from __future__ import annotations
from maillage import *


def conflicts(roads):
    """Tronçons voisins dont les chaussées se projettent l'une sur l'autre."""
    xy = np.array([r.line for r in roads])
    width = np.array([r.h for r in roads])
    levels = np.array([r.level for r in roads])
    nodes = np.array([r.nodes for r in roads])
    a,b = sh.STRtree(xy).query(xy,predicate='dwithin',distance=width+13.)
    ok = (a<b)&(levels[a]==levels[b])
    a,b = a[ok],b[ok]
    ok = np.all(nodes[a,:,None]!=nodes[b,None,:],axis=(1,2))
    a,b = a[ok],b[ok]
    ok = sh.distance(xy[a],xy[b]) < width[a]+width[b]-.018
    a,b = a[ok],b[ok]
    near = sh.shortest_line(xy[a],xy[b])
    s = sh.line_locate_point(xy[a],sh.get_point(near,0))
    t = sh.line_locate_point(xy[b],sh.get_point(near,-1))
    found = []
    for i,j,u,v in zip(a,b,s,t):
        x,y = roads[i],roads[j]
        hx = np.interp(u,x.s,x.p[:,2])
        hy = np.interp(v,y.s,y.p[:,2])
        dh = hx-hy
        if abs(dh)<1.50:
            continue
        if (dh>0) == (x.level>=0):
            found.append((int(i),int(j),u,abs(dh)))
        else:
            found.append((int(j),int(i),v,abs(dh)))
    return sorted(found)


def reach(r,other,focus):
    """Intervalle où les largeurs se recouvrent, avec une réserve pour la tête."""
    width = r.h+other.h
    cover = sh.buffer(other.line,width+1.6,quad_segs=8)
    overlap = sh.intersection(r.line,cover)
    for part in sh.get_parts(overlap):
        pts = sh.get_coordinates(part)
        if not len(pts):
            continue
        chain = sh.line_locate_point(r.line,sh.points(pts))
        if chain.min() <= focus+.001 and chain.max() >= focus-.001:
            start,end = chain.min()-1.,chain.max()+1.
            break
    else:
        start,end = focus-width-1.,focus+width+1.
    start = 0. if start<5. else start
    end = r.length if end>r.length-5. else end
    return (start,end)


def insert(roads,Road,passage=0):
    sections = defaultdict(list)
    audit = []
    for i,j,focus,dz in conflicts(roads):
        r,other = roads[i],roads[j]
        a,b = reach(r,other,focus)
        sections[i].append((a,b))
        audit.append(dict(id=r.id,other=other.id,raw_level=r.level,dz=round(float(dz),3),start=round(float(a),3),end=round(float(b),3)))
    if not sections:
        return roads,audit
    serial = -1-passage*100000
    built = []
    for i,r in enumerate(roads):
        if i not in sections:
            built.append(r)
            continue
        intervals = []
        for a,b in sorted(sections[i]):
            if intervals and a<intervals[-1][1]+6.:
                intervals[-1] = (intervals[-1][0],max(intervals[-1][1],b))
            else:
                intervals.append((a,b))
        cuts = np.unique([0.,*np.ravel(intervals),r.length])
        nodes = [r.nodes[0]]
        for k in cuts[1:-1]:
            nodes.append(serial)
            serial -= 1
        nodes.append(r.nodes[1])
        for a,b,u,v in zip(cuts[:-1],cuts[1:],nodes[:-1],nodes[1:]):
            elevated = any(s <= .5*(a+b) <= t for s,t in intervals)
            level = r.level + (1 if r.level>=0 else -1)*int(elevated)
            s = np.r_[a,r.s[(r.s>a+.001)&(r.s<b-.001)],b]
            p = np.column_stack([np.interp(s,r.s,d) for d in r.p.T])
            row = dict(id=r.id,name=r.name,kind=r.kind,oneway=r.oneway,lanes=r.lanes,
                      level=level,width=2*r.h,private=r.private,bridge=level>0,tunnel=level<0,
                      surface=r.surface,height_limit_m=r.gauge,
                      **{'from':u,'to':v})
            child = Road(row,p)
            child.zclass = r.zclass
            built.append(child)
    return built,audit


def relax(xy,f,h,frame,gates,joins,grade=.166,max_iter=36):
    """Projection locale des faces de pente aberrante.

    La correction minimale de hauteur se déduit des gradients barycentriques.
    Le bord des dalles est verrouillé pour conserver ses cotes des deux côtés.
    Aucun changement sur les ouvrages raccordés ou les voies déjà régulières.
    """
    t = xy[f]
    area = det(t[:,1]-t[:,0],t[:,2]-t[:,0])
    # Gradients des fonctions affines λa, λb, λc. Le vecteur de plus grande
    # pente d'un triangle vaut la combinaison de ces fonctions par ses cotes.
    basis = left(t[:,[2,0,1]]-t[:,[1,2,0]]) / np.maximum(1e-8,area[:,None,None])
    vec = np.einsum('ijk,ij->ik',basis,h[f])
    steep = np.linalg.norm(vec,axis=1)>grade
    if not steep.any():
        return h
    x0,y0,x1,y1 = frame.bounds
    free = ((xy[:,0]>x0+.0008)&(xy[:,0]<x1-.0008)&(xy[:,1]>y0+.0008)&(xy[:,1]<y1-.0008))
    for gate in gates:
        d=xy-gate.xyz[:2]
        free &= ~((np.abs(d@gate.axis)<.08)&(np.abs(d@left(gate.axis))<gate.width+.5))
    for j in joins:
        d=xy-j.orig
        free &= ~((np.abs(d@j.out)<.095)&(np.abs(d@j.along)<j.h+.10))
    # Calcul limité à la couronne de faces concernées. Le rayon s'étend
    # jusqu'aux voisins des voisins pour résorber une rupture sur plusieurs mètres.
    ring = steep.copy()
    for _ in range(4):
        frontier = np.zeros(len(xy),bool)
        frontier[f[ring].ravel()]=True
        ring=frontier[f].any(axis=1)
    f,basis = f[ring],basis[ring]
    lock = ~free[f]
    z = h.copy()
    for _ in range(max_iter):
        g = np.einsum('ijk,ij->ik',basis,z[f])
        slope = np.linalg.norm(g,axis=1)
        ix = np.flatnonzero(slope>grade+.0001)
        if not len(ix):
            break
        grad = np.einsum('ijk,ik->ij',basis[ix],g[ix]) / slope[ix,None]
        grad[lock[ix]] = 0.
        inverse = 1./np.maximum(1e-4,(grad*grad).sum(axis=1))
        corr = grad*((slope[ix]-grade)*inverse)[:,None]
        # Moyenne des suggestions des triangles incidents, sans oscillation.
        weight = np.minimum(1.,np.abs(grad)*2.5)
        ids = f[ix].ravel()
        num = np.bincount(ids,(corr*weight).ravel(),minlength=len(z))
        den = np.maximum(.25,np.bincount(ids,weight.ravel(),minlength=len(z)))
        move = np.clip(.85*num/den,-.12,.12)
        z = np.clip(z-move,h-.62,h+.62)
        if np.max(np.abs(move))<.00005:
            break
    return z

