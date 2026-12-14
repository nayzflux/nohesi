"""Associate the offline Lyon heritage register to actual visible game owners.

Requires the same-version output of atlas.py --shapes, the local map JS files,
Node.js with game dependencies, Python 3.11+, NumPy and Shapely 2.1+.
Writes only .geo/atlas/heritage-match.json. No network or browser required.
"""
import argparse
import json
import pickle
import re
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely as geo
from heritage_sources import CACHE, GEO, URLS, WFS, inventory, layer, normalize

ROOT = Path(__file__).resolve().parents[2]
ATLAS = GEO / 'atlas'
TARGET = ATLAS / 'heritage-match.json'

# The atlas stores broad shells, including a few hidden or clipped by the
# renderer. Run the game's actual ownership checks against the current data.
# The additional visibility tests follow architectureSteps() in architecture.js.
_RUNTIME = r"""
import { detailed } from './src/architecture.js'
import { unpack } from './src/lyon.js'
import { stock } from './src/municipal.js'
import { visibleShell } from './src/placement.js'
import { isCampusModel, isCampusShell, addCampusSolids } from './src/campus.js'
import { stationMask, stationFootprint, addStationSolids } from './src/railway-stations.js'
import { rhonePoolKey, addRhonePoolSolids } from './src/rhone-pool.js'
import { drawLugdunum, addLugdunumSolids, isLugdunumFootprint } from './src/lugdunum.js'
import { addFourviereSolids, towerTile } from './src/fourviere.js'
import { addParillySolids, isParillyFootprint } from './src/parilly.js'
import { sportsFootprint, addSportsSolids } from './src/sports.js'
import gardens from './src/map/gardens.js'
import { unzlibSync } from 'fflate'
import theatres from './src/map/lugdunum.js'
import { footprintKey } from './src/facades.js'
import tiles from './src/map/tiles.js'
import renewals from './src/map/renewals.js'
import squares from './src/map/squares.js'
import { replacedOSM } from './src/map/landmark-extra.js'
const hidden=[], parts=[], places={}, volumes={}
const add=(label,rings)=>{ (places[label]??=[]).push(rings) }
for(const name of ['gaules','voraces','rosa','jean']) {
  const plan=gardens[name]
  add('garden:'+name,[(plan.area??plan.court).flatMap(([x,z])=>[x*10,z*10])])
}
const {center,v,t,data}=gardens.souvenir
const bytes=unzlibSync(Uint8Array.from(atob(data),s=>s.charCodeAt(0)))
const xyz=Array.from(new Int16Array(bytes.buffer,bytes.byteOffset,3*v),
                     (n,i)=>center[i%3]*10+n/10)
volumes['garden:souvenir']=[[xyz,Array.from(new Uint16Array(bytes.buffer,bytes.byteOffset+6*v,3*t))]]
// Stage and terraces. The solid collision strips alone omit the orchestra.
const antique={face(a,b,c,d){
  const [x,,z]=a
  const dist=p=>Math.hypot(p.x-x,p.z-z)
  const key=dist(theatres[0])<dist(theatres[1])?'lugdunum:theatre':'lugdunum:odeon'
  const [[verts,ids]]=(volumes[key]??=[[[],[]]])
  const i=verts.length/3
  for(const p of d?[a,b,c,d]:[a,b,c])verts.push(...p.map(v=>v*10))
  ids.push(i,i+1,i+2)
  if(d)ids.push(i,i+2,i+3)
}}
for(const key of Object.keys(tiles).map(Number)) {
  const tile={key,buildings:unpack(tiles[key])[3].concat(renewals[key]??[])}
  // The museum has dedicated entrances and skylights, not an arena.
  if(key===-5002)addLugdunumSolids(tile,rings=>add('lugdunum:museum',rings))
  else drawLugdunum(tile,antique,true)
  addFourviereSolids(tile,rings=>add(key===towerTile?'tower:fourviere':'walk:quatre-vents',rings))
  addParillySolids(tile,rings=>add('tower:parilly',rings))
  const sports=key<0?'sports:gerland':key===6988?'sports:velodrome':'sports:astroballe'
  addSportsSolids(tile,rings=>add(sports,rings))
  for(const index of replacedOSM[key]??[])hidden.push([key,0x1000000+footprintKey(tile.buildings[index][3])])
  const {models,footprints}=stock(tile)
  const station=key===-2996?'station:perrache':key===-3004?'station:saint-paul':'station:part-dieu'
  for(const [,,,rings] of footprints){
    const handle=footprintKey(rings)
    if(isCampusModel(tile,rings)) {
      add('campus:'+key+'/'+handle,rings)
      hidden.push([key,0x1000000+handle])
    } else if(stationFootprint(tile,rings)) {
      add(station,rings)
      hidden.push([key,0x1000000+handle])
    } else if(sportsFootprint(tile,rings)){
      add(sports,rings)
      hidden.push([key,0x1000000+handle])
    } else if(isLugdunumFootprint(tile,rings)||isParillyFootprint(tile,rings)) {
      hidden.push([key,0x1000000+handle])
    }
  }
  for(const [id,[bridge,xyz,indices]] of models.entries()){
    if(bridge || !indices.length)continue
    if(isCampusShell(tile,id,xyz))
      addCampusSolids(tile,rings=>add('campus:'+key+'/city-'+id,rings))
    const mask=stationMask(tile,id,xyz,indices)
    if(mask){
      const replaced=indices.filter((_,i)=>mask[Math.floor(i/3)])
      if(replaced.length) (volumes[station]??=[]).push([xyz,replaced])
    }
    const visible=visibleShell(tile,id,xyz,indices)
    if(!visible.length)hidden.push([key,id])
    else if(visible.length!==indices.length)parts.push([key,id,xyz,visible])
  }
  addStationSolids(tile,rings=>add(station,rings))
  if(key===rhonePoolKey)addRhonePoolSolids(tile,rings=>add('pool:rhone',rings))
}
for(const {id,coords,idx} of detailed) {
  if(id===3)continue
  const label='landmark:'+id
  volumes[label]=[[coords.flat().map(n=>Math.round(n*10)),idx]]
}
for(const key of ['bartholdi','jacobins','bellecour']) {
  const {center:[x,,z],foot}=squares[key]
  add('square:'+key,[foot.flatMap(([u,v])=>[10*x+u/10,10*z+v/10])])
}
console.log(JSON.stringify({hidden,parts,volumes,places}))
"""


