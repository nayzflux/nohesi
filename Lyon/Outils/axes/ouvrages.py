"""Talus, tabliers, parapets et galeries. Les profils non levés restent paramétriques."""
from __future__ import annotations
from traces import *
import importlib.util
_spec=importlib.util.spec_from_file_location('terrain_metropole',ROOT/'Outils'/'terrain'/'relief.py')
_relief=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_relief)
Terrain=_relief.Terrain

UP = np.array([0.,0.,1.])
PONT_FPC = {6: "Pont de l'Université", 1246: "Pont Wilson"}


class Appuis:
    def __init__(self):
        self.terrain = Terrain(maxsize=24)
        self.coverage = [0,0]
        self.bridges = {}
        path = ROOT/'Donnees'/'voirie'/'fpcpont.geojson'
        if path.is_file():
            for item in json.loads(path.read_bytes())['features']:
                gid = item['properties']['gid']
                if gid in PONT_FPC:
                    g = shifted(sh.geometry.shape(item['geometry']),-O)
                    self.bridges[PONT_FPC[gid]] = clean(g)
        self.disabled = set()

    def floor(self, xy):
        h = self.terrain(*(xy+O).T)
        self.coverage[0] += int(np.isfinite(h).sum())
        self.coverage[1] += len(xy)
        return h

    def measured_deck(self, roads):
        wanted = {r.name for r in roads if r.name in self.bridges}
        return union(self.bridges[k] for k in sorted(wanted) if k not in self.disabled)


def perimeter(xyz, edges, frame, gates, exclude, shoulders=0.):
    """Sélection des arêtes libres. Ne jamais fermer une dalle ou une entrée."""
    a,b = xyz[edges[:,0]],xyz[edges[:,1]]
    c = .5*(a[:,:2]+b[:,:2])
    xmin,ymin,xmax,ymax = frame.bounds
    free = ((c[:,0]>xmin+.0003)&(c[:,0]<xmax-.0003)&
            (c[:,1]>ymin+.0003)&(c[:,1]<ymax-.0003))
    if not exclude.is_empty:
        free &= ~sh.intersects_xy(sh.buffer(exclude,.002),c[:,0],c[:,1])
    for gate in gates:
        d = c-gate.xyz[:2]
        x = d@gate.axis
        y = np.abs(d@left(gate.axis))
        free &= ~((np.abs(x)<.32)&(y<gate.width+shoulders+.52))
    return edges[free]


def wall(mesh, lower, upper, edge, material='concrete', role='decor', color=(130,128,121),
         invert=False):
    if not len(edge):
        return
    a,b = edge.T
    # a→b laisse la chaussée à gauche. Le parement extérieur vise la droite.
    q = np.stack([lower[a],lower[b],upper[b],upper[a]],axis=1)
    if invert:
        q = q[:,::-1]
    mesh.quad(material,role,q,color)


def ground(mesh, xyz, edge, supports):
    """Parement de raccord au terrain. La hauteur du MNT au droit de la
    bordure demeure séparée des cotes de circulation lissées."""
    if not len(edge):
        return {}
    used, ix = np.unique(edge.ravel(), return_inverse=True)
    links = ix.reshape(-1,2)
    p = xyz[used]
    sol = supports.floor(p[:,:2])
    dz = np.where(np.isfinite(sol), sol-p[:,2], -.18)
    dz = np.clip(dz,-34.,34.)
    # Un petit recul de la jupe sous le terrain ferme aussi les pentes
    # transversales. Côté déblai, le parement regarde la voirie.
    base = p + (np.minimum(-.08,dz-.19))[:,None]*UP
    wall(mesh,base,p,links,color=(106,101,93))
    top = p + np.maximum(0.,dz+np.minimum(.07,np.maximum(0.,dz*.35)))[:,None]*UP
    rise = dz[links].max(axis=1)
    wall(mesh,p,top,links[(rise>.006)&(rise<.5)],color=(157,149,137),invert=True)
    wall(mesh,p,top,links[rise>=.5],role='barrier',color=(153,146,136),invert=True)
    return dict(control=int(len(dz)),p95=float(np.percentile(np.abs(dz),95)),
                max=float(np.abs(dz).max()),elevated=int((dz<-.75).sum()),retained=int((dz>.75).sum()))


def fence(mesh, p, edges, rapid):
    if not len(edges):
        return
    a,b = edges.T
    # Les rails sont placés vers le bord intérieur du tablier.
    n = np.c_[left(unit(p[b,:2]-p[a,:2])),np.zeros(len(a))]
    x,y = p[a]+.11*n,p[b]+.11*n
    length = np.linalg.norm(y[:,:2]-x[:,:2],axis=1)
    keep = length>.04
    x,y,length = x[keep],y[keep],length[keep]
    if not len(x):
        return
    color = (153,160,163) if rapid else (79,88,92)
    if rapid:
        mesh.beam('metal','barrier',x+UP*.59,y+UP*.59,.105,.27,(149,151,149))
        mesh.beam('metal','barrier',x+UP*.88,y+UP*.88,.09,.13,color)
    else:
        mesh.beam('metal','barrier',x+UP*1.07,y+UP*1.07,.078,.073,color)
        mesh.beam('metal','decor',x+UP*.62,y+UP*.62,.045,.055,color)
        mesh.beam('metal','decor',x+UP*.12,y+UP*.12,.042,.055,color)
    count = np.ceil(length/2.1).astype(int).clip(1,8)
    ids = np.repeat(np.arange(len(count)),count)
    s = np.arange(len(ids))-np.repeat(np.cumsum(count)-count,count)
    v = x[ids]+(y[ids]-x[ids])*(s/count[ids])[:,None]
    mesh.beam('metal','barrier',v,v+UP*(.95 if rapid else 1.08),.065,.070,color)
    if not rapid:
        count = np.ceil(length/.24).astype(int).clip(1,32)
        ids = np.repeat(np.arange(len(count)),count)
        s = np.arange(len(ids))-np.repeat(np.cumsum(count)-count,count)
        v = x[ids]+(y[ids]-x[ids])*((s+.50)/count[ids])[:,None]
        mesh.beam('metal','decor',v+.10*UP,v+1.05*UP,.020,.023,(90,101,108))


