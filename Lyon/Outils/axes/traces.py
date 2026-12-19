"""Gabarits physiques, assemblage des branches, profils et peinture des voies."""
from __future__ import annotations
from dataclasses import dataclass
from math import atan2, cos, sin, pi
import gc
from maillage import *
import niveaux

RAPIDES = ('Type autoroutier', 'Bretelle')
PISTES = ('Chemin', 'Route empierrée')
ALEXTRA = 36.  # voisinage de calcul des raccords, en mètres


class Road:
    __slots__ = ('id','name','kind','oneway','lanes','h','level','nodes','p','s','length','line',
                 'rapid','gravel','private','closed','trim','heading','zclass','surface','gauge')

    def __init__(self, d, p):
        self.id, self.name, self.kind = d['id'], d.get('name') or '', d['kind']
        self.oneway, self.lanes = bool(d['oneway']), max(1,int(d.get('lanes') or 1))
        self.rapid = self.kind in RAPIDES
        self.gravel = self.kind in PISTES
        self.private = bool(d.get('private'))
        self.zclass = int(d.get('level',0))
        self.level = (max(1,abs(self.zclass)) if d['bridge'] else
                      -max(1,abs(self.zclass)) if d['tunnel'] else 0)
        self.h = min(13., max(1.10, d['width']*.5))
        self.nodes = (d['from'],d['to'])
        self.p = p
        dist = np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1)
        self.s = np.r_[0.,np.cumsum(dist)]
        self.length = self.s[-1]
        self.line = sh.LineString(p[:,:2])
        self.closed = self.nodes[0] == self.nodes[1]
        self.heading = unit(np.array([p[1,:2]-p[0,:2], p[-2,:2]-p[-1,:2]]))
        self.trim = [0.,0.]
        self.surface = d.get('surface') or ''
        self.gauge = float(d.get('height_limit_m') or 0.)

    def pavement(self):
        word = self.surface.casefold()
        if 'pav' in word or 'dall' in word:
            return 1
        if word.startswith('béton') and 'bitum' not in word:
            return 2
        if 'stabilisé' in word or 'terre' in word or (self.gravel and not word):
            return 3
        return 0

    def at(self, end):
        return self.p[-1 if end else 0]

    def linepart(self, distance, end):
        s = self.length-distance if end else distance
        return np.array([np.interp(s,self.s,self.p[:,i]) for i in range(2)])

    def planar(self):
        return sh.buffer(self.line, self.h, quad_segs=5, cap_style='flat')

    def paint(self):
        """Les grandeurs décrivent un habillage paramétrique, pas un relevé de police."""
        if self.gravel or self.pavement() in (1,3) or self.h < 1.65 or self.kind == 'Rond-point':
            return []
        a,b = self.trim[0], self.length-self.trim[1]
        if b-a < 1.5:
            return []
        w = self.h*2
        n = min(self.lanes, max(1, int(w/(2.40 if self.rapid else 2.26))))
        if n < 2 and not self.oneway and w >= 5.65 and not self.private:
            n = 2
        if n < 2 and not (self.rapid or self.level):
            return []
        d = unit(np.diff(self.p[:,:2],axis=0))
        mit = unit(np.vstack((d[0],d[:-1]+d[1:],d[-1])))
        amp = np.maximum(.80,(mit[1:]*d).sum(axis=1))
        v = left(mit)/np.r_[1.,amp][:,None]
        # Lisser l'orientation de rive sans couper dans les courbes serrées.
        result = []
        def stripe(offset, width, on=0., off=0., inset=0.):
            start, end = a+inset, b-inset
            if end-start <= .45:
                return
            if on:
                # Départ calculé une seule fois à l'échelle du tronçon, y compris
                # lorsque ce dernier traverse une limite de dalle de 500 m.
                phase = min(.7, max(0.,(end-start-on)*.5))
                begins = np.arange(start+phase, end-.42, on+off)
                finishes = np.minimum(begins+on,end)
                if len(begins)==0:
                    return
            else:
                begins,finishes = np.array([start]),np.array([end])
            center = self.p[:,:2] + offset*v
            l, r = center + .5*width*v, center - .5*width*v
            ss = np.r_[begins, finishes]
            pts = np.stack([np.interp(ss,self.s,col) for col in (l[:,0],l[:,1],r[:,0],r[:,1])],axis=1).reshape(-1,2,2)
            i = np.searchsorted(self.s,begins,side='right')
            j = np.searchsorted(self.s,finishes,side='left')
            count = len(begins)
            plain = np.where(i>=j)[0]
            if len(plain):
                q = np.stack([pts[plain,1],pts[count+plain,1],pts[count+plain,0],pts[plain,0]],axis=1)
                result.extend(sh.polygons(q))
            for k in np.where(i<j)[0]:
                z = slice(i[k],j[k])
                q = np.vstack([pts[k,1],r[z],pts[k+count,1],pts[k+count,0],l[z][::-1],pts[k,0]])
                result.append(sh.Polygon(q))

        shoulder = .35 if self.rapid and w >= n*3.1+.55 else (.21 if self.level else .13)
        drive = self.h-shoulder
        for lane in range(1,n):
            x = drive*(2*lane/n-1.)
            separation = not self.oneway and lane == n//2
            if separation and (n >= 3 or self.level):
                stripe(x,.155)
                if n >= 4 and w/n >= 2.80:
                    stripe(x-.26,.115)
            elif self.rapid:
                stripe(x,.15,3.,10.)
            elif b-a >= 12.:
                stripe(x,.12,3.,3.5)
            elif b-a >= 4.:
                stripe(x,.11,1.5,2.)
        if self.rapid or self.level or self.kind == 'Route à 2 chaussées':
            if self.kind == 'Type autoroutier' and self.oneway and b-a >= 64.:
                stripe(-drive,.22,39.,13.)
            else:
                stripe(-drive,.15)
            stripe(drive,.15)
        return result


