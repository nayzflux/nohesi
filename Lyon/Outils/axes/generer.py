"""Dalles de voirie métropolitaine.

Utilisation
    python Outils/axes/generer.py --pilote
    python Outils/axes/generer.py --all --resume
Les sources sont locales et livrées par les étapes reseau, terrain, voirie et pont.
"""
from __future__ import annotations
import argparse
import hashlib
import time
import traceback
from datetime import datetime, timezone
from ouvrages import *
import nouages

DEFAULT = ROOT/'Cache/reseau/reseau.json'
PREVIEW = ROOT/'Cache/reseau/extrait-provisoire.json'
VOIRIE = ROOT/'Cache'/'voirie'
PONT = ROOT/'Cache'/'pont'


def nom(e,n):
    return f'E{int(e)}_N{int(n)}'


def lines(g):
    if g is None or g.is_empty:
        return
    if g.geom_type=='LineString':
        yield g
    for p in getattr(g,'geoms',()):
        yield from lines(p)


class Couture:
    def __init__(self, feature, mask):
        self.id = feature['properties']['id']
        self.niveau = feature['properties']['niveau']
        p = np.asarray(feature['geometry']['coordinates'],float)-O3
        self.orig = .5*(p[0,:2]+p[-1,:2])
        self.along = unit(p[-1,:2]-p[0,:2])
        self.out = left(self.along)
        self.s = (p[:,:2]-self.orig) @ self.along
        self.z = p[:,2]
        self.h = self.s[-1]
        # Le sens de parcours de la coupe n'est pas imposé par le GeoJSON.
        if sh.intersects_xy(mask,*(self.orig+.35*self.out)):
            self.out *= -1.
        self.length = min(13.,6.+self.h*.55)
        self.check = sh.Point(self.orig).buffer(self.h+self.length+7.)

    def blend(self,xy,z):
        d = xy-self.orig
        along = d@self.along
        outer = np.abs(d@self.out)
        distance = np.hypot((np.abs(along)-self.h).clip(0),outer)
        w = smooth((self.length-distance)/(self.length-.10))
        w *= smooth((self.h+.46-np.abs(along))/.4)
        w *= smooth((1.5-np.abs(np.interp(along,self.s,self.z)-z))/.35) if self.niveau!='tremie' else 1.
        return z+w*(np.interp(along,self.s,self.z)-z)

    def approach(self,surface):
        if self.id==25 and np.linalg.norm(self.orig-[271.86,-75.22])<.20:
            # Grande Rue de la Guillotière. La coupe est oblique de 47 degrés.
            # Segment PVO 1890, côté ouest élargi du fait du stationnement.
            a,b=np.array([265.51,-55.78]),np.array([280.65,-92.73])
            axis=unit(b-a)
            n=left(axis)
            center=a+axis*((self.orig-a)@axis+11.5)-.60*n
            start=self.orig-self.out*.10
            return sh.convex_hull(sh.MultiPoint([start-self.along*self.h,start+self.along*self.h,
                                                center-2.70*n,center+2.70*n]))
        q = self.orig+self.out*self.length
        h = self.h+5.
        line = sh.LineString([q-self.along*h,q+self.along*h])
        candidates = []
        for seg in lines(line.intersection(surface)):
            d = (sh.get_coordinates(seg)-q)@self.along
            lo,hi = d.min(),d.max()
            if lo>self.h+1.5 or hi< -self.h-1.5 or hi-lo<.25:
                continue
            candidates.append((lo,hi))
        if not candidates:
            return None
        a = min(v[0] for v in candidates)
        b = max(v[1] for v in candidates)
        a,b = max(-self.h-3.,a),min(self.h+3.,b)
        front = self.orig-self.out*.08
        c = self.along*self.h
        patch = sh.Polygon([front-c,front+c,q+b*self.along,q+a*self.along])
        return patch if patch.is_valid else None

    def stop(self):
        front = self.orig-self.out
        back = self.orig+self.out*self.length
        c = self.along*(self.h+.25)
        return sh.Polygon([front-c,front+c,back+c,back-c])


class Priorite:
    def __init__(self):
        self.mesh = union([geom_in(VOIRIE/'masque.geojson'),geom_in(VOIRIE/'ouvrages.geojson'),geom_in(PONT/'masque.geojson')])
        self.join = []
        f = VOIRIE/'raccords.geojson'
        if f.is_file():
            for a in json.loads(f.read_bytes())['features']:
                if a['properties']['niveau'] in ('sol','tremie') and a['properties'].get('usage')!='pieton':
                    self.join.append(Couture(a,self.mesh))
        self.foot = geom_in(VOIRIE/'ouvrages.geojson')

    def disabled(self,r):
        if not r.level:
            return False
        if r.name=='Pont de la Guillotière':
            return True
        if r.level<0 and not self.foot.is_empty and self.foot.intersects(r.line):
            return self.foot.buffer(.6).intersection(r.line).length/r.length>.78
        return False

    def get(self,g):
        box = sh.box(*(np.array(g.bounds)+[-ALEXTRA,-ALEXTRA,ALEXTRA,ALEXTRA]))
        if not self.mesh.intersects(box):
            return POLY,[]
        return self.mesh,[j for j in self.join if j.check.intersects(box)]


