"""Form a single pavement surface at junctions, sharp bends and lane merges.

Work in the local metre frame *before* partitioning into scene tiles. Most of
the straight/curved strips already share exact cross-sections, so ship only
the exceptional junctions. Roads crossing on different levels stay independent.
"""
import sys,time
from pathlib import Path
import numpy as np
from collections import defaultdict, Counter
import json,zlib,base64,subprocess
from lyon_pavement import Pavement,folder
import shapely as geo
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

began=time.perf_counter()
def report(*args):
    print(round(time.perf_counter()-began,1),*args,flush=True)


def pieces(job):
    # Integer millimetres avoid islands of machine-precision debris.
    a=job.data
    owner=[job.regular]
    shapes=[geo.polygons(np.rint(job.corners*1000))]
    # A single disc for each shared terminal, regardless of how many roads
    # feed it. Keep the two decks of a stacked crossing distinct.
    cap={}
    for mask,offset,w in [(8,0,job.wa),(16,3,job.wb)]:
        for i in np.flatnonzero(job.flags&mask):
            key=tuple(a[i,offset:offset+3].round(5))
            if key not in cap or cap[key][0]<w[i]:cap[key]=(w[i],i)
    if cap:
        pts=np.array(list(cap.keys()))
        radius,ids=np.array(list(cap.values())).T
        angle=np.arange(20)*np.pi/10
        offsets=np.stack([np.cos(angle),np.sin(angle)],axis=1)
        owner.append(ids.astype(int))
        shapes.append(geo.polygons(np.rint(1000*(pts[:,None,:2]+radius[:,None,None]*offsets[None,:,:]))))
    # Round the outside of tight elbows. A triangle from one offset to the
    # next would cut away most of the outer lane on a hairpin.
    k=np.flatnonzero(job.flags&32)
    p=a[k,16:18]
    q=job.heading[k]
    theta=np.arctan2(p[:,0]*q[:,1]-p[:,1]*q[:,0],np.sum(p*q,axis=1))
    start=np.arctan2(p[:,1],p[:,0])-np.sign(theta)*np.pi/2
    count=np.ceil(np.abs(theta)/.26).astype(int).clip(1)
    for n in np.unique(count):
        take=(count==n)&(np.abs(theta)>.0005)
        ids=k[take]
        angle=start[take,None]+theta[take,None]*np.linspace(0,1,n+1)
        arc=np.stack([np.cos(angle),np.sin(angle)],axis=2)*job.wa[ids,None,None]
        points=job.a[ids,None,:]
        owner.append(ids)
        shapes.append(geo.polygons(np.rint(1000*np.concatenate([points,points+arc],axis=1))))
    shapes=np.concatenate(shapes)
    owner=np.concatenate(owner)
    bad=~geo.is_valid(shapes)
    shapes[bad]=geo.convex_hull(shapes[bad])
    report('Sections, joint discs and elbows',len(job.data),len(cap),len(k),'repaired',bad.sum())
    return shapes,owner


def groups(job,polys,owner):
    n=len(job.data)
    index=geo.STRtree(polys)
    i,j=index.query(polys)
    i,j=i[i<j],j[i<j]
    # Skip exact, straight-through welds.
    a,b=owner[i],owner[j]
    skip=(j<n)&(((job.s[a]+job.length[a]==job.s[b])&((job.flags[b]&32)==0))|
                  ((job.s[b]+job.length[b]==job.s[a])&((job.flags[a]&32)==0)))
    i,j=i[~skip],j[~skip]
    common=geo.intersection(polys[i],polys[j])
    size=geo.area(common)
    take=size>.25
    i,j=i[take],j[take]
    a,b=owner[i],owner[j]
    p=geo.get_coordinates(geo.centroid(common[take]))/1000.
    h=job.level(a,p)-job.level(b,p)
    join=np.abs(h)<1.55
    # Include the parent of a bevel that meets the ribbon along a diameter.
    # This ensures it is serialized even when it touches but doesn't overlap.
    extra=np.arange(n,len(polys))
    link=np.r_[i[join],extra]
    to=np.r_[j[join],owner[extra]]
    graph=coo_matrix((np.ones(len(link),dtype=np.int8),(link,to)),shape=(len(polys),)*2)
    _,labels=connected_components(graph,directed=False)
    split=np.flatnonzero(~join&(labels[i]==labels[j]))
    report('Overlaps',len(i),'grade-separated',int((~join).sum()),'folds',len(split))
    active=np.unique(np.r_[link,to])
    clusters=defaultdict(list)
    for k in active:clusters[labels[k]].append(int(k))
    for k in split[:30]:
        print('Stack within cluster',labels[i[k]],len(clusters[labels[i[k]]]),np.round(job.s[[a[k],b[k]]],1),round(h[k],2))
    report(len(clusters),'clusters /',int((active<n).sum()),'active roads')
    return clusters,labels,split,i,j,join


if __name__=='__main__':
    source=folder/'road-section.f64'
    if '--cached' not in sys.argv:
        subprocess.run(['node','scripts/road-section.mjs'],check=True)
    job=Pavement(source)
    polys,owner=pieces(job)
    clusters,labels,split,i,j,join=groups(job,polys,owner)