@dataclass(frozen=True)
class Owner:
    # Tuple keys address ordinary atlas volumes. Strings identify explicit
    # replacement renderers and do not point at the hidden original shell.
    key: tuple[int,int] | str
    polygon: geo.Geometry
    height: float = 0

    @property
    def dedicated(self):
        return isinstance(self.key,str)


def polys(g):
    if not g.is_valid:
        g = geo.make_valid(g)
    if g.geom_type == 'GeometryCollection':
        return geo.union_all([p for p in g.geoms if p.area])
    return g


def triangles(vertices, indices):
    """Project real triangles instead of filling the courtyard of a block."""
    if not indices:
        return geo.Polygon()
    points = np.asarray(vertices).reshape((-1,3))
    tri = points[np.asarray(indices).reshape((-1,3))]
    plan = tri[:,:,[0,2]]
    u = plan[:,1] - plan[:,0]
    v = plan[:,2] - plan[:,0]
    keep = (np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])>2) & (tri[:,:,1].max(axis=1)>points[:,1].min()+4)
    if not keep.any():
        return geo.Polygon()
    return geo.union_all(geo.polygons(plan[keep]*.1),grid_size=.05)


def runtime():
    data = json.loads(subprocess.check_output(['node','--input-type=module'],
                                             cwd=ROOT, input=_RUNTIME.encode('utf8')))
    retired = {tuple(key) for key in data['hidden']}
    partial = {(tile,idx): triangles(xyz,faces) for tile,idx,xyz,faces in data['parts']}
    places = {}
    for key, meshes in data['volumes'].items():
        places[key]=[triangles(*m) for m in meshes]
    for key, outlines in data['places'].items():
        for rings in outlines:
            first,*holes = [np.asarray(r).reshape((-1,2))*.1 for r in rings]
            places.setdefault(key,[]).append(polys(geo.Polygon(first,holes)))
    dedicated = [Owner(key, polys(geo.union_all(pieces,grid_size=.05)))
                 for key,pieces in sorted(places.items())]
    return retired,partial,[d for d in dedicated if d.polygon.area]


