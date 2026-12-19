"""Reprise des chaussées quand le MNT est étendu ou révisé localement."""
from __future__ import annotations
from generer import *


def update(names):
    manifest = CACHE/'index.json'
    data = json.loads(manifest.read_bytes())
    version_tag = version(DEFAULT)
    if not data['complete'] or data['version']!=version_tag:
        raise ValueError('Révision régionale différente, régénérer le lot')
    graph=Network(DEFAULT)
    priority=Priorite()
    supports=Appuis()
    for i,rec in enumerate(data['tiles']):
        if rec['id'] not in names:
            continue
        row=cook(*rec['bbox'][:2],graph,priority,supports,CACHE,data['step_m'])
        row['version']=version_tag
        json_out(CACHE/'dalles'/(row['id']+'.json'),row)
        data['tiles'][i]=row
        print(row['id'],row['terrain_samples'],row['terrain_requests'],flush=True)
    data['mesh_bytes']=sum(f['bytes'] for t in data['tiles'] for f in t['files'])
    data['faces']=sum(f['faces'] for t in data['tiles'] for f in t['files'])
    data['time_utc']=datetime.now(timezone.utc).isoformat()
    json_out(manifest,data)
    missing=sum(t['terrain_requests']-t['terrain_samples'] for t in data['tiles'])
    print('Appuis sans terrain à l’échelle de la Métropole',missing,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list',type=Path,default=CACHE/'extensions-sol.json')
    args=parser.parse_args()
    update({r['id'] for r in json.loads(args.list.read_bytes())})