@dataclass
class Gate:
    """Section de raccord du sol, de la travée ou de la trémie."""
    xyz: np.ndarray
    axis: np.ndarray
    width: float
    grade: float
    a: int
    b: int

    def region(self, start, end, extra=0.):
        n = left(self.axis)*max(.05,self.width+extra)
        c = self.xyz[:2]
        return sh.Polygon([c+self.axis*start-n, c+self.axis*end-n,
                           c+self.axis*end+n, c+self.axis*start+n])


@dataclass
class Joint:
    node: int
    xy: np.ndarray
    patches: dict
    gates: list
    paint_excl: object


def corner(p, u, v, h1, h2, max1, max2, r):
    # Rayon de raccord tangent aux deux voies. Les coins trop ouverts et
    # les fuseaux trop serrés sont traités directement par l'union.
    cross = det(u,v)
    if cross < .34:
        return None
    d = u @ v
    t1 = ((h2+r) + d*(h1+r))/cross
    t2 = ((h1+r) + d*(h2+r))/cross
    if not (0 < t1 < max1 and 0 < t2 < max2):
        return None
    origin = p + u*t1 + left(u)*(h1+r)
    theta = atan2(-u[0],u[1]) - np.linspace(0.,pi-atan2(cross,d),5)
    arc = origin + r*np.column_stack((np.cos(theta),np.sin(theta)))
    return sh.Polygon([p,*arc])