def load_tile(path):
    tile = int(path.stem)
    # This pickle is produced locally by atlas.shape_store, never downloaded.
    return tile, pickle.loads(path.read_bytes())


def owners():
    paths=sorted((ATLAS/'buildings').glob('*.pkl'))
    if not paths:
        raise FileNotFoundError('Run python scripts/geo/atlas.py --shapes first')
    with ThreadPoolExecutor(max_workers=6) as pool:
        future = pool.submit(runtime)
        tiles = list(pool.map(load_tile,paths))
        retired, partial, dedicated = future.result()
    result=[]
    for tile,records in tiles:
        for index,(shape,low,top) in sorted(records.items()):
            key = tile,int(index)
            if key in retired:
                continue
            g = partial.get(key,shape)
            if g.area:
                result.append(Owner(key,polys(g) if g.geom_type=='GeometryCollection' else g,
                                    (top-(low or 0))*.1))
    print(len(result),'ordinary shells,',len(retired),'hidden,',len(partial),'trimmed or replaced,',
          len(dedicated),'dedicated parts',flush=True)
    return result+dedicated


def record(site,relation,confidence,basis,models=(),parts=(),dedicated=(),coverage=None):
    return dict(id=site['id'], relation=relation, confidence=round(float(confidence),3),
                basis=basis, models=sorted(models), parts=sorted(parts), dedicated=sorted(dedicated),
                coverage=round(min(float(coverage),1),4) if coverage is not None else None)


# Monument listings include paintings, fragments, open squares and
# archaeological strata. Their location alone does not identify a building.
def outside(site):
    name = normalize(site['name'])
    return (site['type'] in {'Égout','Parc','Jardin','Mur','Monument','Fontaine','Monument aux morts',
                             'Site archéologique','Ruines','Aqueduc','Secteur urbain'}
            or name.startswith(('statue ','fontaine ','monument aux ','calvaire ','mur romain ',
                                'edifice antique ','vestige sirene ','terrains autour du site ',
                                'portail du chateau ','vieux lyon')))


def safe_distance(p,g):
    # Positive in the street or courtyard, negative inside the envelope.
    return -p.distance(g.boundary) if g.covers(p) else p.distance(g)


def street_index():
    roads = json.loads((ATLAS/'base.json').read_bytes())['streets']
    return geo.STRtree([geo.LineString(np.asarray(s[2:]).reshape((-1,2))) for s in roads if len(s)>4])


def context_files():
    CACHE.mkdir(parents=True,exist_ok=True)
    needed={'address.json':URLS['address.json'],'pip.json':WFS+'plu_h_opposable.plupatrim'}
    for name,url in needed.items():
        target=CACHE/name
        if target.exists():
            continue
        staging=target.with_suffix('.tmp')
        subprocess.run(['curl.exe' if sys.platform=='win32' else 'curl','-fsSL','--compressed',
                        '--retry','2','--max-time','180',url,'-o',str(staging)],check=True)
        staging.replace(target)


# POP names a former access road and a duplicate number. Use both current
# metropolitan identifiers, after checking the number, street and district.
# The two entrances to the annex lie in OSM way/439626401 (Sainte-Marie).
ENTRANCES={
    'acr:ACR0000138':(
        ('4 montee saint barthelemy','4 montee saint barthelemy','189909'),
        ('29 chemin de montauban','29 rue de montauban','19043'),
    )
}


