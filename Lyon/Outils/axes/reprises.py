"""Prépare, vérifie et publie séparément une mise à jour de dalles locales."""
from __future__ import annotations
from collections import deque
import shutil
from controler import borders,compare,load_tile
from controle_axes import probe
from generer import *
from test_echangeurs import PROBES

INITIAL = [(842000,6519000),(842500,6519000),(842500,6518500),(843000,6519000),
           (843000,6518500),(843500,6518500)]
INITIAL += [(int(e//TILE)*TILE,int(n//TILE)*TILE) for _,e,n,_ in PROBES]


def sides(folder,row):
    p,f = load_tile(folder,row)
    return borders(p,f,row['bbox'])


def changed(a,b):
    if not len(a) and not len(b):
        return False
    x,y,_=compare(a,b)
    u,v,_=compare(b,a)
    return max(y,v)>.0005 or x+u>.0001


def tile_neighbours(x,y):
    return [(x-TILE,y),(x,y-TILE),(x+TILE,y),(x,y+TILE)]


def check_stage(folder,records,base):
    faults=[]
    for key,r in records.items():
        fresh=sides(folder,r)
        xy=r['bbox'][:2]
        for k,pos in enumerate(tile_neighbours(*xy)):
            name=nom(*pos)
            if name not in base:
                continue
            other=sides(folder,records[name]) if name in records else sides(CACHE,base[name])
            if changed(fresh[k],other[(k+2)%4]):
                known=sorted([key,name])==['E842500_N6518500','E842500_N6519000']
                if not known:
                    faults.append([key,name])
    return faults


def stage(folder, targets, calage=None):
    if folder.resolve().parent!=CACHE.resolve():
        raise ValueError('Le dossier de prévisualisation doit être local à Cache/axes')
    for part in ('meshes','masques','dalles'):
        (folder/part).mkdir(parents=True,exist_ok=True)
    master=json.loads((CACHE/'index.json').read_bytes())
    version_tag=version(DEFAULT)
    primary={t['id']:t for t in master['tiles']}
    graph=Network(DEFAULT)
    priority=Priorite()
    supports=Appuis()
    todo=deque(targets)
    work={}
    while todo:
        x,y=todo.popleft()
        key=nom(x,y)
        if key in work or key not in primary:
            continue
        row=cook(x,y,graph,priority,supports,folder,master['step_m'],calage=calage)
        row['version']=version_tag
        work[key]=row
        json_out(folder/'dalles'/(row['id']+'.json'),row)
        before=sides(CACHE,primary[key])
        after=sides(folder,row)
        for k,neighbour in enumerate(tile_neighbours(x,y)):
            if changed(before[k],after[k]):
                todo.append(neighbour)
        print(key,len(row['files']),sum(f['faces'] for f in row['files']),flush=True)
        if len(work)>max(80,len(targets)*2):
            raise RuntimeError('La mise à jour locale atteint trop de dalles')
    faults=check_stage(folder,work,primary)
    tests=[]
    for label,e,n,h in PROBES:
        key=nom(e//TILE*TILE,n//TILE*TILE)
        if key not in work:
            continue
        v,f=load_tile(folder,work[key])
        dz,grade=probe(np.array([[e,n,h]]),v[f])
        tests.append(dict(site=label,tile=key,abs_dz_m=round(float(abs(dz[0])),5),slope=round(float(grade[0]),5)))
    stale=[]
    for key,row in work.items():
        fresh={f['file'] for f in row['files']}
        stale += [f['file'] for f in primary[key]['files'] if f['file'] not in fresh]
    summary=dict(version=version_tag,tests=tests,faults=faults,stale=stale,tiles=list(work.values()))
    json_out(folder/'index.json',summary)
    print(f'{len(work)} dalles, {len(faults)} jonctions à revoir, {len(stale)} fichiers remplacés',flush=True)
    if faults or any(v['abs_dz_m']>.075 or v['slope']>.14 for v in tests):
        raise SystemExit(1)


def copier(source,dst):
    temp=dst.with_suffix(dst.suffix+'.partial')
    shutil.copyfile(source,temp)
    temp.replace(dst)


def publish(folder):
    stage=json.loads((folder/'index.json').read_bytes())
    if stage['faults'] or any(v['abs_dz_m']>.075 or v['slope']>.14 for v in stage['tests']):
        raise ValueError('Prévisualisation non validée')
    if stage['version']!=version(DEFAULT):
        raise ValueError('Les sources ont changé')
    dest=CACHE/'index.json'
    data=json.loads(dest.read_bytes())
    lookup={r['id']:r for r in data['tiles']}
    names=[r['id'] for r in stage['tiles']]
    if check_stage(folder,{r['id']:r for r in stage['tiles']},lookup):
        raise ValueError('Erreur de jonction avec le lot en place')
    if stage['stale']:
        raise ValueError(f"Vérifier la liste de fichiers obsolètes {stage['stale']}")
    for row in stage['tiles']:
        for key in ('id','mask'):
            if Path(row[key]).name!=row[key]:
                raise ValueError('Nom non local')
        for file in row['files']:
            src=folder/'meshes'/file['file']
            if src.resolve().parent!=(folder/'meshes').resolve() or src.stat().st_size!=file['bytes']:
                raise ValueError(src)
            copier(src,CACHE/'meshes'/file['file'])
        copier(folder/'masques'/row['mask'],CACHE/'masques'/row['mask'])
        copier(folder/'dalles'/(row['id']+'.json'),CACHE/'dalles'/(row['id']+'.json'))
        lookup[row['id']]=row
    data['tiles']=[lookup[k] for k in sorted(lookup)]
    data['mesh_bytes']=sum(f['bytes'] for t in data['tiles'] for f in t['files'])
    data['faces']=sum(f['faces'] for t in data['tiles'] for f in t['files'])
    data['time_utc']=datetime.now(timezone.utc).isoformat()
    data.setdefault('revisions',[]).append(dict(version=stage['version'],ids=names,date=data['time_utc']))
    json_out(dest,data)
    print('Dalles publiées',names,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--publish',action='store_true')
    args=ap.parse_args()
    folder=CACHE/'revision1'
    if args.publish:
        publish(folder)
    else:
        stage(folder,INITIAL)

