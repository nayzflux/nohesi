"""Identify arcades in the original shell and bays in the unrolled scan."""
import math
import numpy as np
from scipy.spatial import cKDTree


def cylinders(v,f,charts):
    grouped={}
    for rows,rot,a in charts(v,f):
        if abs(rot[1,2])>.015:continue
        points=v[f[rows]]
        y=points[:,:,1]
        if np.ptp(y)<12.:continue
        lo,hi=int(y.min()*10+.5),int(y.max()*10+.5)
        grouped.setdefault((lo,hi),[]).extend(rows)
    for (lo,hi),rows in grouped.items():
        p=np.unique(v[f[rows].ravel()][:,[0,2]],axis=0)
        if len(p)<15:continue
        rel=p-p.mean(0)
        x,z,r2=np.linalg.lstsq(np.column_stack([rel*2,np.ones(len(rel))]),(rel**2).sum(1),rcond=None)[0]
        center=p.mean(0)+[x,z]
        dist=np.linalg.norm(p-center,axis=1)
        radius=np.median(dist)
        if np.percentile(np.abs(dist-radius),85)>.46 or not 5<radius<22:continue
        angles=np.sort(np.arctan2(p[:,1]-center[1],p[:,0]-center[0]))
        if np.max(np.diff(np.r_[angles,angles[0]+2*np.pi]))>4:continue
        yield center,radius,lo/10,hi/10,rows


def polar(center,radius,lo,hi,cloud):
    n=round(np.pi*2*radius/.12)
    reach=(cloud.xyz[:,1]>=lo)&(cloud.xyz[:,1]<=hi)
    xyz=cloud.xyz[reach]
    uv=xyz[:,[0,2]]-center
    d=np.linalg.norm(uv,axis=1)-radius
    use=(np.abs(d)<4.2) & ((cloud.n[reach][:,[0,2]]*uv).sum(1)>0.)
    xyz=xyz[use]
    rgb=cloud.rgb[reach][use]
    d=d[use]
    t=np.arange(n)*np.pi*2/n
    level=np.arange(lo,hi,.12)
    radial=np.column_stack([np.cos(t),np.sin(t)])
    q=np.zeros((len(level),n,3))
    q[:,:,[0,2]]=center+radial[None,:,:]*radius
    q[:,:,1]=level[:,None]
    if not len(xyz):return None
    sensor=xyz.copy()
    sensor[:,[0,2]]-=uv[use]*(d/(radius+d)*.9)[:,None]
    delta,i=cKDTree(sensor).query(q)
    valid=delta<.5
    gray=rgb[i].mean(2)
    return valid,gray,d[i],level,t