def addresses():
    sys.path.insert(0,str(GEO/'lib'))
    numbers = defaultdict(list)
    reviewed = {ref for pairs in ENTRANCES.values() for _,_,ref in pairs}
    for a,p in layer('address'):
        label = normalize(a['numero']+' '+a['voie'])
        numbers[(a['inseecommune'],label)].append(p)
        ref=str(a['identifiant'])
        if ref in reviewed:
            numbers[(a['inseecommune'],label,ref)].append(p)
    return {k:v[0] for k,v in numbers.items() if len(v)==1}


def perimeters():
    # Confirm the identifier, title and proximity. A PIP can refer to an
    # unrelated quarter surrounding a listed building (e.g. Perrache).
    paired={
        'Cité-jardin de Gerland':('acr:ACR0000142','gerland'),
        'Cité Tony Garnier':('acr:ACR0000147','tony garnier'),
        'La Perralière':('acr:ACR0000162','peraliere')
    }
    out={}
    for data,g in layer('pip'):
        if data['nom'] in paired:
            ref,token=paired[data['nom']]
            if ref in out:
                raise ValueError(f'Ambiguous PIP {data["nom"]}')
            out[ref]=(token,'pip:'+str(data['gid']),g)
    if len(out)!=len(paired):
        raise ValueError('Missing PIP, review current published names')
    return out


def numbers_in(address):
    """Only house numbers explicitly listed. No guessed intermediate range."""
    for clause in address.split(';'):
        match=re.match(r'^\s*(\d+(?:(?:,\s*|-)\d+)*)\s+(.+)$',clause)
        if match:
            nums,street=match.groups()
            for number in re.findall(r'\d+',nums):
                yield normalize(number+' '+street)


def words(name):
    # A rare shared name is evidence for an institution in a courtyard.
    common = {'eglise','theatre','chapelle','ville','lyon','villeurbanne','immeuble','maison',
              'musee','hotel','ancienne','ancien','bibliotheque','saint','sainte','universite',
              'domestique','batiment','centre','ecole','edifice','institution','residence'}
    return {s for s in normalize(name).split() if len(s)>4 and s not in common}


# These are custom additions to an existing shell or court, not replacements.
# Never let the garden suppress walls around the void. Never assign the museum
# skylights to the much larger protected archaeological grounds that cover them.
ADDITIONS={
    'garden:voraces':'ac1:AC1-172014607-1907198763-1',
    'lugdunum:museum':'osm:way/88526510',
}


