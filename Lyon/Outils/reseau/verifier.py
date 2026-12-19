"""Vérification indépendante des identifiants, sens et cotes du fichier publié."""
from collections import Counter
import argparse,hashlib,json
import numpy as np
import shapely as sh
from collecte import C,D,load,domaine,save
from geometrie import axe,proprietes,inclusion
from navigation import digest,segments
from profils import courbes

def verifier(entier=False):
    a=axe()
    props=proprietes()
    b=a['bounds']
    info=json.loads((C/'statistiques.json').read_bytes())
    if digest()!=info['sha256']:raise ValueError('Empreinte de l’export')
    limits=courbes(props)[1]
    expected={p['cleabs']:i for i,p in enumerate(props)}
    if len(expected)!=len(props):raise ValueError('Tronçons en double')
    raw=set()
    covered=set()
    inverse=0
    d=domaine()
    sh.prepare(d)
    leaves=json.loads((D/'index.json').read_bytes())['keys']
    if (D/'index_liaisons.json').exists():leaves+=json.loads((D/'index_liaisons.json').read_bytes())['keys']
    for key in leaves:
        data=load(key)
        if int(data['numberMatched'])!=int(data['numberReturned']):raise ValueError('Pagination incomplète '+key)
        for f in data['features']:
            p=f['properties']
            k=p['cleabs']
            if k in raw:continue
            raw.add(k)
            if inclusion(p)!='inclus':
                if k in expected:raise ValueError('Accès exclu présent '+k)
                continue
            if k not in expected:
                if d.intersects(sh.geometry.shape(f['geometry'])):raise ValueError('Trou de couverture '+k)
                continue
            i=expected[k]
            covered.add(k)
            sl=slice(*b[i:i+2])
            xy=np.array(f['geometry']['coordinates'])[:,:2]
            if p['sens_de_circulation']=='Sens inverse':
                inverse+=1
                xy=xy[::-1]
            current=a['xy'][sl][a['original'][sl]]
            if xy.shape!=current.shape or np.max(abs(xy-current))>.01:raise ValueError('Ordre ou emprise '+k)
    if covered!=set(expected):raise ValueError('Identifiants sans source')
    print(len(covered),'axes contrôlés contre les données brutes dont',inverse,'sens inverses',flush=True)
    endpoints={}
    used=set()
    grades={}
    flags=Counter()
    max_ds=0.
    with (C/'reseau.json').open('rb') as f:
        for i,(_,r) in enumerate(segments(f)):
            p=props[i]
            k=r['id']
            if k in used or p['cleabs']!=k:raise ValueError('Identifiant '+k)
            used.add(k)
            if r['oneway']!=(p['sens_de_circulation']!='Double sens') or type(r['oneway'])!=bool:raise ValueError('Sens '+k)
            if r['kind']!=p['nature'] or r['bridge']!=(r['level']>0) or r['tunnel']!=(r['level']<0):raise ValueError('Type '+k)
            if not isinstance(r['name'],str) or not 2.2<=r['width']<=36.:raise ValueError('Description '+k)
            xyz=np.array(r['points'])
            if len(xyz)<2 or not (np.isfinite(xyz).all() and (xyz[:,2]>100.).all() and (xyz[:,2]<800.).all()):raise ValueError('Altitude '+k)
            sl=slice(*b[i:i+2])
            if not np.array_equal(a['xy'][sl],xyz[:,:2]):raise ValueError('Géométrie '+k)
            ds=a['ds'][b[i]:b[i+1]-1]
            max_ds=max(max_ds,float(ds.max()))
            grade=abs(np.diff(xyz[:,2]))/ds
            grades[r['kind']]=max(grades.get(r['kind'],0.),float(grade.max()))
            if np.max(abs(np.diff(xyz[:,2]))-limits[i]*ds)>.001:raise ValueError('Pente '+k)
            for vertex,point in ((r['from'],r['points'][0]),(r['to'],r['points'][-1])):
                if endpoints.setdefault(vertex,point)!=point:raise ValueError('Continuité '+k)
            for key in ('oneway','bridge','tunnel','direction_conflict','estimated_z','external','clearance_adjusted'):
                flags[key]+=int(r.get(key,False))
    if used!=covered or len(endpoints)!=info['nodes']:raise ValueError('Graphe incomplet')
    if max_ds>6.002:raise ValueError('Espacement des points')
    cross=json.loads((C/'statistiques-croisements.json').read_bytes())
    if cross['inverted'] or cross['below_250cm']:raise ValueError('Profil en dénivelé')
    control=json.loads((C/'couverture.json').read_bytes())
    if control['communes']!=58 or control['routes_between_municipalities']!=58*57:raise ValueError('Communes')
    checked=0

    if entier:
        # Relit chaque empreinte du catalogue y compris celle du MNT de 5,4 Go.
        for meta in D.glob('*.meta.json'):
            spec=json.loads(meta.read_bytes())
            key=meta.name.removesuffix('.meta.json')
            path=D/('MNT2023_Altitude_50cm.tif' if key=='MNT2023' else (key+'.gz' if key.startswith('rge_') else key+'.geojson.gz'))
            with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
            if actual!=(spec.get('sha256') or spec.get('response_sha256')):raise ValueError('Archive '+path.name)
            checked+=1
    stats=dict(sha256=info['sha256'],checked_sources=checked,roads=len(used),nodes=len(endpoints),
               original_vertices=int(a['original'].sum()),all_vertices=len(a['xy']),inverse_reversed=inverse,
               flags=dict(flags),max_grade=grades,max_step_m=round(max_ds,5),missing_eligible=0,broken_endpoints=0,
               on_disk_bytes=sum(f.stat().st_size for parent in (D,C) for f in parent.rglob('*') if f.is_file()))
    save(C/'verification.json',stats)
    print(stats,flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--integral',action='store_true')
    verifier(parser.parse_args().integral)