def apse(v,f,cloud,charts):
    """Unroll only coherent cylindrical wall sections. Select repeated bays
    by measuring both stone recess and lightness against adjacent piers."""
    from scipy.signal import find_peaks
    from scipy.ndimage import gaussian_filter1d
    for center,radius,lo,hi,rows in cylinders(v,f,charts):
        projection=polar(center,radius,lo,hi,cloud)
        if projection is None:continue
        valid,gray,depth,y,t=projection
        n=len(t)
        if valid.mean()<.2:continue
        pos=np.argmin(valid.sum(0))
        ok,gray,depth=(np.roll(a,-pos,axis=1) for a in [valid,gray,depth])
        s=depth+gray/52
        stride=round(2.42/.12)
        flank=(np.roll(s,stride,axis=1)+np.roll(s,-stride,axis=1))*.5
        known=(np.roll(ok,stride,axis=1)&np.roll(ok,-stride,axis=1))&ok
        strength=gaussian_filter1d((flank-s)*known,sigma=4,axis=1)
        score=gaussian_filter1d(np.maximum(strength,0).mean(0),sigma=3)
        idx=find_peaks(score,height=.78,distance=3.7/.12,prominence=.65)[0]
        if len(idx)<4:continue
        pitches=np.diff(idx)
        pitch=np.median(pitches)
        if np.max(np.abs(pitches-pitch))>pitch*.24:continue
        values=gaussian_filter1d(np.median(strength[:,idx],axis=1),sigma=3)
        high=np.flatnonzero(values>values.max()*.46)
        if len(high)<70 or len(high)<.8*np.ptp(high):continue
        sill=y[high[0]]
        rise=y[high[-1]]-sill

        radius+=.37
        width=t[1]*pitch*radius
        def feature(a,y,w,h,d,kind):
            u=np.array([math.sin(a),0.,-math.cos(a)])
            n=np.array([math.cos(a),0.,math.sin(a)])
            x,z=center
            origin=np.array([x,y,z])+n*(radius+d)-u*w*.5
            return origin,u*w,np.array([0,h,0]),d+.92,kind,6
        angles=np.unwrap(t[(idx+pos)%n])
        for angle in angles:
            # The openings run across several planar facets, so never rely
            # on their individual tangent directions to place the arches.
            yield feature(angle,sill,width*.49,rise,.08,1)
            yield feature(angle,sill-.28,width*.7,rise-width*.25,.23,4)
        edges=np.interp(np.arange(.5,len(angles)-1),np.arange(len(angles)),angles)
        delta=np.median(np.diff(angles))*.5
        for a in np.r_[angles[0]-delta,edges,angles[-1]+delta]:
            yield feature(a,lo+.18,.79,hi-lo-1.42,.09,3)
            for da in [-.028,.028]:
                yield feature(a+da,sill-.51,.31,rise+.47,.21,3)
        for a,b in zip(np.r_[angles[0]-delta,edges],np.r_[edges,angles[-1]+delta]):
            for y,h in [(sill-.63,.44),(hi-1.12,.53),(hi-2.37,.19)]:
                for t0 in [.25,.75]:
                    yield feature(a+(b-a)*t0,y,2*radius*math.tan((b-a)*.25)+.04,h,.12,5)


def portals(wall,tri):
    if len(wall.rows)<12 or abs(wall.rot[1,2])>.015:return
    step=wall.step
    mask=wall.mask
    h,w=mask.shape
    if w*step<11 or h*step<15:return
    # Ground-edge arched cutouts with a central rising arc and masonry above.
    y=round(.18*h)
    edges=np.flatnonzero(np.diff(mask[y]))
    spans=[]
    for a,b in zip(edges,edges[1:]):
        if mask[y,a+1] or not 2.7<(b-a)*step<7.2:continue
        height=np.argmax(mask[:,a+1:b+1],axis=0)
        if height.min()<=y:continue
        mid=np.linspace(-1,1,len(height))
        expected=(b-a)*.5*np.sqrt(np.maximum(0,1.-mid**2))
        baseline=np.median(height-expected)
        if np.median(np.abs(height-baseline-expected))*step>.22:continue
        spans.append((a,b,baseline))
    if len(spans)<3:return
    # Keep open passageways open. Require an actual wall behind the arch at
    # multiple heights before rendering the wood doors and recessed tympanum.
    local=(tri-wall.origin)@wall.rot
    for a,b,baseline in spans:
        hit=[]
        for height in (.21,.51,.78):
            rel=local[:,:,:2]-[(a+b)*.5*step,baseline*step*height]
            other=np.roll(rel,-1,axis=1)
            cross=rel[:,:,0]*other[:,:,1]-rel[:,:,1]*other[:,:,0]
            nz=(cross.min(1)>1.e-7)|(cross.max(1)<-1.e-7)
            if not np.any(nz):break
            depth=-(np.roll(cross[nz],-1,axis=1)*local[nz,:,2]).sum(1)/cross[nz].sum(1)
            if not np.any((depth>1)&(depth<2.1)):break
            hit.append(np.min(depth[depth>1]))
        if len(hit)!=3 or np.ptp(hit)>.35:continue
        origin=wall.position(np.array([a+.5,2]),.34)
        yield origin,wall.rot[:,0]*(b-a)*step,wall.rot[:,1]*(baseline-2)*step,min(hit)+.06,8,6
