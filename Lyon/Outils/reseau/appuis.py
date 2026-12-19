"""Croisements à contrôler et indices altimétriques complémentaires des bordures levées en 3D."""
import json
from collections import Counter
import numpy as np
import shapely as sh
from collecte import C,D,load,save
from geometrie import axe,proprietes,liste_lignes,altitude_valide
from profils import niveaux

def bordures():
    seen=set()
    segments=[]
    valid_count=0
    total=0
    for key in json.loads((D/'index_pcrs.json').read_bytes())['keys']:
        for f in load(key)['features']:
            gid=f['properties']['gid']
            if gid in seen:continue
            seen.add(gid)
            geom=f['geometry']
            for row in ([geom['coordinates']] if geom['type']=='LineString' else geom['coordinates']):
                coords=np.array([v[:3] if len(v)>=3 else [*v,np.nan] for v in row])
                total+=len(coords)
                if coords.ndim!=2 or coords.shape[1]!=3 or len(coords)<2:continue
                good=altitude_valide(coords[:,2])
                valid_count+=int(good.sum())
                for i in np.flatnonzero(good[:-1]&good[1:]):
                    a,b=coords[i],coords[i+1]
                    ds=np.linalg.norm(a[:2]-b[:2])
                    if ds<.25 or abs(a[2]-b[2])>.25*ds+.15:continue
                    segments.append([*a,*b,gid])
    print('PCRS',len(seen),'observations,',valid_count,'sommets avec cote exploitable sur',total,flush=True)
    s=np.array(segments)
    if not segments:raise ValueError('Pas de PCRS avec altitude')
    return sh.STRtree(sh.linestrings(s[:,:6].reshape(-1,2,3))),s

def position(a,i,pt):
    begin,end=a['bounds'][i:i+2]
    segment=a['xy'][begin:end]
    diff=segment[1:]-segment[:-1]
    u=np.sum((pt-segment[:-1])*diff,axis=1)/np.sum(diff*diff,axis=1)
    u=np.clip(u,0.,1.)
    j=int(np.argmin(np.linalg.norm(segment[:-1]+u[:,None]*diff-pt,axis=1)))
    axis=diff[j]/np.linalg.norm(diff[j])
    return int(begin+j),float(u[j]),axis

def bord_pcrs(tree,s,pt,axis,width,road_z):
    # Écarte les marquages perpendiculaires ou trop distants du bord théorique de la chaussée.
    half=max(width/2.,1.5)
    candidates=tree.query(sh.Point(pt),predicate='dwithin',distance=min(12.,half+4.))
    hits=[]
    for j in candidates:
        a,b=s[j,:3],s[j,3:6]
        d=b[:2]-a[:2]
        cos=abs(np.dot(d,axis))/np.linalg.norm(d)
        if cos<.94:continue
        t=np.dot(pt-a[:2],d)/np.dot(d,d)
        if not -.05<=t<=1.05:continue
        q=a+np.clip(t,0.,1.)*(b-a)
        offset=q[:2]-pt
        side=np.sign(offset[0]*axis[1]-offset[1]*axis[0])
        distance=np.linalg.norm(offset)
        if distance<.65 or abs(road_z-q[2])>12.:continue
        score=abs(distance-half)+.1*abs(road_z-q[2])+15*(1.-cos)
        hits.append((float(score),float(q[2]),int(side),int(s[j,6])))
    if not hits:return None
    # Une seule cote de trottoir n'est pas une cote de circulation.
    # Il faut deux bords opposés, de hauteurs compatibles, pour proposer un appui.
    both=[(a[0]+b[0]+3.*abs(a[1]-b[1]),a,b) for a in hits if a[2]<0 for b in hits if b[2]>0
           and abs(a[1]-b[1])<.45 and a[3]!=b[3] and max(a[0],b[0])<4.]
    if not both:return None
    score,L,R=min(both)
    return dict(gid=[L[3],R[3]],z=round((L[1]+R[1])/2.,3),score=round(score,3))

def croisements(a,p,z):
    level=niveaux(p)
    lines=liste_lignes(a,True)
    pcrs_tree,pcrs_seg=bordures()
    pairs=sh.STRtree(lines).query(lines,predicate='crosses').T
    for i,j in pairs:
        if i>=j:continue
        if level[i]<level[j]:i,j=j,i
        for g in sh.get_parts(lines[i].intersection(lines[j])):
            if g.geom_type!='Point':continue
            pt=np.array([g.x,g.y])
            obs=[]
            for k in (i,j):
                idx,u,axis=position(a,k,pt)
                h=float((1.-u)*z[idx]+u*z[idx+1])
                w=p[k]['largeur_de_chaussee'] or 4.
                curb=bord_pcrs(pcrs_tree,pcrs_seg,pt,axis,w,h)
                obs.append(dict(id=p[k]['cleabs'],r=int(k),k=idx,u=u,z=h,level=int(level[k]),
                                height=p[k]['restriction_de_hauteur'],pcrs=curb))
            if level[i]==level[j] and obs[0]['z']<obs[1]['z']:obs.reverse()
            if any(np.linalg.norm(a['xy'][x['k']]-pt)<.01 and x['u']==0. for x in obs):
                # Deux tronçons peuvent partager un nœud à un endroit et se recroiser plus loin.
                endpoint=lambda x: a['m'][x['k']+int(x['u']>.5)]
                if endpoint(obs[0])==endpoint(obs[1]):continue
            yield dict(x=round(g.x,3),y=round(g.y,3),top=obs[0],bottom=obs[1],delta=round(obs[0]['z']-obs[1]['z'],3))

def construire():
    a=axe()
    props=proprietes()
    with np.load(C/'profils-v2.npz') as data:z=data['z']
    rows=sorted(croisements(a,props,z),key=lambda obj:obj['delta'])
    print('Croisements',len(rows),'écart < 3,50 m',sum(r['delta']<3.5 for r in rows),
          'avec couple de bordures',sum(bool(r['top']['pcrs'] or r['bottom']['pcrs']) for r in rows),flush=True)
    save(C/'appuis.json',rows)
if __name__=='__main__':construire()