def assemble(roads,nodes,extras,inactive,calage=None):
    grouped = defaultdict(list)
    patches = defaultdict(list)
    layers = {}
    gates,stop = defaultdict(list),defaultdict(list)
    for r in roads:
        grouped[r.level].append(r)
    for j in nodes:
        for lvl,shapes in j.patches.items():
            if (j.node,lvl) not in inactive:
                patches[lvl].extend(shapes)
        for g in j.gates:
            if g.b in grouped and (j.node,g.b) not in inactive:
                gates[g.a].append(g)
                gates[g.b].append(g)
        if j.paint_excl:
            level,shape=j.paint_excl
            stop[level].append(shape)
    for level,rs in grouped.items():
        lines = [r.line for r in rs]
        h = [r.h for r in rs]
        corridors = sh.buffer(lines,h,quad_segs=5,cap_style='flat')
        if calage is not None and level == 0:
            corridors = calage.ajuster(rs,corridors)
        add = [p for p in patches[level] if not p.is_empty]
        layers[level] = union([*corridors,*add])
    if extras and 0 in layers:
        add = [j.approach(layers[0]) for j in extras]
        layers[0] = union([layers[0],*(p for p in add if p is not None)])
        stop[0].extend(j.stop() for j in extras)
    # Le tablier finit sur une ligne nette. L'espace sous sa travée reste
    # disponible pour les voies de niveau inférieur qui la croisent.
    for level in sorted(layers,key=lambda x:(-abs(x),-x)):
        notches = [g.region(-.15,min(8.,g.width+1.6),.5).intersection(layers[g.b])
                   for g in gates[level] if g.a==level and g.b in layers]
        if notches:
            layers[level] = clean(layers[level].difference(union(notches)))
    return layers,grouped,gates,stop


def signage(roads,stop,frame):
    masks = []
    for r in roads:
        if r.line.distance(frame)>r.h+.4:
            continue
        masks.extend(r.paint())
    if not masks:
        return POLY
    values = np.asarray(masks,dtype=object)
    bad = ~sh.is_valid(values)
    if bad.any():
        values[bad] = sh.make_valid(values[bad])
    # Fusion des recouvrements avant projection à la surface. Les segments
    # de peinture ne se disputent jamais le même pixel à une jonction.
    marks = union(values)
    marks = clean(marks.intersection(frame))
    if stop and not marks.is_empty:
        marks = clean(marks.difference(union(stop)))
    return marks


def write_mask(path, parts):
    features = []
    for role,geom in parts.items():
        for poly in polygons(geom):
            cooked = sh.set_precision(shifted(poly),EPS)
            data = json.loads(sh.to_geojson(cooked))
            features.append({'type':'Feature','properties':{'role':role},'geometry':data})
    json_out(path,{'type':'FeatureCollection','crs':{'type':'name','properties':{'name':'urn:ogc:def:crs:EPSG::2154'}},'features':features})


def grade_stats(xyz,f):
    plane = np.cross(xyz[f[:,1]]-xyz[f[:,0]],xyz[f[:,2]]-xyz[f[:,0]])
    slopes = np.linalg.norm(plane[:,:2],axis=1)/np.maximum(1e-10,plane[:,2])
    return {'slope_gt_20_area':round(float(plane[slopes>.2,2].sum()*.5),3),
            'slope_gt_40_area':round(float(plane[slopes>.4,2].sum()*.5),3),
            'max_slope':round(float(slopes[plane[:,2]>.2].max(initial=0)),3)}


def uv(xy,period):
    # Le repère de texture change uniquement d'un nombre entier de périodes.
    return xy - np.floor(np.min(xy,axis=0)/period)*period


