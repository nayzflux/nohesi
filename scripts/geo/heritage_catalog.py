"""Cross the official inventory with the geometry present in the game.

A monument is a model. A listed site is a public record, which may instead
describe an ensemble, one gate, an interior or the grounds of a lost building.
These lists deliberately do not share a denominator.
"""
import base64
import csv
from functools import cache
import json
from pathlib import Path
import subprocess
import zlib

from facade_common import ROOT
from districts import districts,name,LYON
from heritage_sources import inventory
import numpy as np
import shapely as geo

HERE = Path(__file__).parent
CACHE = ROOT/'.geo'/'atlas'

# Read marker positions from the actual surveyed JS plans. Do not copy
# independently rounded positions into Atlas or treat each chair as a site.
_PLANS = r"""
import gardens from './src/map/gardens.js'
import park from './src/map/squares-garden.js'
import squares from './src/map/squares.js'
import {tower,walk} from './src/map/fourviere.js'
import {gerland,astroballe,velodrome} from './src/map/sports.js'
import parilly from './src/map/parilly.js'
import lugdunum from './src/map/lugdunum.js'
import campus from './src/map/campus-owners.js'
import extra from './src/map/campus-extra.js'
const result={}, tileOwners=[]
const xy=p=>[p.x,p.z]
const xz=({center:[x,,z]})=>[x,z]
const centre=points=>[0,1].map(i=>{
  const c=points.map(p=>p[i])
  return (Math.min(...c)+Math.max(...c))/2
})
for(const name of ['bartholdi','jacobins','bellecour'])result['square:'+name]=xz(squares[name])
for(const [name,plan] of Object.entries(gardens))
  result['garden:'+name]=plan.center?xz(plan):centre(plan.area??plan.court)
for(const [name,plan] of Object.entries({gerland,astroballe,velodrome}))
  result['sports:'+name]=xy(plan)
result['tower:fourviere']=tower.origin
result['walk:quatre-vents']=walk.origin
result['tower:parilly']=xy(parilly)
result['park:curiosites']=centre(park.platform)
result['lugdunum:theatre']=xy(lugdunum[0])
result['lugdunum:odeon']=xy(lugdunum[1])
for(const table of [campus,extra])for(const [tile,keys] of Object.entries(table))
  for(const key of keys)tileOwners.push(tile+'/'+key)
console.log(JSON.stringify({result,tileOwners}))
"""

_TITLES={
    'square:bartholdi': ('Place', 'Terreaux · fontaine Bartholdi et terrasses'),
    'square:jacobins': ('Place', 'Place des Jacobins · fontaine'),
    'square:bellecour': ('Place', 'Place Bellecour · statue équestre de Louis XIV'),
    'garden:gaules': ('Jardin et vestiges', 'Amphithéâtre des Trois Gaules'),
    'garden:voraces': ('Jardin et vestiges', 'Cour des Voraces · escalier et traboule'),
    'garden:jean': ('Jardin et vestiges', 'Jardin archéologique Saint-Jean · groupe épiscopal'),
    'garden:rosa': ('Jardin et vestiges', 'Jardin Rosa Mir'),
    'garden:souvenir': ('Jardin et vestiges', 'Monument aux morts de l’île du Souvenir'),
    'sports:gerland': ('Sport', 'Stade de Gerland'),
    'sports:astroballe': ('Sport', 'Astroballe'),
    'sports:velodrome': ('Sport', 'Vélodrome Georges-Préveral'),
    'tower:fourviere': ('Ouvrage', 'Tour métallique de Fourvière'),
    'walk:quatre-vents': ('Ouvrage', 'Passerelle des Quatre-Vents · Fourvière'),
    'tower:parilly': ('Ouvrage', 'Château d’eau de Bron · parc de Parilly'),
    'park:curiosites': ('Parc', 'Jardin des Curiosités · belvédère et chaises'),
    'lugdunum:theatre': ('Lugdunum', 'Grand théâtre antique de Fourvière'),
    'lugdunum:odeon': ('Lugdunum', 'Odéon antique de Fourvière'),
    'lugdunum:museum': ('Lugdunum', 'Musée gallo-romain · entrée et canons à lumière'),
}

# Station and pool datums in railway-stations.js and rhone-pool.js. The
# near entrance at Saint-Paul is distinct from its original monument 128.
_FIXED={
    'station:perrache': ('Gare', 'Gare de Lyon-Perrache', -716.5,1006.7),
    'station:part-dieu': ('Gare', 'Gare de Lyon-Part-Dieu', 2008,-310),
    'station:saint-paul': ('Gare', 'Gare de Lyon-Saint-Paul · fronton et horloge', -523.78,-925.43),
    'pool:rhone': ('Équipement', 'Piscine du Rhône · Centre nautique Tony-Bertrand', 323,460),
}