def footways(shape, roads, gates, exclusion, supports):
    rapid = any(r.rapid for r in roads)
    radius = .50 if rapid else 1.16
    if shape.is_empty:
        return POLY
    # Le tablier élargi ne dépasse jamais longitudinalement sa section d'appui.
    extended = sh.buffer(shape,radius,quad_segs=3,join_style='mitre',mitre_limit=1.5)
    measured = supports.measured_deck(roads)
    if not measured.is_empty:
        influence = measured.buffer(5.)
        extended = union([extended.difference(influence),measured,shape])
    for gate in gates:
        extended = extended.difference(gate.region(-2.,-.001,extra=6.))
    return clean(extended.difference(exclusion))


def deck(mesh, roadshape, expanded, frame, gates, exclude, profile, supports, rapid, step):
    outer = clean(expanded.intersection(frame))
    if not outer.area:
        return
    walk = clean(outer.difference(roadshape))
    width = 4.5
    info = triangulate(outer,step)
    if info is not None:
        xy,f,e = info
        h,_ = profile.sample(xy)
        p = np.c_[xy,h]
        edges = perimeter(p,e,frame,gates,exclude,width)
        z0 = p-UP*(.72 if rapid else .60)
        z1 = p+.13*UP
        mesh.put('concrete','decor',z0,f[:,::-1],(127,121,112))
        wall(mesh,z0,z1,edges,'concrete','decor',(164,156,144))
        fence(mesh,z1,edges,rapid)
    info = triangulate(walk,step)
    if info is not None:
        xy,f,e = info
        h,_ = profile.sample(xy)
        p = np.c_[xy,h]
        top = p+.13*UP
        mesh.put('stone','ground',top,f,(170,161,145),xy,normals(top,f))
        # Face verticale de la petite bordure, recueillie uniquement côté chaussée.
        mid = xy[e].mean(axis=1)
        edges = e[sh.intersects_xy(roadshape.buffer(.002),mid[:,0],mid[:,1])]
        wall(mesh,p-.10*UP,top,edges,'stone','decor',(164,154,137))


def tunnel(mesh, xyz, f, edge, gates, shape, frame, supports, other, profile):
    """Épure de trémie. Une ouverture coupe le terrain à chaque tête, mais
    les chaussées du niveau supérieur conservent leur droit de passage."""
    portals = [gate.region(-.06,3.8,extra=.14) for gate in gates]
    entry = clean(union(portals).intersection(shape).intersection(frame).difference(other))
    gabarit = profile.section(xyz[:,:2])[:,1]
    # Hauteur approximative du tunnel, abaissée localement sous les passages
    # de hauteur réduite et conservée jusque sous le terrain naturel.
    roof = xyz+gabarit[:,None]*UP
    if not len(xyz):
        return entry
    z = supports.floor(xyz[:,:2])
    # Un tunnel dans une tranchée à ciel ouvert rendrait un plafond incorrect.
    # Les parcelles de terrain supérieures à moins de 5 m restent raccordées.
    inside = sh.intersects_xy(other.buffer(.05),xyz[:,0],xyz[:,1]) if not other.is_empty else np.zeros(len(xyz),bool)
    is_portal = sh.intersects_xy(entry,xyz[:,0],xyz[:,1]) if not entry.is_empty else np.zeros(len(xyz),bool)
    clear = np.where(np.isfinite(z),z-xyz[:,2],gabarit+.5)
    depth = np.clip(clear-.25,2.52,gabarit)
    roof[:,2] = xyz[:,2]+np.where(inside,depth,gabarit)
    wall(mesh,xyz-.10*UP,roof,edge,'concrete','barrier',(167,162,149),invert=True)
    keep = (inside | (~is_portal & (clear>gabarit-.2)))[f].any(axis=1)
    if keep.any():
        mesh.put('concrete','barrier',roof,f[keep,::-1],(104,102,98))
    open_top = ~keep
    if open_top.any():
        regions = sh.polygons(xyz[f[open_top],:2])
        entry = clean(union([entry,*regions]).difference(other))
    # Filet d'appui et bandeau de sécurité, fixés au mur.
    a,b = edge.T
    if len(edge):
        n = np.c_[left(unit(xyz[b,:2]-xyz[a,:2])),np.zeros(len(a))]
        for height,width,thick,c in [(.22,.20,.44,(125,123,115)),(.78,.038,.12,(209,197,164))]:
            x,y = xyz[a]+height*UP+.02*n,xyz[b]+height*UP+.02*n
            mesh.beam('concrete','decor',x,y,width,thick,c)
    return entry