def cook(e,n,graph,priority,supports,outdir,step=3.85,calage=None):
    begin = time.monotonic()
    key = nom(e,n)
    bbox = [int(e),int(n),int(e+TILE),int(n+TILE)]
    frame = sh.set_precision(sh.box(*(np.array(bbox)-np.r_[O,O])),EPS)
    raw,nodes = graph.within(frame)
    exclude,joins = priority.get(frame)
    roads = [r for r in raw if not priority.disabled(r)]
    inactive = {(node,r.level) for r in raw if priority.disabled(r) for node in r.nodes}
    layers,grouped,gates,stop = assemble(roads,nodes,joins,inactive,calage)
    protected = nouages.retablir(layers,grouped,gates)
    mesh = Meshes()
    masks = {}
    stats = {}
    sampled,total = supports.coverage
    # Les voies sont réunies avec leur voisinage, puis coupées en une passe.
    clipped = {k:clean(v.difference(exclude)) for k,v in layers.items()}
    for level,shape in sorted(clipped.items()):
        direct = clean(sh.intersection(shape,frame,grid_size=0.))
        if direct.area < .0001:
            continue
        rs = grouped[level]
        rapid = any(r.rapid for r in rs)
        profile = Profile(rs,gates[level])
        data = triangulate(direct,step)
        if not data:
            continue
        xy,f,edge = data
        height,tint = profile.sample(xy)
        if level in protected:
            height = nouages.protege(xy,height,protected[level])
        if not level:
            for j in joins:
                height = j.blend(xy,height)
        if calage is not None and level==0:
            height=calage.z(xy,edge,height)
        height = niveaux.relax(xy,f,height,frame,gates[level],joins if not level else [])
        xyz = np.c_[xy,height]
        normal = normals(xyz,f)
        surfaces = [('asphalt',(89,87,85),2.5),('paving',(133,122,109),5.4),
                    ('concrete',(142,136,127),1.4),('earth',(128,106,82),2.5)]
        typ = (profile.section(xy[f].mean(axis=1))[:,0].astype(int) if any(r.pavement() for r in rs)
               else np.zeros(len(f),int))
        geom = dict(area_m2=round(direct.area,3),faces=len(f),vertices=len(xy),materials={},**grade_stats(xyz,f))
        for k in np.unique(typ):
            mat,rgb,period = surfaces[k]
            selected = f[typ==k]
            used,ix = np.unique(selected.ravel(),return_inverse=True)
            cols = np.clip(np.rint(rgb+tint[used,None]),15,246).astype('uint8')
            mesh.put(mat,'road',xyz[used],ix.reshape(-1,3),cols,uv(xy[used],period),normal[used])
            geom['materials'][mat]=len(selected)
        paint = signage(rs,stop[level],frame)
        marks = drape(xyz,f,paint)
        if marks is not None:
            v,fx = marks
            mesh.put('paint','decal',v,fx,(202,199,186),uv(v[:,:2],2.),normals(v,fx))
            geom['decal_faces']=len(fx)
        free = perimeter(xyz,edge,frame,gates[level],exclude)
        if level == 0:
            geom['supports'] = ground(mesh,xyz,free,supports)
            if calage is not None:
                geom['curbs']=calage.bordures(mesh,xyz,free,frame)
            masks['road'] = direct
        elif level > 0:
            expanded = footways(shape,rs,gates[level],exclude,supports)
            deck(mesh,shape,expanded,frame,gates[level],exclude,profile,supports,rapid,step)
        else:
            other = union(v for k,v in clipped.items() if k>level and k<=0)
            portal = tunnel(mesh,xyz,f,free,gates[level],shape,frame,supports,other,profile)
            masks['portal'] = union([masks.get('portal',POLY),portal])
        stats[str(level)] = geom
    # Les sorties appartiennent exclusivement à cette étape. Aucune suppression.
    result = mesh.save(key,outdir/'meshes')
    mask = outdir/'masques'/(key+'.geojson')
    write_mask(mask,masks)
    rec = dict(id=key,bbox=bbox,step_m=step,levels=stats,files=result,mask=mask.name,
               terrain_samples=supports.coverage[0]-sampled,terrain_requests=supports.coverage[1]-total,
               duration_s=round(time.monotonic()-begin,3))
    return rec