def join_node(node, ends):
    p = ends[0][0].at(ends[0][1])
    by_level = defaultdict(list)
    for road,e in ends:
        by_level[road.level].append((road,e))
    gates, patches = [], defaultdict(list)
    paint_excl = None
    if len(by_level) > 1:
        # Du côté le plus élevé en valeur absolue, la section est perpendiculaire
        # à l'axe du tablier. L'autre voie est retaillée exactement à cette section.
        lower = min(by_level, key=lambda x:(abs(x),x))
        for level, branch in sorted(by_level.items()):
            if level == lower:
                continue
            for r,e in branch:
                grade = (r.p[-2 if e else 1,2]-p[2]) / max(.05, np.linalg.norm(r.p[-2 if e else 1,:2]-p[:2]))
                gates.append(Gate(p, r.heading[e], r.h, np.clip(grade,-.15,.15), lower, level))
                # Assure une liaison même si les deux sources n'attribuent pas la
                # même largeur. Transition courte et continue sur la partie en terre.
                extent = min(10., max(2.5, r.h*1.1))
                align = max(by_level[lower], key=lambda x: -x[0].heading[x[1]]@r.heading[e])
                ar,ae = align
                distance = min(extent,ar.length*.46)
                u,v = r.heading[e], ar.heading[ae]
                b = ar.linepart(distance,ae)
                cc = np.array([p[:2]+left(u)*r.h,p[:2]-left(u)*r.h,b+left(v)*ar.h,b-left(v)*ar.h])
                patches[lower].append(sh.convex_hull(sh.MultiPoint(cc)))
    for level, branch in by_level.items():
        widths = [r.h for r,e in branch]
        if len(branch) > 1 or len(by_level) == 1:
            radius = max(widths) if len(branch)>1 else widths[0]
            patches[level].append(sh.buffer(sh.Point(p[:2]),radius,quad_segs=5))
        if len(branch) == 2:
            (r0,e0),(r1,e1) = sorted(branch,key=lambda x:x[0].h)
            # Une réduction de voie ne doit pas produire un ressaut latéral.
            if r1.h-r0.h > .12 and r0.heading[e0]@r1.heading[e1] < -.70:
                d = min(r0.length*.48,max(4.,(r1.h-r0.h)*3.))
                b = r0.linepart(d,e0)
                c = p[:2]
                n = left(r0.heading[e0])
                patch = sh.Polygon([c+r1.h*n,c-r1.h*n,b-r0.h*n,b+r0.h*n])
                if patch.is_valid:
                    patches[level].append(patch)
                r0.trim[e0] = max(r0.trim[e0], min(d,4.))
        if len(branch) >= 3:
            order = sorted(branch,key=lambda x:atan2(*x[0].heading[x[1]][::-1]))
            major = max(widths)
            for (r1,e1),(r2,e2) in zip(order, order[1:]+order[:1]):
                cr = corner(p[:2],r1.heading[e1],r2.heading[e2],r1.h,r2.h,
                            min(13.,r1.length*.6),min(13.,r2.length*.6),
                            min(3.0,.62*min(r1.h,r2.h)+.35))
                if cr is not None and cr.is_valid and cr.area > .08:
                    patches[level].append(cr)
            paint_excl = level,sh.buffer(sh.Point(p[:2]),major+.9,quad_segs=5)
        for r,e in branch:
            if len(ends)>=3:
                r.trim[e] = max(r.trim[e], max(widths)+1.55)
            elif len(ends)==1 and not r.closed:
                r.trim[e] = max(r.trim[e], min(1.5,r.h*.5))
            elif len(ends)==2:
                other,oe = next((v for v in ends if v != (r,e)), (r,e))
                if r.lanes != other.lanes or r.heading[e]@other.heading[oe] > -.50:
                    r.trim[e] = max(r.trim[e], 1.6)
                else:
                    r.trim[e] = max(r.trim[e], .10)
    return Joint(node,p[:2],dict(patches),gates,paint_excl)