class Matcher:
    def __init__(self,objects,streets=None,numbers=None,districts=None):
        self.items = objects
        self.tree = geo.STRtree([o.polygon for o in objects])
        self.streets = streets
        self.numbers = numbers or {}
        self.districts = districts or {}
        self.named_sites = []
        self.names = defaultdict(set)
        self.protected = defaultdict(set)
        self.addressed = defaultdict(set)

    def matches(self,sites):
        # First use surveyed areas. Only then consult their names and listed
        # numbers as independent evidence for a point. Pins never vote for pins.
        output = {}
        for site in sites:
            if site['geometry'].area:
                result = self.area(site)
                output[site['id']] = result
                if result['coverage'] and result['coverage']>.42:
                    self.named_sites.append((site,result))
                    for key in result['models']+result['dedicated']:
                        self.names[key].update(words(site['name']))
                        self.protected[key].update(s for s in site['sources'] if s.startswith('mh:'))
                        if site['address']:
                            self.addressed[key].add(normalize(site['address'].split(';')[0]))
        return [output[row['id']] if row['id'] in output else self.pin(row) for row in sites]

    def group(self,site):
        """Retain surveyed residential towers and bars inside a named complex.

        A point on a district does not designate the closest house. For
        explicitly named buildings use their own matched polygons instead.
        """
        name=normalize(site['name'])
        point=site['geometry']
        area=self.districts.get(site['id'])
        if area:
            token,context,boundary=area
            if token not in name or boundary.distance(point)>3:
                raise ValueError('Outdated district reference '+site['id'])
            models=[]
            for j in self.tree.query(boundary):
                o=self.items[j]
                p=o.polygon
                if not o.dedicated and o.height>=12.5 and p.area>=100 and p.intersection(boundary).area>=.90*p.area:
                    models.append(o.key)
            if models:
                result=record(site,'complex',.79,'district',models)
                result['context']=context
                return result
        if site['type']!='Secteur urbain':
            return
        models,parts,dedicated,context=set(),set(),set(),[]
        for alias,hit in self.named_sites:
            if alias['insee']!=site['insee'] or point.distance(alias['geometry'])>800:
                continue
            label=normalize(alias['name'].split(' - ')[0])
            if len(label)<11 or ' '+label+' ' not in ' '+name+' ':
                continue
            models.update(hit['models'])
            parts.update(hit['parts'])
            dedicated.update(hit['dedicated'])
            context.append(alias['id'])
        if context:
            result=record(site,'complex',.81,'named-members',models,parts-models,dedicated)
            result['members']=sorted(context)
            return result

    def by_number(self,site):
        """Check registered addresses separately from potentially shifted POP points."""
        point=site['geometry']
        votes=defaultdict(set)
        evidence=set()
        reviewed={a:(b,ref) for a,b,ref in ENTRANCES.get(site['id'],())}
        for address in numbers_in(site['address']):
            key=reviewed.get(address,(address,))
            entry=self.numbers.get((site['insee'],*key))
            if entry is None or point.distance(entry)>(200 if address in reviewed else 150):
                continue
            hits=[]
            for i in self.tree.query(entry,predicate='intersects'):
                o=self.items[i]
                if o.dedicated or (o.height>=4 and o.polygon.area>=60):
                    hits.append(o)
            if len(hits)!=1:
                continue
            obj=hits[0]
            votes[obj].add(address)
            if (address in self.addressed[obj.key] or words(site['name']) & self.names[obj.key]):
                evidence.add(obj.key)
        if not votes:
            return
        if reviewed:
            # Two addresses from different streets must independently
            # identify the same wing. Do not extrapolate to the whole school.
            if len(votes)!=1 or not reviewed.keys()<=next(iter(votes.values())):
                return
            o=next(iter(votes))
            if o.dedicated or safe_distance(point,o.polygon)>100:
                return
            result=record(site,'near',.79,'confirmed-address',parts=[o.key])
            result['distance']=round(safe_distance(point,o.polygon),2)
            result['anchors']=len(reviewed)
            result['addressRefs']=['address:'+ref for _,ref in reviewed.values()]
            return result
        # A labelled development listing specific street numbers on several
        # streets can be confirmed across multiple separate building owners.
        addresses=set().union(*votes.values())
        streets={a.split(' ',1)[1] for a in addresses}
        if len(addresses)>=4 and len(streets)>=2:
            selected=[o.key for o,n in votes.items() if len(n)>=2 and not o.dedicated]
            if selected:
                result=record(site,'complex',.87,'multiple-addresses',selected)
                result['anchors']=sum(len(n) for o,n in votes.items() if o.key in selected)
                return result
        if site['type']=='Secteur urbain' or len(votes)>1:
            return
        o=next(iter(votes))
        dist=safe_distance(point,o.polygon)
        if dist>35 or dist<=0:
            return
        supported=o.key in evidence or len(votes[o])>=2
        if not supported:
            if not site['name'].startswith('Immeuble ') or dist<9:
                return
            if len(self.tree.query(point,predicate='intersects')):
                return
        complete=supported and not o.dedicated and o.polygon.area<=3000
        result=record(site,'near',.86 if supported else .62,
                      'confirmed-address' if supported else 'address-offset',
                      models=[o.key] if complete else [],
                      parts=[] if complete or o.dedicated else [o.key],
                      dedicated=[o.key] if o.dedicated else [])
        result['distance']=round(dist,2)
        result['anchors']=len(votes[o])
        return result

    def area(self,site):
        g=site['geometry']
        area=g.area
        special=outside(site)
        options=[]
        for i in self.tree.query(g):
            o=self.items[i]
            if o.key in ADDITIONS:
                continue
            p=o.polygon
            if not o.dedicated and (o.height<2.2 or p.area<7):
                continue
            cut=p.intersection(g)
            amount=cut.area
            if amount<.75:
                continue
            share=amount/area
            inside=amount/p.area
            if special and not o.dedicated and min(inside,share)<.76:
                continue
            # A survey may outline a parcel with several wings, isolate
            # one doorway, or include only the facade band. Ignore slivers
            # clipped from the edges of unrelated buildings and tiny sheds.
            if inside>=.68 and (share>=.09 or amount>=min(125,max(20,.018*area))):
                kind='model'
            elif inside>=.53 and share>=.53 and amount>=8:
                kind='model'
            elif share>=.64 or (share>=.23 and inside>=.12 and amount>=12):
                kind='part'
            else:
                continue
            if o.dedicated:
                # The dedicated form may itself be one small chapel
                # inside a much larger estate, or one of four turrets.
                if (share<.5 and inside<.56) or (area<4 and inside<.1):
                    continue
                kind='dedicated'
            elif area<8 or 2*area/max(.01,g.length)<.75:
                kind='part'
            priority=(kind=='dedicated',kind=='model',inside+share,amount,str(o.key))
            options.append((priority,kind,o,share,inside,cut))
        if not options:
            return record(site,'unmatched',0,'open-site' if special else 'no-overlap',coverage=0)
        options.sort(key=lambda t:t[0],reverse=True)
        models, parts, dedicated = [], [], []
        seen=geo.Polygon()
        for _,kind,o,share,inside,cut in options:
            # One owner per actual patch of ground. This also handles a
            # dedicated tower carried on a bigger mixed-use podium.
            if not seen.is_empty:
                new_area=cut.difference(seen).area
                if new_area<.7 or new_area<cut.area*.4:
                    continue
            if kind=='dedicated':
                dedicated.append(o.key)
            elif kind=='model':
                models.append(o.key)
            else:
                parts.append(o.key)
            seen=seen.union(cut)
        fraction=seen.area/area
        if not (models or dedicated or parts):
            return record(site,'unmatched',0,'no-overlap',coverage=0)
        # Saint-Paul's secondary clock and entrance renderer supplements
        # landmark 128; neither is an editable part of its former shell.
        if 'landmark:128' in dedicated and 'station:saint-paul' not in dedicated:
            dedicated.append('station:saint-paul')
        count=len(models)+len(dedicated)+len(parts)
        relation='complex' if count>1 else 'overlap'
        confidence=.48+.51*min(1,fraction)
        if not models and not dedicated:
            confidence=min(confidence,.73)
        basis='partial-shell' if not (models or dedicated) else 'intersect'
        return record(site,relation,confidence,basis,models,parts,dedicated,fraction)

    def crosses(self,a,b):
        if self.streets is None or a.distance(b)<.5:
            return False
        return bool(len(self.streets.query(geo.LineString([a,b]),predicate='intersects')))

    def pin(self,site):
        point=site['geometry']
        if site['id'].startswith('acr:'):
            hit=self.group(site) or self.by_number(site)
            if hit:
                return hit
        special=outside(site)
        address=normalize(site['address'].split(';')[0])
        entry=self.numbers.get((site['insee'],address))
        names=words(site['name'])
        protected={s for s in site['sources'] if s.startswith('mh:')}
        options=[]
        rejected=False
        for i in self.tree.query(point,predicate='dwithin',distance=9):
            o=self.items[i]
            if o.key in ADDITIONS:
                continue
            p=o.polygon
            if special and not (o.dedicated and o.key.startswith('square:')):
                continue
            if not o.dedicated and (o.height<2.4 or p.area<22):
                continue
            dist=safe_distance(point,p)
            if protected and self.protected[o.key] and protected.isdisjoint(self.protected[o.key]):
                rejected=True
                continue
            if dist>0:
                target=geo.Point(geo.shortest_line(point,p).coords[-1])
                if self.crosses(point,target):
                    rejected=True
                    continue
            name=bool(names & self.names[o.key])
            exact=bool(address and address in self.addressed[o.key])
            door=entry is not None and entry.distance(p)<.95 and point.distance(entry)<45
            if entry is not None and entry.distance(p)>7 and not name:
                rejected=True
                continue
            if dist>(9 if name else 6 if door or exact else 2.5):
                continue
            # A matching number or institution takes precedence over a few
            # centimetres of misalignment along a shared party wall.
            score=(3 if name else 0)+(3 if exact or door else 0)-max(dist,-1.5)
            options.append((score,dist,o,name,exact or door))
        if not options:
            if rejected:
                return record(site,'ambiguous',0,'conflict')
            return record(site,'unmatched',0,'open-site' if special else 'no-nearby-model')
        options.sort(key=lambda t:(-t[0],not t[2].dedicated,t[1],str(t[2].key)))
        score,distance,obj,named,verified=options[0]
        # A cultural activity pinned just inside the facade of a bespoke
        # landmark can belong to the adjoining passage. A two-metre margin
        # alone does not establish that the landmark depicts the activity.
        if (obj.dedicated and obj.key.startswith('landmark:') and distance>-2
                and not (named or verified)):
            return record(site,'ambiguous',0,'unverified-frontage')
        if len(options)>1:
            _,other_dist,other,*_=options[1]
            margin=score-options[1][0]
            # Substantial overlap between the bespoke landmark and its old
            # site on a common podium is expected. Never repaint the podium.
            if obj.dedicated and not other.dedicated and distance<=0 and other_dist<=0:
                footprint=obj.polygon.intersection(other.polygon).area
                if footprint/min(obj.polygon.area,other.polygon.area)>.65:
                    margin=2.
            if margin<(1.75 if distance>0 else .7):
                return record(site,'ambiguous',0,'multiple-candidates')
        if distance>0:
            basis='named-neighbour' if named else 'address-neighbour' if verified else 'isolated-neighbour'
            confidence=.76 if named or verified else .56
        else:
            basis='address-interior' if verified else 'named-interior' if named else 'interior'
            confidence=.92 if verified or named else .84 if distance<-.45 else .71
        # A cultural activity in a huge mall cannot own the whole site.
        whole = distance<=0 and obj.polygon.area<=3000 and confidence>=.7
        result=record(site,'near' if distance>0 else 'contains',confidence,basis,
                      models=[obj.key] if whole and not obj.dedicated else [],
                      parts=[obj.key] if not whole and not obj.dedicated else [],
                      dedicated=[obj.key] if obj.dedicated else [])
        result['distance']=round(distance,2)
        return result