_RENDER={
    'landmark':'landmark', 'campus':'campus', 'station':'railway-stations', 'pool':'rhone-pool',
    'sports':'sports', 'tower':'fourviere','walk':'fourviere','garden':'gardens',
    'square':'squares','park':'squares-garden','lugdunum':'lugdunum',
}

# Additional OSM landmarks checked against the *same* local extract as
# heritage_sources, independent of the 1,705 selected inventory sites.
_EXTERNAL={
    'landmark:69':'osm:way/69284058', 'landmark:300':'osm:way/258180541',
    'landmark:1404':'osm:way/125802881', 'landmark:1406':'osm:way/926303377',
    'sports:velodrome':'osm:way/157099912', 'walk:quatre-vents':'osm:node/1051082267',
    'tower:parilly':'osm:way/124814295', 'park:curiosites':'osm:way/40551161',
}


@cache
def plans():
    data=json.loads(subprocess.check_output(['node','--input-type=module'],
                                            cwd=ROOT,input=_PLANS.encode()))
    # First jamb on the museum's street wall in src/lugdunum.js.
    data['result']['lugdunum:museum']=[-1038,-295]
    if data['result'].keys()!=_TITLES.keys():
        raise ValueError('Update the list of surveyed sites in heritage_catalog.py')
    return data


@cache
def campus():
    rows=json.loads((HERE/'campus-names.json').read_text('utf8'))
    keys=[key for *_,owners,ref in rows for key in owners]
    if sorted(keys)!=sorted([*plans()['tileOwners'],'9989/city-1']) or len(keys)!=len(set(keys)):
        raise ValueError('Check La Doua ownership in campus-names.json')
    return rows


def region(x,z):
    for code,p in districts().items():
        if geo.intersects_xy(p,x,z):
            return code
    return ''


def label(code):
    if not code:
        return 'Bord de carte'
    return ('Lyon '+code[-1]+('er' if code[-1]=='1' else 'e')) if code in LYON else name(code)


def dedicated():
    titles = json.loads((HERE/'landmark-names.json').read_text('utf8'))
    manifest = (ROOT/'src/map/landmark.js').read_text('utf8')
    ids = set(json.JSONDecoder().raw_decode(manifest,manifest.index('{'))[0])
    coords = {}
    for stem in ('monuments','landmark-extra'):
        js = (ROOT/f'src/map/{stem}.js').read_text('utf8')
        for k,xyz,_ in json.loads(zlib.decompress(base64.b64decode(js.split('"')[1]))):
            points = np.asarray(xyz).reshape(-1,3)
            x,_,z = (points.min(0)+points.max(0))/20
            coords[str(k)] = x,z
    if ids!=titles.keys() or not ids<=coords.keys():
        raise ValueError(f'Update landmark-names.json. Missing {ids-titles.keys()}, obsolete {titles.keys()-ids}')
    for k,title in titles.items():
        x,z = coords[k]
        yield title,'Monument',x,z,'landmark:'+k
    for uid,(kind,title,x,z) in _FIXED.items():
        yield title,kind,x,z,uid
    for title,x,z,slug,_,_ in campus():
        yield title,'La Doua',x,z,'campus:'+slug
    for uid,(kind,title) in _TITLES.items():
        x,z=plans()['result'][uid]
        yield title,kind,x,z,uid


# A production shortlist by district, not a claim about architectural merit.
# One goal per site. Record names and coordinates always come from inventory().
PRIORITIES={
    'osm:way/512708363':'Contours du fort et liaison avec le relief',
    'ac1:AC1-172014607-1907198820-1':'Portail et baies de la synagogue côté quai',
    'osm:way/188157107':'Façades et cours des hôtels du musée',
    'osm:way/642176635':'Volumes de la tour et rythme des balcons',
    'osm:way/1050637866':'Silhouette de To-Lyon depuis la gare',
    'osm:way/643312834':'Tour et raccord au socle',
    'osm:way/252758400':'Murs et entrée du mémorial',
    'osm:way/109692869':'Façade et entrée du théâtre',
    'osm:way/90109533':'Toit et baies de la villa',
    'ac1:AC1-172014607-1907198908-1':'Raccord du palais Saint-Jean à la cathédrale',
    'osm:way/136200147':'Volumes et décor de la Manécanterie',
    'acr:ACR0000138':'Délimitation des ailes et des cheminements',
    'acr:ACR0000141':'Couronnement et travées d’angle du Palais de Flore',
    'plu:69386_32':'Ailes du lycée et façades le long des rues',
    'garefer:819':'Emprise des quais et des accès à Jean Macé',
    'acr:ACR0000142':'Répétition des bâtiments et cours communes',
    'osm:way/210044368':'Pavillons et allées de l’hôpital',
    'acr:ACR0000147':'Rythme des îlots et murs peints à vérifier',
    'osm:way/68896684':'Couronnement de la tour de la Duchère',
    'garefer:3228':'Quais et entrées de Gorge-de-Loup',
    'mairie:3454':'Entrée et silhouette de la mairie',
    'acr:ACR0000160':'Gradins des Gratte-Ciel et ensembles nommés du label',
}


