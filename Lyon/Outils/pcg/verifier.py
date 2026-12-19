"""Vérification indépendante des paquets, des semis et des jonctions de cellules HiGen."""
import sys
sys.dont_write_bytecode=True
from cuire import *
from collections import Counter, defaultdict

MASK=0xffffffff
def h(a):
    a &= MASK
    a ^= a>>16
    a=(a*0x7feb352d)&MASK
    a ^= a>>15
    a=(a*0x846ca68b)&MASK
    return (a^(a>>16))&MASK
def r(a):
    return float(h(a)>>8)/16777216.

def position(rec,x,y,u,v):
    if not (int(rec['flags']) & (1<<((2 if v>=.5 else 0)+(1 if u>=.5 else 0)))):return None
    a,b,c,d=map(float,rec['h'])
    if rec['flags']&16:
        z=a+u*(b-a)+v*(d-b) if u>v else a+u*(d-c)+v*(c-a)
    elif u+v<=1.:
        z=a+u*(b-a)+v*(c-a)
    else:
        z=d+(u-1)*(d-c)+(v-1)*(d-b)
    return (x+u,y+v,z*.01)

def grainer(rec,x,y,variante=69001):
    seed=h(x*0xa3d99741 ^ y*0xdf17c3ef ^ variante)
    s=float(rec['tone'])/255.
    if rec['flags']&32:
        if r(seed)<(.08+.08*s):
            yield 3,position(rec,x,y,.15+.70*r(seed+1),.15+.70*r(seed+2))
        return
    spot=.5+.24*math.sin(.39*x+.27*y)+.26*math.sin(.81*y-.18*x)
    for i in range(9):
        g=h(seed+0x46fe75eb*i)
        if r(g+3)>(.56+.21*s+.07*spot):continue
        yield 0,position(rec,x,y,((i%3)+.08+.84*r(g+1))/3.,((i//3)+.08+.84*r(g+2))/3.)
    if spot+.36*s>.90:
        for i in range(3):
            g=h(seed+0x89df12a+i)
            if r(g+3)<.35+.37*s:
                yield 1,position(rec,x,y,r(g+1),r(g+2))
    if spot<.48 and r(seed+51)<.27:
        yield 2,position(rec,x,y,.05+.90*r(seed+70),.05+.90*r(seed+71))

def contact_jeu(row,points,jeu,stats,details):
    """Appui sur les triangles RIV2 effectivement consommés, y compris les découpes."""
    path=ROOT/'Jeu'/'Content'/'Territoire'/'terrain'/(row['id']+'.riv')
    if not valid(path):return
    blob=path.read_bytes()
    sig,n,ni,nt=struct.unpack_from('<4sIII',blob)
    assert sig==b'RIV2' and len(blob)==16+32*n+4*ni+nt
    p=np.ndarray((n,3),'<f4',buffer=blob,offset=16,strides=(32,4))
    t=np.frombuffer(blob,'<u4',offset=16+32*n,count=ni).reshape(-1,3)
    v=p[t].astype('f8')
    mini=v[:,:,:2].min(axis=1);maxi=v[:,:,:2].max(axis=1)
    tree=sh.STRtree(sh.box(mini[:,0],mini[:,1],maxi[:,0],maxi[:,1]))
    ip,it=tree.query(sh.points(points[:,:2]))
    a=v[it,0];b=v[it,1]-a;c=v[it,2]-a
    u=points[ip,:2]-a[:,:2]
    det=b[:,0]*c[:,1]-b[:,1]*c[:,0]
    with np.errstate(divide='ignore',invalid='ignore'):
        f=(c[:,1]*u[:,0]-c[:,0]*u[:,1])/det
        g=(b[:,0]*u[:,1]-b[:,1]*u[:,0])/det
        active=(f>=-1.e-6)&(g>=-1.e-6)&(f+g<=1.000001)
    z=a[:,2]+b[:,2]*f+c[:,2]*g+H0
    dz=np.full(len(points),np.inf)
    np.minimum.at(dz,ip[active],np.abs(z[active]-points[ip[active],2]))
    ok=np.isfinite(dz)
    stats['jeu_testes']+=len(points)
    stats['jeu_sans_appui']+=int((~ok).sum())
    stats['jeu_plus_5cm']+=int(np.sum(ok&(dz>.05)))
    jeu.extend(dz[ok].tolist())
    if not ok.all() and len(details)<8:
        details.extend([list(map(float,q[:3])) for q in points[~ok][:3]])

def inspecter(row,stats,grids,high,details,pilot,jeu):
    counts=Counter()
    for part in row['files']:
        blob=(COOKED/part['file']).read_bytes()
        assert hashlib.sha256(blob).hexdigest()==part['sha256']
        x,y,a=decode(blob)
        assert len(a)==part['count'] and x==part['x'] and y==part['y']
        assert np.all((a['flags']&192)==0)
        stats['paquets']+=1
        stats['sols']+=len(a)
        stats['octets']+=len(blob)
        stats['quarts_m2']+=int(np.sum(np.array([i.bit_count() for i in range(16)],np.int32)[a['flags']&15]))
        if not pilot:continue
        points=[]
        for rec in a:
            ix=int(rec['i'])%250+x;iy=int(rec['i'])//250+y
            for genre,p in grainer(rec,ix,iy):
                if p is None:continue
                xp,yp,z=p
                assert ix<=xp<ix+1 and iy<=yp<iy+1
                grid=64 if genre==3 else 32
                tx=math.floor(xp/grid)*grid;ty=math.floor(yp/grid)*grid
                assert tx<=xp<tx+grid and ty<=yp<ty+grid
                grids[(grid,tx,ty)][genre]+=1;counts[genre]+=1
                points.append([xp,yp,z,genre])
        if points:
            points=np.asarray(points)
            if jeu is not None:contact_jeu(row,points,jeu,stats,details)
            e=points[:,0]+E0
            n=N0-points[:,1]
            with np.load(TERRAIN/'meshes'/(row['id']+'.npz'),allow_pickle=False) as src:
                tile=Tile(src['vertices'],src['faces'],250,1)
                dz=np.abs(points[:,2]-tile.at(e,n))
                high.extend(dz.tolist())
            box=[e.min()-1,n.min()-1,e.max()+1,n.max()+1]
            obstacles=list(shapes_wkb(CACHE/'bati'/'empreintes.gpkg',box))
            obstacles.extend(g for g in ouvrages() if g.intersects(sh.box(*box)))
            for path in sources_axes([int(t) for t in box]):obstacles.extend(geos_in(path,sh.box(*box)))
            for path in supplements([int(t) for t in box]):obstacles.extend(geos_in(path,sh.box(*box)))
            for layer in ['voirie','rhone','hotel','facades','pont']:
                path=CACHE/layer/'masque.geojson'
                if path.exists():obstacles.extend(geos_in(path,sh.box(*box)))
            contact=sh.STRtree(obstacles).query(sh.points(e,n),predicate='intersects')
            stats['conflits_pilote']+=len(np.unique(contact[0]))
            if contact.size and len(details)<8:
                details.extend([list(map(float,q[:3])) for q in points[contact[0][:3]]])
    if pilot:stats.update({['herbe1','herbe2','fleurs','arbuste'][k]:v for k,v in counts.items()})

def run():
    parser=argparse.ArgumentParser()
    parser.add_argument('--region',action='store_true')
    parser.add_argument('--jeu',action='store_true')
    a=parser.parse_args()
    idx=load(DEST/'index.json')
    terrain=load(TERRAIN/'index.json')
    pilotset=set(r['id'] for r in terrain['tiles'] if r['pilot'])
    rows=[row for row in idx['tiles'] if a.region or row['id'] in pilotset]
    assert {r['id'] for r in rows}.issuperset(pilotset),'Dalles du pilote manquantes'
    totals=Counter();grids=defaultdict(Counter);high=[];details=[];seen=set();jeu=[] if a.jeu else None
    for row in rows:
        for part in row['files']:
            assert part['file'] not in seen
            seen.add(part['file'])
        inspecter(row,totals,grids,high,details,row['id'] in pilotset,jeu)
    assert len(high)>0
    traces=[dict(grille=g,x=x,y=y,total=sum(n.values()),herbe1=n[0],herbe2=n[1],fleurs=n[2],arbuste=n[3])
            for (g,x,y),n in sorted(grids.items(),key=lambda kv:-sum(kv[1].values()))]
    save(DEST/'cellules-pilote.json',traces)
    if a.region:
        assert {r['id'] for r in rows}=={r['id'] for r in terrain['tiles']}
        assert len(rows)==len(terrain['tiles'])==terrain['target_tiles']
        assert totals['sols']==idx['count'] and totals['octets']==idx['bytes']
        assert len(seen)==idx['packets']==idx['packets_target']
        assert idx['complete']
    report=dict(**totals,total_pilote=len(high),cellules_pilote=len(grids),
        ecarts_m=[float(np.percentile(high,k)) for k in (50,95,100)],
        ecarts_jeu_m=[float(np.percentile(jeu,k)) for k in (50,95,100)] if jeu else None,
        sites=traces[:5],conflits=details)
    print(json.dumps(report,indent=2))
    save(DEST/('controle-region.json' if a.region else 'controle-pilote.json'),report)
    if a.jeu:
        assert totals['jeu_testes']==len(high),'Dalles RIV2 indisponibles pour une partie du pilote'
        assert totals['jeu_sans_appui']==0 and totals['jeu_plus_5cm']==0,'Découpe RIV2 à réexaminer'
    assert totals['conflits_pilote']==0,'Emprise à recuire'
    assert report['ecarts_m'][2]<.0051,'La surface fine ne coïncide plus'
if __name__=='__main__':run()