"""Non-communications de la BD TOPO IGN et graphe à états directionnels."""
import argparse
from collections import Counter
import numpy as np
from scipy.sparse import csr_matrix
from collecte import WFS,IGN,bboxstr,C,save
from geometrie import axe,proprietes

def interdictions(fetch=False):
    data=WFS(fetch).query('non_communication',IGN,'https://www.data.gouv.fr/datasets/bd-topo-r',
         typeNames='BDTOPO_V3:non_communication',bbox=bboxstr((828000,6495000,864000,6540000)),count=5000)
    if int(data['numberMatched'])!=int(data['numberReturned']):raise ValueError('Découper le secteur')
    a=axe()
    props=proprietes()
    lookup={p['cleabs']:i for i,p in enumerate(props)}
    starts=a['m'][a['bounds'][:-1]]
    ends=a['m'][a['bounds'][1:]-1]
    nodes={tuple(x):i for i,x in enumerate(a['nodes'])}
    result=[]
    status=Counter()
    for f in data['features']:
        p=f['properties']
        x=tuple(np.array(f['geometry']['coordinates'])[:2].round(1))
        entry=p['lien_vers_troncon_entree']
        exits=p['liens_vers_troncon_sortie'].split('/')
        if x not in nodes or entry not in lookup:
            status['hors_graphe']+=1
            continue
        node=nodes[x]
        i=lookup[entry]
        if node==ends[i]:before=i+1
        elif node==starts[i] and props[i]['sens_de_circulation']=='Double sens':before=-i-1
        else:
            status['entree_deja_interdite']+=1
            continue
        # Le seul cas multi-sortie observé désigne deux branches du même carrefour.
        # En présence d'un enchaînement, arrêter plutôt que supposer des branches indépendantes.
        for key in exits:
            if key not in lookup:
                status['hors_graphe']+=1
                continue
            j=lookup[key]
            if node==starts[j]:after=j+1
            elif node==ends[j] and props[j]['sens_de_circulation']=='Double sens':after=-j-1
            elif node in (starts[j],ends[j]):
                status['sortie_deja_interdite']+=1
                continue
            else:raise ValueError('Manœuvre multi-tronçons à interpréter '+p['cleabs'])
            result.append(dict(id=p['cleabs'],node=node,entry=entry,exit=key,before=before,after=after))
            status['interdictions']+=1
    save(C/'manoeuvres.json',dict(records=len(data['features']),status=dict(status),turns=result))
    print(len(data['features']),'non-communications IGN',dict(status),flush=True)

def orienter(start,end,flags,non_revetu=False,prive=False,sans_peage=False,sans_ztl=False,sans_desaccord=False):
    one,toll,private,unpaved,seasonal,ztl,conflict=flags.T
    keep=~seasonal
    if not non_revetu:keep&=~unpaved
    if not prive:keep&=~private
    if sans_peage:keep&=~toll
    if sans_ztl:keep&=~ztl
    if sans_desaccord:keep&=~conflict
    forward=np.flatnonzero(keep)
    reverse=np.flatnonzero(keep&~one)
    u=np.r_[start[forward],end[reverse]]
    v=np.r_[end[forward],start[reverse]]
    edge=np.r_[forward+1,-reverse-1]
    return u,v,edge

def graphe(start,end,length,flags,n,turns,**options):
    """États 0:n émetteurs, n:2n récepteurs, puis un état par arc entrant au carrefour."""
    u,v,edge=orienter(start,end,flags,**options)
    d=length[abs(edge)-1]
    rank=np.argsort(u,kind='stable')
    degree=np.bincount(u,minlength=n)
    first=np.cumsum(degree)-degree
    choices=degree[v]
    idx=np.arange(len(edge))
    before=np.repeat(idx,choices)
    offsets=np.arange(len(before))-(np.cumsum(choices)-choices)[before]
    after=rank[first[v[before]]+offsets]
    # Les demi-tours sur l'axe qu'on vient d'emprunter sont possibles en impasse.
    keep=(edge[before]!=-edge[after])|(choices[before]==1)
    if turns:
        size=2*len(start)+1
        encode=lambda x,y:(x.astype('i8')+len(start))*size+(y+len(start))
        forbidden=encode(np.array([r['before'] for r in turns]),np.array([r['after'] for r in turns]))
        keep&=~np.isin(encode(edge[before],edge[after]),forbidden)
    before=before[keep]
    after=after[keep]
    head=np.r_[u,2*n+idx,2*n+before]
    tail=np.r_[2*n+idx,n+v,2*n+after]
    # Le coût de 0 est stocké explicitement pour terminer un parcours sans autre tronçon.
    dist=np.r_[d,np.zeros(len(idx)),d[after]]
    graph=csr_matrix((dist,(head,tail)),shape=(2*n+len(edge),2*n+len(edge)))
    return graph,edge,u,v
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    interdictions(parser.parse_args().fetch)

