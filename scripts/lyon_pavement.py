"""Shared Lyon pavement: union overlapping ribbons on a common level.

Read the final road frames (including generated bends, ramps and junctions).
Heights, frames and flags are taken from the game rather than independently
reconstructing a second road network from the database.
"""
from pathlib import Path
import math
import sys
import subprocess
import json
import base64
import zlib
from collections import Counter,defaultdict

sys.path.insert(0,'.geo/lib')
import numpy as np
import shapely as geo
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

folder=Path('.geo')


class Pavement:
    def __init__(self,file):
        a=np.fromfile(file,'<f8').reshape(-1,26)
        self.data=a
        x,z,y,X,Z,Y,wa,wb,nx,nz,Nx,Nz,ids,flags,s,L,pdx,pdz,*_=a.T
        self.a=a[:,:2]
        self.b=a[:,3:5]
        self.heading=(self.b-self.a)/L[:,None]
        self.flags=flags.astype(int)
        self.length=L
        self.s=s
        self.ids=ids.astype(int)
        self.grade=(Y-y)/L
        self.y=y
        self.wa=wa
        self.wb=wb
        self.da=a[:,8:10]*wa[:,None]
        self.db=a[:,10:12]*wb[:,None]
        self.corners=np.stack([self.a-self.da,self.a+self.da,self.b+self.db,self.b-self.db],axis=1)
        self.ribbons=geo.polygons(self.corners)
        invalid=~geo.is_valid(self.ribbons)
        if invalid.any():
            print('Folded quads',invalid.sum())
            self.ribbons[invalid]=geo.convex_hull(self.ribbons[invalid])
        self.regular=np.arange(len(a))

    def level(self,k,pts):
        d=np.sum((pts-self.a[k])*self.heading[k],axis=-1).clip(0,self.length[k])
        return self.y[k]+d*self.grade[k]

    def overlaps(self,controls=False):
        tree=geo.STRtree(self.ribbons)
        i,j=tree.query(self.ribbons)
        keep=i<j
        i,j=i[keep],j[keep]
        # Consecutive sections with common left and right vertices can only
        # touch, except at a tight turn which required a bevel.
        keep=~(((self.s[i]+self.length[i]==self.s[j])&((self.flags[j]&32)==0))|
               ((self.s[j]+self.length[j]==self.s[i])&((self.flags[i]&32)==0)))
        i,j=i[keep],j[keep]
        cut=geo.intersection(self.ribbons[i],self.ribbons[j])
        size=geo.area(cut)
        keep=size>1e-5
        i,j,cut,size=i[keep],j[keep],cut[keep],size[keep]
        xy,row=geo.get_coordinates(cut,return_index=True)
        delta=np.abs(self.level(i[row],xy)-self.level(j[row],xy))
        low=np.full(len(i),np.inf)
        high=np.zeros(len(i))
        np.minimum.at(low,row,delta)
        np.maximum.at(high,row,delta)
        if controls:
            return self.controls(i,j,low,high,size,xy,row)
        self.pairs=(i,j,low,high,size)
        return self.pairs

    def controls(self,i,j,low,high,size,xy,row):
        # A trémie may run under a street for hundreds of metres without
        # their centre lines ever intersecting. Sample the swept areas.
        layer=self.data[:,24]
        gap=layer[i]-layer[j]
        order=np.argsort(self.s)
        seq=np.argsort(order)
        same=(self.ids[i]==self.ids[j])
        near=same&(np.abs(self.s[i]-self.s[j])<32.)
        ties=np.minimum.reduce([np.linalg.norm(u[i]-v[j],axis=1)
                                for u in (self.a,self.b) for v in (self.a,self.b)])
        depth=size/np.maximum(np.minimum(self.length[i],self.length[j]),.5)
        projected=self.level(i,(self.a[i]+self.b[i])/2)-self.level(j,(self.a[j]+self.b[j])/2)
        structural=(gap!=0)&~near&(ties>1.)&((low>1.3)|((high>.32)&(depth>2.65)))
        # Evidence of a genuine over/under relationship. Continue along
        # nearly parallel tracks in the same pair of source routes, even
        # where an erroneous Z value would bring the two into contact.
        pairs=np.minimum(self.ids[i],self.ids[j])*100000+np.maximum(self.ids[i],self.ids[j])
        stacks=np.unique(pairs[structural&(high>3.7)&(depth>.5)])
        close_stack=(gap!=0)&(ties>3)&~same&(depth>.5)&np.isin(pairs,stacks)
        # The two edges of the same approach rarely change POS_SOL at
        # exactly the same station. Look for an overlapping parallel deck
        # immediately beyond the flag change on BOTH alignments.
        parallel=np.abs(np.sum(self.heading[i]*self.heading[j],axis=1))>.9
        deck=(gap==0)&(layer[i]>0)&parallel&~same&(depth>.35)&(low<3.25)
        shared=defaultdict(list)
        for k in np.flatnonzero(deck):
            shared[pairs[k]].append((self.a[i[k]]+self.a[j[k]])*.5)
        shoulder=np.zeros(len(i),bool)
        for k in np.flatnonzero((structural|close_stack)&parallel&(high<3.5)&~same):
            mid=(self.a[i[k]]+self.a[j[k]])*.5
            shoulder[k]=any(np.linalg.norm(mid-p)<10 for p in shared.get(pairs[k],()))
        separated=(structural|close_stack)&(low<6.45)&~shoulder
        joint=~separated&(high<1.6)&(high>.012)&(size>.08)
        # Two branches can share carriageway beyond the first noisy Z
        # samples of a fork. Keep the contact strip as a soft constraint,
        # stopping at grade-separated crossings and self-returning bends.
        forks=np.unique(pairs[(gap==0)&~same&(low<.45)&(depth>.5)])
        # A layer flag can change midway up a ramp. Any evidence of a
        # separate deck anywhere on the pair takes precedence over a join.
        forks=np.setdiff1d(forks,pairs[separated])
        continuation=(gap==0)&~same&parallel&(high>=1.6)&(high<3.6)&(size>.15)&(depth>.18)
        joint|=shoulder|(continuation&np.isin(pairs,forks))
        # One point near each extremum of the common polygon.
        u=np.sum((xy-self.a[i[row]])*self.heading[i[row]],axis=1)
        v=np.sum((xy-self.a[j[row]])*self.heading[j[row]],axis=1)
        delta=self.level(i[row],xy)-self.level(j[row],xy)
        start=np.r_[0,np.flatnonzero(np.diff(row))+1]
        def extrema(d):
            mask=d>=np.maximum.reduceat(d,start)[row]-1e-8
            return np.minimum.reduceat(np.where(mask,np.arange(len(row)),len(row)),start)
        result=[]
        for sign in (-1,1):
            k=extrema(sign*delta)
            use=np.flatnonzero(separated|joint)
            result.append(np.stack([seq[i[use]],seq[j[use]],u[k[use]],v[k[use]],
                             np.where(separated[use],np.sign(gap[use]),0),
                             depth[use].clip(.01,5.)],axis=1))
        return np.vstack(result)

    def audit(self):
        i,j,low,high,size=self.overlaps()
        print('Overlapping pairs',len(i),'area m2',round(size.sum()))
        for level in [.015,.06,.12,.25,.5,1.5,2.7,3.8,4.2,6]:
            keep=(low<level)
            print(level,keep.sum(),(keep&(high>level)).sum(),round(size[keep].sum()))
        for a,b in [(0,.18),(.18,.75),(.75,2),(2,3.9),(3.9,np.inf)]:
            k=(high>=a)&(high<b)
            print('Deviation',a,b,k.sum(),'size>2m²',int((k&(size>2)).sum()),
                  'on same route',int((k&(self.ids[i]==self.ids[j])).sum()))
        keep=low<2.8
        _,labels=connected_components(coo_matrix((np.ones(int(keep.sum())),(i[keep],j[keep])),
                                        shape=(len(self.s),)*2),directed=False)
        sizes=np.bincount(labels)
        print('Groups',int((sizes>1).sum()),'involved',(sizes[sizes>1]).sum(),
              'largest',np.sort(sizes)[-15:],'multilevel',(labels[i[~keep]]==labels[j[~keep]]).sum())
        rows=np.stack([self.s[i],self.s[j],low,high,size,self.a[i,0],self.a[i,1]],axis=1)
        np.save(folder/'overlap.npy',rows)
        dump=np.argsort(np.where((low<3.8)&(high>.15),-size*high,0))[:12]
        print('Worst overlap sA/sB, range of gaps, area, x/z')
        for d in dump:print(' '.join(str(float(v)) for v in rows[d].round(2)))


if __name__=='__main__':
    if '--breaklines' in sys.argv:
        # Audit pre-kerb road heights independently of the weld pass.
        from lyon_portal_observations import main
        main()
        sys.exit(0)
    source=folder/'road-section.f64'
    if '--before' in sys.argv:
        source=folder/'before-section.f64'
    elif '--cached' not in sys.argv:
        subprocess.run(['node','scripts/road-section.mjs'],check=True)
    job=Pavement(source)
    job.audit()
