"""Build the drivable graph and match the original lap to the IGN carriageways."""
import heapq, math
from collections import defaultdict
from lyon_sources import *
import numpy as np
from lyon_profiles import profiles, widths
from lyon_alignments import straight_bores,switchback,overrides

def load(name):
    return pickle.loads((root/(name+'.pkl')).read_bytes())

def build(ground):
    ways=[]
    orders=[]
    graph=defaultdict(list)
    traces=load('TRONCON_DE_ROUTE')
    straight_bores(traces)
    reviewed={}
    for pts,ys,t in traces:
        if t['NATURE'] in ('Bac ou liaison maritime','Escalier','Sentier','Chemin') or t['ETAT']!='En service': continue
        if t['ACCES_VL']=='Physiquement impossible' or t['SENS']=='Sans objet': continue
        if t['SENS']=='Sens inverse': pts.reverse(); ys.reverse()
        if not all(inside(*p) for p in (pts[0],pts[-1])): continue
        line=geo.LineString(pts)
        if line.length<.4: continue
        one=t['SENS']!='Double sens'
        kind=t['NATURE']
        name=t['NOM_BAN_G'] or t['NOM_BAN_D'] or t['TOPONYME'] or t['NUMERO'] or t['NOM_COLL_G'] or kind
        if name.startswith('Voie Métropolitaine') or t['NUMERO']=='A43': name=t['NUMERO'] or name
        fast=kind=='Type autoroutier' or t['IMPORTANCE']=='1'
        level=int(t['POS_SOL'])
        x,z=pts[0]
        if level<0 and line.length>250:
            for spec in overrides['tunnelNames']:
                if (spec.get('number',t['NUMERO'])==t['NUMERO'] and spec.get('fast',fast)==fast
                    and spec.get('minZ',-math.inf)<z<spec.get('maxZ',math.inf)
                    and x>spec.get('minX',-math.inf)):
                    name=spec['name']
                    break
        lanes=min(5,t['NB_VOIES'] or (1 if one else 2))
        w=max(4.2,lanes*(3.45 if fast else 2.85),min(t['LARGEUR'] or 0,18))
        flags=(1 if one else 0)|(2 if fast else 0)|(4 if level>0 else 8 if level<0 else 0)|(16 if t['IMPORTANCE'] in '123' else 0)|(32 if t['PRIVE']=='Oui' else 0)
        i=len(ways)
        override=switchback(pts,ys,name)
        if override:
            reviewed[i]=override
            line=geo.LineString(pts)
            lanes=1
        orders.append(level)
        ways.append((name,round(w*5),flags,lanes,pts,ys,line))
        graph[pts[0]].append((pts[-1],i,1))
        if not one: graph[pts[-1]].append((pts[0],i,-1))
    # Pick a directed lap via checkpoints on the principal carriageways.
    guide=geo.LineString([p for _,*points in json.loads(Path('scripts/loop.json').read_bytes()) for p in points])
    checkpoints=overrides['lapCheckpoints']
    def snap(x,z):
        p=geo.Point(x,z)
        choices=[]
        for i,(_,_,flags,_,pts,_,line) in enumerate(ways):
            if not (flags&16) or not any(abs(a-x)<1300 and abs(b-z)<1300 for a,b in (pts[0],pts[-1])): continue
            d=line.distance(p)
            a=guide.project(geo.Point(pts[0]))
            b=guide.project(geo.Point(pts[-1]))
            if (b-a)%guide.length > guide.length/2 and flags&1: continue
            choices.append((d+(0 if flags&2 else 16),i))
        return ways[min(choices)[1]][4][0]
    def path(src,dst):
        queue=[(0,src)]
        dist={src:0}
        prev={}
        while queue:
            cost,u=heapq.heappop(queue)
            if u==dst: break
            if cost!=dist[u]: continue
            for v,i,direction in graph[u]:
                _,_,f,_,pts,_,line=ways[i]
                length=line.length
                value=cost+length*(1+(0 if f&2 else .2)+min(100,guide.distance(line.centroid))/30)
                if value>=dist.get(v,math.inf): continue
                prev[v]=(u,i,direction)
                dist[v]=value
                heapq.heappush(queue,(value,v))
        seq=[]
        while dst!=src:
            dst,i,d=prev[dst]
            seq.append((i,d))
        return seq[::-1]
    nodes=[snap(*p) for p in checkpoints]
    ring=[pair for a,b in zip(nodes,nodes[1:]+nodes[:1]) for pair in path(a,b)]
    print('lap',len(ring),len(set(i for i,d in ring)),sum(ways[i][-1].length for i,d in ring),flush=True)
    records=profiles(ways,ground)
    sections=widths(ways)
    for i,section in reviewed.items():sections[i]=section
    # Project out implausible grade spikes (e.g. returns from a roof at a portal).
    # Work on shared vertices so junctions retain a single altitude.
    ids,alts,edges={},[],[]
    for _,_,f,_,flat in records:
        last=None
        for i in range(0,len(flat),3):
            x,z,y=flat[i:i+3]
            key=(x,z,y)
            if key not in ids:
                ids[key]=len(alts)
                alts.append(y)
            v=ids[key]
            flat[i+2]=v
            if last is not None:
                span=math.hypot(x-flat[i-3],z-flat[i-2])
                edges.append((last,v,max(.35,span*(.065 if f&2 else .16))))
            last=v
    a,b,limits=np.array(edges).T
    a,b=a.astype(int),b.astype(int)
    h=np.array(alts,dtype=float)
    for _ in range(100):
        diff=h[a]-h[b]
        mask=np.abs(diff)>limits+.05
        if not mask.any():break
        d=diff[mask]
        error=d-np.clip(d,-limits[mask],limits[mask])
        indices=np.r_[a[mask],b[mask]]
        h-=np.bincount(indices,np.r_[error,-error],minlength=len(h))*.49/np.maximum(1,np.bincount(indices,minlength=len(h)))
    for *_,flat in records:
        flat[2::3]=np.round(h[flat[2::3]]).astype(int).tolist()
    # Missing Zs under the Saône. A smooth sag fitted between portal and
    # hillside, not a surveyed profile (Périphérique Nord, ouvrages d'art).
    for name,w,f,n,flat in records:
        spec=overrides['tunnelProfiles'].get(name,{})
        if 'sagX' not in spec:continue
        start,mid,end=spec['sagX']
        for i in range(0,len(flat),3):
            x=flat[i]/10
            if start<x<end:
                t=(x-start)/(mid-start) if x<mid else (end-x)/(end-mid)
                flat[i+2]-=round(spec['dropDm']*t*t*(3-2*t))
    for way,section,level in zip(records,sections,orders):
        if section or abs(level)>1:way.append(section)
        if abs(level)>1:way.append(level)
    return records, ring