class Profile:
    """Interpolation pondérée des segments projetés, stable sur les carrefours."""
    def __init__(self, roads, gates, step=3.0):
        self.gates = gates
        segments = []
        for r in roads:
            delta = np.diff(r.p,axis=0)
            n = np.maximum(1, np.ceil(np.diff(r.s)/step).astype('int32'))
            ids = np.repeat(np.arange(len(n)),n)
            t = (np.arange(len(ids))-np.repeat(np.cumsum(n)-n,n)) / n[ids]
            a = r.p[ids]+t[:,None]*delta[ids]
            b = delta[ids]/n[ids,None]
            h = np.full(len(a),r.h)
            tint = np.full(len(a), 12 if r.gravel else -6 if r.rapid else 0)
            surface = np.full(len(a),r.pavement())
            gauge = r.gauge+.15 if 1.9 <= r.gauge <= 5.2 else 4.7 if r.rapid else 3.85
            segments.append(np.c_[a,b,h,tint,surface,np.full(len(a),gauge)])
        self.seg = np.vstack(segments)
        self.tree = cKDTree(self.seg[:,:2]+.5*self.seg[:,3:5])

    def section(self,xy):
        # La classification suit l'axe le plus proche en distance projetée.
        # Les triangles voisins restent soudés quelles que soient leurs matières.
        _, ix = self.tree.query(xy,k=min(5,len(self.seg)))
        ix=ix.reshape(len(xy),-1)
        q=self.seg[ix]
        d=xy[:,None,:]-q[:,:,:2]
        t=np.einsum('ijk,ijk->ij',d,q[:,:,3:5])/np.maximum(1e-8,np.sum(q[:,:,3:5]**2,axis=2))
        d-=np.clip(t,0.,1.)[:,:,None]*q[:,:,3:5]
        pos=np.argmin(np.sum(d*d,axis=2),axis=1)
        return self.seg[ix[np.arange(len(xy)),pos],8:10]

    def sample(self, xy):
        k = min(18,len(self.seg))
        dist, near = self.tree.query(xy,k=k)
        q = self.seg[near.reshape(len(xy),k)]
        local = xy[:,None,:]-q[:,:,:2]
        ds = q[:,:,3:5]
        length = np.maximum(.001,(ds*ds).sum(axis=2))
        t = ((local*ds).sum(axis=2)/length).clip(0,1)
        d2 = ((local - ds*t[:,:,None])**2).sum(axis=2)
        d = np.sqrt(d2)
        h = q[:,:,6]
        # Le rayon de la chaussée ne donne pas carte blanche aux voies voisines.
        # Les points de profil d'un axe éloigné perdent progressivement leur poids.
        s = .48 + .21*h
        z = q[:,:,2]+t*q[:,:,5]
        z -= .013*(np.sqrt(np.minimum(d2,h*h)+.09)-.30)
        weight = (smooth((h+.62-d)/.82) + .000015) / (s*s+d2)**1.5
        weight *= np.sqrt(length)
        weight /= weight.sum(axis=1,keepdims=True)
        height = (z*weight).sum(axis=1)
        tints = ((q[:,:,7] - 4.5*smooth(d/h))*weight).sum(axis=1)
        # Aux deux sections d'entrée, le même plan de référence est évalué sur
        # chaque niveau, y compris lorsque les segments voisins n'ont pas la même pente.
        for gate in self.gates:
            dv = xy-gate.xyz[:2]
            along = dv@gate.axis
            across = np.abs(dv@left(gate.axis))
            blend = smooth((3.-np.abs(along))/2.95)*smooth((gate.width+1.5-across)/1.45)
            vz = gate.xyz[2]+gate.grade*along-.013*(np.sqrt(across*across+.09)-.30)
            blend *= smooth((1.65-np.abs(vz-height))/.55)
            height += blend*(vz-height)
        return height,tints


class Network:
    def __init__(self, path):
        data = json.loads(path.read_bytes())
        self.path = path
        self.count_in = len(data['roads'])
        self.roads = []
        self.skipped = []
        self.ends = defaultdict(list)
        for d in data['roads']:
            p = np.asarray(d['points'],float)-O3
            if not np.isfinite(p).all():
                raise ValueError(f"{d['id']} contient des valeurs non finies")
            p = p[np.r_[True, np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1)>.0005]]
            if len(p)<2:
                self.skipped.append(d['id'])
                continue
            r = Road(d,p)
            self.roads.append(r)
        del data
        gc.collect()
        self.roads,self.deductions = niveaux.insert(self.roads,Road)
        for r in self.roads:
            for e in (0,1):
                self.ends[r.nodes[e]].append((r,e))
        self.joints = [join_node(node,ends) for node,ends in self.ends.items()]
        self.lines = sh.STRtree([r.line for r in self.roads])
        self.nodes = sh.STRtree(sh.points([j.xy for j in self.joints]))

    def within(self, tile):
        box = sh.box(*(np.array(tile.bounds)+[-ALEXTRA,-ALEXTRA,ALEXTRA,ALEXTRA]))
        roads = [self.roads[i] for i in np.sort(self.lines.query(box,predicate='intersects'))]
        joints = [self.joints[i] for i in np.sort(self.nodes.query(box))]
        return roads,joints