def covered_slots(shape,walls):
    """Keep long supported stretches, never the entire municipal block.

    The centreline is a quantised wall (decimetres). Allow a small
    planimetric error, but require a facade-width belt on the site itself.
    """
    inside=shape.buffer(.32,join_style='mitre')
    slots=[]
    for slot,_,x,z,X,Z in walls:
        line=geo.LineString([(x*.1,z*.1),(X*.1,Z*.1)])
        length=line.length
        if length<1.2 or line.intersection(inside).length<.85*length:
            continue
        belt=line.buffer(.5,cap_style='flat')
        if belt.intersection(shape).area>=.30*length:
            slots.append(int(slot))
    return sorted(set(slots))


def courtyard(site,candidates):
    """Some registrations delineate the common court, not the roofs.

    Verify the surrounding walls together. An isolated neighbouring facade
    along a single edge cannot authenticate an enclosed court.
    """
    g=site['geometry']
    parts=[]
    fronts=[]
    patches=[]
    for owner,walls in candidates:
        slots=covered_slots(g,walls)
        if not slots:
            continue
        parts.append(owner.key)
        patches.append(owner.polygon.intersection(g))
        for slot,_,x,z,X,Z in walls:
            if slot in slots:
                fronts.append(geo.LineString([(x*.1,z*.1),(X*.1,Z*.1)]))
    if len(parts)<2:
        return
    border=g.boundary.intersection(geo.union_all(fronts).buffer(1)).length/g.length
    fraction=geo.union_all(patches).area/g.area
    if border<.65 or fraction<.08:
        return
    hit=record(site,'complex',.7,'courtyard',parts=parts,coverage=fraction)
    hit['perimeter']=round(border,4)
    return hit