def sources_for(models):
    """Reverse index for the atlas, retaining the renderer's original ids."""
    mapped={'campus:'+slug:['campus:'+owner for owner in keys] for _,_,_,slug,keys,_ in campus()}
    external=_EXTERNAL|{'campus:'+slug:ref for _,_,_,slug,_,ref in campus()}
    links={}
    aliases={}
    for *_,uid in models:
        module='parilly' if uid=='tower:parilly' else _RENDER[uid.split(':')[0]]
        src='src/'+module+'.js'
        if uid in links or not (ROOT/src).is_file():
            raise ValueError(f'Check {uid} in {src}')
        owners=mapped.get(uid,[uid])
        links[uid]={'renderer':src,'owners':owners,'sites':[]}
        if uid in external:
            links[uid]['external']=external[uid]
        for owner in owners:
            if owner in aliases:
                raise ValueError(f'Duplicate ownership of {owner}')
            aliases[owner]=uid
    return links,aliases


def catalogue(data):
    lookup = {(r[2],r[3]):r for r in data}
    pairs = json.loads((CACHE/'heritage-match.json').read_text('utf8'))
    model = {r['id']:r for r in pairs}
    special,sites = [],[]
    for title,kind,x,z,uid in dedicated():
        special.append([round(x),round(z),title,label(region(x,z)),kind,uid])
    links,aliases=sources_for(special)
    remaining=set(PRIORITIES)
    priorities=[]
    for row in inventory():
        match = model[row['id']]
        p = row['geometry'].representative_point()
        x,z = round(p.x),round(p.y)
        # Keep the jurisdiction of the surveyed record. Rounding the pin
        # to metres can put an entrance on the wrong side of a boundary.
        area = label(row['insee'])
        coords = match['models']
        # A partial assignment must not inherit the measurements or
        # additional windows belonging to a neighbouring protected site.
        tracked = [lookup[tuple(pair)] for pair in coords if tuple(pair) in lookup]
        views = sum(r[5]>0 for r in tracked)
        applied = sum(r[8]>0 for r in tracked)
        state = ('Dédié' if match['dedicated'] else
                 'Partiel' if not coords and match['parts'] else
                 'À vérifier' if not coords else
                 'Façade mesurée' if applied else 'Géométrie')
        title = row['name'] or row['address'] or row['type']
        # A school can be split over several shells. Expose one searchable
        # atlas entry while preserving their measured ownership in links.
        ids=sorted({aliases[owner] for owner in match['dedicated']})
        for uid in ids:
            links[uid]['sites'].append(row['id'])
        if row['id'] in PRIORITIES:
            remaining.remove(row['id'])
            if not ids:
                priorities.append(dict(id=row['id'],index=len(sites),name=title,area=area,
                                       tier=2 if applied else 1,state=state,
                                       reason=PRIORITIES[row['id']],sources=row['sources']))
        sites.append([x,z,title,area,row['type'],row['address'],state,len(coords),views,applied,
                      row['sources'],ids,coords,len(match['parts']),match['relation'],row['id']])
    if len(model)!=len(sites) or len(pairs)!=len(model):
        raise ValueError('Stale heritage association')
    if remaining:
        raise ValueError(f'Review outdated priority identifiers: {sorted(remaining)}')
    return {'models':special,'sites':sites,'modelSources':links,
            'priorities':sorted(priorities,key=lambda p:(p['tier'],p['area'],p['name']))}


def write_csv(rows,path):
    with open(path,'w',encoding='utf-8-sig',newline='') as out:
        w = csv.writer(out,delimiter=';')
        w.writerow(['Nom ou référence','Secteur','Catégorie','Adresse','Traitement',
                    'Volumes associés','Avec analyse photo','Avec ouvertures en jeu',
                    'Emprises partielles','Références','Modèles dédiés','X (m)','Z (m)'])
        for x,z,title,region,group,address,state,n,seen,placed,refs,extra,_,parts,*_ in rows:
            values = [title,region,group,address,state,n,seen,placed,parts,', '.join(refs),', '.join(extra),x,z]
            # Do not let spreadsheet applications treat source labels as formulas.
            w.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
                        for v in values])


if __name__=='__main__':
    import sys
    import pickle
    from collections import Counter
    version = sys.argv[1]
    result = catalogue(pickle.loads((CACHE/(version+'-objects.pkl')).read_bytes())[0])
    path = Path(sys.argv[2]) if len(sys.argv)>2 else CACHE/('inventory-'+version+'.csv')
    write_csv(result['sites'],path)
    print(path,len(result['models']),len(result['sites']),dict(Counter(r[6] for r in result['sites'])))
    for item in result['priorities']:
        print(item['tier'],item['area'],item['name'],item['id'],item['state'],item['reason'],sep=' · ')
