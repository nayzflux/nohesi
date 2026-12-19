"""Sondage déterministe des dalles de la métropole, en complément du contrôle intégral du pilote."""
import sys
sys.dont_write_bytecode=True
from verifier import *

def sondes(part):
    """Prendre le premier et le dernier mètre, un échantillon régulier et des zones pentues."""
    blob=(COOKED/part['file']).read_bytes()
    if hashlib.sha256(blob).hexdigest()!=part['sha256']:
        raise ValueError('Paquet à réactualiser '+part['file'])
    x,y,a=decode(blob)
    if not len(a):return
    grad=np.ptp(a['h'],axis=1)
    # Couvrir les raccords ainsi que les quatre mètres présentant la plus forte dénivelée.
    count=min(4,len(a))
    chosen=np.r_[np.linspace(0,len(a)-1,min(15,len(a)),dtype=np.int32),
                 np.argpartition(grad,-count)[-count:]]
    for i in np.unique(chosen):
        rec=a[i]
        xi=int(rec['i'])%WIDTH+x;yi=int(rec['i'])//WIDTH+y
        seed=h(xi*0xc44e91f5^yi*0x3f98633d)
        for q in range(4):
            if not (int(rec['flags'])&(1<<q)):continue
            u=(q%2)*.5+.03+.44*r(seed+2*q)
            v=(q//2)*.5+.03+.44*r(seed+2*q+1)
            p=position(rec,xi,yi,u,v)
            assert p is not None
            yield p

def percentiles(a):
    if not len(a):return None
    return dict(zip(('mediane','p95','p99','max'),map(float,np.percentile(a,[50,95,99,100]))))

def run():
    cli=argparse.ArgumentParser()
    cli.add_argument('--jeu',action='store_true',help='Examiner aussi les RIV2 déjà assemblés.')
    cli.add_argument('--id',help='Étudier une dalle particulière.')
    args=cli.parse_args()
    idx=load(DEST/'index.json')
    terrain={row['id']:row for row in load(TERRAIN/'index.json')['tiles']}
    if not args.id:assert set(terrain)=={row['id'] for row in idx['tiles']},'Cuisson inachevée'
    stats=Counter();elevations=[];jeu=[];details=[];faults=[]
    rows=[row for row in idx['tiles'] if not args.id or row['id']==args.id]
    if not rows:raise ValueError('Dalle inconnue')
    for num,row in enumerate(rows):
        if num%50==0:print(num,'/',len(rows),flush=True)
        s=terrain[row['id']]
        stats['paquets']+=len(row['files'])
        points=np.asarray([p for part in row['files'] for p in sondes(part)],dtype='f8')
        if not len(points):continue
        stats['dalles_testées']+=1
        stats['points_testés']+=len(points)
        width=s['bbox'][2]-s['bbox'][0]
        with np.load(TERRAIN/'meshes'/(row['id']+'.npz'),allow_pickle=False) as src:
            offset=src['cell_offsets'] if 'cell_offsets' in src else None
            tile=Tile(src['vertices'],src['faces'],width,s['step_m'],offset)
            if offset is not None:stats['dalles_adaptatives']+=1
            dz=np.abs(points[:,2]-tile.at(E0+points[:,0],N0-points[:,1]))
        assert np.isfinite(dz).all()
        elevations.extend(dz.tolist())
        stats['plus_1cm']+=int((dz>.01).sum())
        stats['plus_5cm']+=int((dz>.05).sum())
        counters=stats.copy()
        if args.jeu:
            contact_jeu(row,points,jeu,stats,details)
            if stats['jeu_testes']!=counters['jeu_testes']:stats['dalles_RIV2']+=1
        delta=stats-counters
        if dz.max()>.05 or delta['jeu_sans_appui'] or delta['jeu_plus_5cm']:
            faults.append(dict(id=row['id'],ecart_max=float(dz.max()),point=points[np.argmax(dz)].tolist(),
                               sans_appui=delta['jeu_sans_appui'],anomalies_RIV2=delta['jeu_plus_5cm']))
    report=dict(**stats,ecarts_m=percentiles(elevations),ecarts_RIV2_m=percentiles(jeu),
                coupes=details,dalles_a_revoir=faults)
    print(json.dumps({**report,'dalles_a_revoir':len(faults)},indent=2))
    if not args.id:save(DEST/'sondes-region.json',report)
    if faults:raise RuntimeError('Vérifier '+str(len(faults))+' dalles signalées')
if __name__=='__main__':run()