def tiles_of(graph):
    selected = set()
    for r in graph.roads:
        xmin,ymin,xmax,ymax = np.asarray(r.line.bounds)+np.r_[O,O]+[-r.h-6,-r.h-6,r.h+6,r.h+6]
        for x in range(int(xmin//TILE),int(xmax//TILE)+1):
            for y in range(int(ymin//TILE),int(ymax//TILE)+1):
                selected.add((x*TILE,y*TILE))
    return sorted(selected,key=lambda p:((p[0]+TILE*.5-O[0])**2+(p[1]+TILE*.5-O[1])**2,*p))


def version(path):
    h = hashlib.sha256()
    for p in [path,*(Path(__file__).parent/filename for filename in ['generer.py','maillage.py','niveaux.py','ouvrages.py','traces.py','nouages.py']),VOIRIE/'masque.geojson',VOIRIE/'ouvrages.geojson',
              VOIRIE/'raccords.geojson',PONT/'masque.geojson',ROOT/'Donnees/voirie/fpcpont.geojson']:
        if p.is_file():
            h.update(p.name.encode())
            with p.open('rb') as f:
                for chunk in iter(lambda:f.read(2**20),b''):
                    h.update(chunk)
    return h.hexdigest()


def run(args):
    path = CACHE/'etude.json' if args.local else PREVIEW if args.draft else DEFAULT
    outdir = CACHE/'brouillon' if args.draft else CACHE
    if args.test or args.local:
        outdir = CACHE/'tests'
    if args.draft and args.all:
        raise ValueError('Le brouillon est local et ne peut pas être publié')
    if not path.is_file():
        raise FileNotFoundError(path)
    for sub in ('meshes','masques','dalles'):
        (outdir/sub).mkdir(parents=True,exist_ok=True)
    tag = version(path)
    start = time.monotonic()
    graph = Network(path)
    json_out(outdir/'niveaux.json',graph.deductions)
    supports = Appuis()
    priority = Priorite()
    alltiles = tiles_of(graph)
    print(f'Réseau prêt en {time.monotonic()-start:.1f} s, {len(graph.roads):,} tronçons, {len(alltiles)} dalles candidates',flush=True)
    if args.all:
        selection = alltiles
    elif args.tile is not None:
        selection = [tuple(args.tile)]
    elif args.box is not None:
        x0,y0,x1,y1 = args.box
        selection = [(x,y) for x,y in alltiles if x0<=x<x1 and y0<=y<y1]
    else:
        selection = [(x,y) for x,y in alltiles if abs(x+250-O[0])<=250 and abs(y+250-O[1])<=250]
    if args.limit:
        selection = selection[:args.limit]
    index = outdir/'index.json'
    known = {}
    if index.is_file():
        old = json.loads(index.read_bytes())
        if old.get('version') == tag and old.get('step_m')==args.step:
            known = {row['id']:row for row in old['tiles']}
    errors = []
    def checkpoint():
        rows = [known[k] for k in sorted(known)]
        total = sum(item['faces'] for t in rows for item in t['files'])
        size = sum(item['bytes'] for t in rows for item in t['files'])
        state = dict(schema='lyon.axes.v1',version=tag,step_m=args.step,grid_m=TILE,
                     crs='EPSG:2154',vertical='IGN69',time_utc=datetime.now(timezone.utc).isoformat(),
                     source=path.name,input_roads=graph.count_in,skipped=graph.skipped,
                     candidate_tiles=len(alltiles),generated_tiles=len(rows),errors=errors,
                     complete=not errors and all(nom(*xy) in known for xy in alltiles),
                     faces=total,mesh_bytes=size,tiles=rows)
        json_out(index,state)
    made = 0
    for i,(e,n) in enumerate(selection,1):
        key = nom(e,n)
        tile = outdir/'dalles'/(key+'.json')
        if args.resume and tile.is_file():
            memo = json.loads(tile.read_bytes())
            if (memo.get('version')==tag and memo.get('step_m')==args.step and
                    (outdir/'masques'/memo['mask']).exists() and
                    all((outdir/'meshes'/a['file']).is_file() and (outdir/'meshes'/a['file']).stat().st_size==a['bytes'] for a in memo['files'])):
                known[key] = memo
                continue
        try:
            row = cook(e,n,graph,priority,supports,outdir,args.step)
            row['version'] = tag
            json_out(tile,row)
            known[key] = row
            made += 1
            if len(selection)<=24 or i%12==1 or i==len(selection):
                print(f"{i:4d}/{len(selection)} {key} {sum(a['faces'] for a in row['files']):,} triangles "
                      f"{row['duration_s']:.2f} s, cumul {time.monotonic()-start:.1f} s",flush=True)
                checkpoint()
        except Exception as exc:
            traceback.print_exc()
            errors.append(dict(tile=key,error=str(exc)))
            checkpoint()
            if not args.continue_errors:
                raise
    checkpoint()
    print(f'{made} mises à jour, {len(errors)} erreurs, {time.monotonic()-start:.1f} s',flush=True)
    if errors:
        raise SystemExit(1)


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--draft',action='store_true',help='Ancien extrait IGN, hors livraison')
    ap.add_argument('--local',action='store_true',help='Extrait local en cours de validation')
    ap.add_argument('--test',action='store_true',help='Répertoire de validation')
    ap.add_argument('--resume',action='store_true')
    ap.add_argument('--continue-errors',action='store_true')
    group = ap.add_mutually_exclusive_group()
    group.add_argument('--pilote',action='store_true')
    group.add_argument('--all',action='store_true')
    group.add_argument('--tile',nargs=2,type=int)
    group.add_argument('--box',nargs=4,type=int)
    ap.add_argument('--limit',type=int)
    ap.add_argument('--step',type=float,default=3.85)
    run(ap.parse_args())