def wall_matches(rows,sites,matcher):
    needed=defaultdict(list)
    additions={ADDITIONS[o.key]:o for o in matcher.items if o.key in ADDITIONS}
    for row,site in zip(rows,sites):
        row['walls']=[]
        g=site['geometry']
        if not g.area:
            continue
        if row['relation']=='unmatched' and 'cour commune' in site['type']:
            candidates=[]
            cache={}
            for i in matcher.tree.query(g):
                o=matcher.items[i]
                if o.dedicated or o.height<4 or o.polygon.intersection(g).area<2:
                    continue
                tile,idx=o.key
                if tile not in cache:
                    cache[tile]=pickle.loads((ATLAS/'walls'/f'{tile}.pkl').read_bytes())
                candidates.append((o,cache[tile].get(idx,[])))
            row.update(courtyard(site,candidates) or {})
        addition=additions.get(site['id'])
        if addition:
            share=g.intersection(addition.polygon).area/addition.polygon.area
            if share<.85 or not row['confidence']:
                raise ValueError(f'Check custom additions at {site["id"]}')
            row['dedicated'].append(addition.key)
            row['intervention']=round(share,4)
        for tile,idx in row['parts']:
            needed[tile].append((idx,row,g))
    for tile,claims in sorted(needed.items()):
        file=ATLAS/'walls'/f'{tile}.pkl'
        if not file.exists():
            raise FileNotFoundError('Run python scripts/geo/atlas.py --proposals first')
        raw=pickle.loads(file.read_bytes())
        for idx,row,g in claims:
            ids=covered_slots(g,raw.get(idx,[]))
            if ids:
                row['walls'].append([tile,idx,ids])


def audit(rows,sites,objects):
    keys={o.key for o in objects}
    if len(keys)!=len(objects):
        raise ValueError('Non-unique atlas keys')
    assert len(rows)==len(sites)
    for result,site in zip(rows,sites):
        assert result['id']==site['id']
        claims=result['models']+result['parts']+result['dedicated']
        assert len(set(claims))==len(claims)
        assert all(key in keys for key in claims), (result['id'],claims)
        assert bool(claims)==(result['confidence']>0)
        assert bool(claims)==(result['relation'] not in ('ambiguous','unmatched'))
        assert 0<=result['confidence']<=1
        if site['geometry'].geom_type=='Point':
            assert result['coverage'] is None
        else:
            assert 0<=result['coverage']<=1
        for t,k,slots in result['walls']:
            assert (t,k) in result['parts'] and slots and slots==sorted(set(slots))
            assert site['geometry'].area
    print(Counter(r['relation'] for r in rows))
    for k in ('models','parts','dedicated'):
        print(k,sum(bool(r[k]) for r in rows),'sites,',len({q for r in rows for q in r[k]}),'owners')
    print('Pins',Counter(r['basis'] for r in rows if r['coverage'] is None))
    print('Polygons',Counter(r['basis'] for r in rows if r['coverage'] is not None))
    facets={(t,k,n) for r in rows for t,k,slots in r['walls'] for n in slots}
    print(len(facets),'partial wall slots on',sum(bool(r['walls']) for r in rows),'sites')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-context',action='store_true',help='Skip WFS address and precinct confirmations')
    parser.add_argument('--fetch-context',action='store_true',help='Download missing municipal address and PLU-H files')
    args=parser.parse_args()
    if args.fetch_context:
        context_files()
    sites=list(inventory())
    objects=owners()
    numbers,areas=(None,None) if args.no_context else (addresses(),perimeters())
    matcher=Matcher(objects,street_index(),numbers,areas)
    rows=matcher.matches(sites)
    wall_matches(rows,sites,matcher)
    audit(rows,sites,objects)
    TARGET.write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
    print(TARGET,TARGET.stat().st_size)


if __name__=='__main__':
    main()
