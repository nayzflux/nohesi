"""Detect supported tree crowns and reconcile public axes by neighbourhood."""
import numpy as np
import cv2,shapely
from scipy.spatial import cKDTree
from territoire_contexte import in_pilot
from specimens import SPECS
from coniferes import NEEDLE

ALL=SPECS+NEEDLE
NAMES=np.array([p.id for p in ALL],dtype=object)
GROUPS=np.array([p.group for p in ALL],dtype=object)
DIM=np.array([(p.h,p.d,p.stem,p.dbh) for p in ALL])
GROUPMAP={
 'Platanus':'Platanus','Tilia':'Tilia','Acer':'Acer','Aesculus':'Aesculus','Quercus':'Quercus','Cercis':'low',
 **{k:'pinnate' for k in ('Fraxinus','Sophora','Gleditsia','Albizzia','Koelreuteria','Melia','Cladrastis')},
 **{k:'pine' for k in ('Pinus','Larix')},
 **{k:'cone' for k in ('Cedrus','Picea','Abies','Sequoia','Sequoiadendron','Taxus','Cupressus','Thuja','Araucaria','Chamaecyparis','Cryptomeria','Metasequoia','Taxodium','Tsuga','Pseudotsuga','Juniperus')},
}
def dither(x,y,variant=0):
    # Stable in the national grid, including overlapping processing blocks.
    v=np.int64(np.rint(x*1000))*73856093 ^ np.int64(np.rint(y*1000))*19349663 ^ (variant*83492791)
    v=(v^(v>>17))*1103515245
    return ((v^(v>>13))&0x7fffffff)/2147483648.

def maxfilter(a,r): return cv2.dilate(a,np.ones((r*2+1,r*2+1),np.uint8))
def box(a,k):return cv2.boxFilter(a,cv2.CV_32F,(k,k),normalize=True)
def score_grid(height,rgb,land):
    # Green chromatic contrast is used for holes and to reject small
    # non-vegetated returns. Trees in shadow remain eligible via CoSIA.
    red,green,blue=[v.astype(np.int16) for v in cv2.split(rgb)]
    greenness=((green*2-red-blue>19)&(green-red>1)&(green-blue>5)&(green>20))
    confirmed=box(greenness.astype(np.uint8),5)
    core=(land!=0)&(height>1.82)&(height<46)
    holes=(land==0)&(height>4.5)&(height<36)&greenness&(confirmed>.57)
    valid=core|holes
    # Close isolated one-pixel gaps in an otherwise continuous crown.
    filled=cv2.morphologyEx(valid.astype('uint8'),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    elev=np.where((filled>0)&(height>1.8)&(height<46),height,0.).astype(np.float32)
    return elev,confirmed,valid

def peaks(height,elev,confirmed,valid,land):
    basal=cv2.GaussianBlur(elev,(7,7),1.04)
    density=box(valid.astype(np.uint8),5)
    # Minimum spacings increase with local crown height. The subsequent
    # competition pass is aware of estimated radius and measured street axes.
    high=(basal>=maxfilter(basal,4))&(basal>=16)
    mid=(basal>=maxfilter(basal,3))&(basal>=8.25)&(basal<16)
    low=(basal>=maxfilter(basal,2))&(basal>=2.55)&(basal<8.25)
    present=valid&(density>.385)&((confirmed>.065)|(land>0)&(density>.78))
    found=present&(high|mid|low)
    found[:15]=False;found[-15:]=False;found[:,:15]=False;found[:,-15:]=False
    y,x=np.nonzero(found)
    def refine(a,b,c):
        curv=a-2*b+c
        return np.clip(.5*(a-c)/np.minimum(curv,-.003),-.45,.45)
    dx=refine(basal[y,x-1],basal[y,x],basal[y,x+1])
    dy=refine(basal[y-1,x],basal[y,x],basal[y+1,x])
    return x,y,dx,dy

def transects(elev,x,y,top):
    # Opposite transects are robust in close tree lines. Stop after two
    # consecutive samples below the shoulder height.
    n=len(x); rays=np.arange(1,14,dtype=np.float32)
    angles=np.arange(16)*np.pi/8
    extent=np.zeros((n,len(angles)),np.float32)
    lower=np.maximum(1.86,.34*top)[:,None]
    for i,angle in enumerate(angles):
        xx=x[:,None]+np.rint(np.cos(angle)*rays).astype(np.int32)
        yy=y[:,None]+np.rint(np.sin(angle)*rays).astype(np.int32)
        below=elev[yy,xx]<lower
        stop=below[:,1:]&below[:,:-1]
        extent[:,i]=np.where(stop.any(axis=1),stop.argmax(axis=1)+.72,12.7)
    widths=extent[:,:8]+extent[:,8:]
    diam=np.percentile(widths,31,axis=1)
    harmonic=np.exp(2j*angles[:8])
    uv=(widths@harmonic)/np.maximum(widths.sum(axis=1),.01)
    return diam,np.abs(uv),np.angle(uv)*.5

def models(xy,attr,height,diam,land):
    x,y=xy.T
    genre=attr['genre']
    group=np.array([GROUPMAP.get(g,'broadleaf') if g is not None else 'unknown' for g in genre],object)
    u=dither(x,y,15)
    unknown=group=='unknown'
    group[unknown]='broadleaf'
    fine=unknown&(land==8)
    group[fine]=np.where(height[fine]/diam[fine]>1.68,'cone','pine')
    # No species is assigned by appearance. Generic measured crown forms
    # may use a nearby deciduous silhouette to avoid repeating one model.
    mixed=unknown&~fine
    group[mixed&(u<.12)]='Acer'
    group[mixed&(u>=.12)&(u<.23)]='Quercus'
    group[mixed&(u>=.23)&(u<.32)&(height<13)]='Tilia'
    group[mixed&(u>=.32)&(u<.4)&(height<12)]='pinnate'
    group[mixed&(height<5.2)&(diam>.83*height)]='low'
    best=np.full(len(x),1.e8);selected=np.zeros(len(x),np.int16)
    ratio=height/diam
    for i,s in enumerate(ALL):
        ii=np.flatnonzero(group==s.group)
        if not len(ii):continue
        sx=np.abs(np.log(diam[ii]/s.d));sz=np.abs(np.log(height[ii]/s.h))
        aspect=np.abs(np.log(ratio[ii]*s.d/s.h))
        stem=attr['stem'][ii]
        difference=np.where(stem>0.,np.abs(stem/height[ii]-s.stem/s.h),0)
        cost=.69*sz+.43*sx+.68*aspect+np.maximum(0,np.maximum(sx,sz)-.64)*1.95+1.53*difference
        cost+=dither(x[ii],y[ii],20+i)*.415
        ok=cost<best[ii]
        selected[ii[ok]]=i
        best[ii[ok]]=cost[ok]
    assert (best<1.e8).all()
    return selected

def nonoverlap(xy,radius,category,top):
    # Reproducible maximum independent set. Authoritative public axes take
    # precedence over inferred canopy peaks. Private gardens can have much
    # denser planting than open stands, especially for smaller trees.
    count=len(radius)
    if count<2:return np.ones(count,bool)
    i,j=cKDTree(xy).query_pairs(float(np.max(radius)*1.65+2.),output_type='ndarray').T
    dist=np.linalg.norm(xy[i]-xy[j],axis=1)
    public=(category<=2)
    limit=np.where(public[i]&public[j],1.90,
             np.maximum(2.85,np.where(public[i]|public[j],.778,.685)*(radius[i]+radius[j])))
    conflict=dist<limit
    i,j=i[conflict],j[conflict]
    priority=(5-category)*100.+top+dither(*xy.T,72)*.021
    # Public+PCRS, public, PCRS, CoSIA+MNS, orthophoto+MNS in that order.
    swap=priority[j]>priority[i]
    better=np.where(swap,j,i);worse=np.where(swap,i,j)
    active=np.ones(count,bool);chosen=np.zeros(count,bool)
    for _ in range(10):
        winners=active.copy()
        winners[worse]=False
        chosen[winners]=True
        active[winners]=False
        active[worse[winners[better]]]=False
        if not active.any():break
        retain=active[better]&active[worse]
        better,worse=better[retain],worse[retain]
    return chosen

def reconstruct(ctx,rasters,bounds,core,blocks):
    x0,y0,x1,y1=bounds
    e0,n0,e1,n1=core
    height,rgb,land=rasters
    elev,green,support=score_grid(height,rgb,land)
    survey=ctx.inventory
    xy,attr=survey.subset((x0+15,y0+15,x1-15,y1-15))
    public_count=len(xy)
    px,py,dx,dy=peaks(height,elev,green,support,land)
    inferred=np.column_stack([x0+px+.5+dx,y1-py-.5-dy]).round(3)
    xy=np.concatenate([xy,inferred])
    attr=np.concatenate([attr,np.zeros(len(px),dtype=attr.dtype)])
    attr['genre'][public_count:]=None
    attr['essence'][public_count:]=None
    x,y=xy.T
    ix=np.floor(x-x0).astype(np.int32);iy=np.floor(y1-y).astype(np.int32)
    count=len(ix)
    if not count:return {},{}
    kind=land[iy,ix]
    public=attr['aid']>0
    pcrs=attr['pid']>0
    category=np.select([public&pcrs,public,pcrs,kind>0],[0,1,2,3],default=4).astype(np.int16)
    # Robust top in the central 3 x 3 m, with a larger window for large axes.
    top=maxfilter(elev,1)[iy,ix]
    outer=maxfilter(elev,2)[iy,ix]
    large=(attr['d']>=7)|(attr['h']>=13)
    top=np.where(large,np.maximum(top,.974*outer),top)
    occupancy=box(support.astype(np.uint8),5)[iy,ix]
    subsequent=attr['plant']>=2023
    recent=attr['year']>=2023
    missing=top<1.9
    top=top+np.where(top>1.8,.39,0.)
    keep=np.ones(count,bool)
    central=(x>=e0)&(x<e1)&(y>=n0)&(y<n1)
    diagnostics={'candidats':int(central.sum()),'public':int((central&public).sum())}
    def remove(label,v):
        diagnostics[label]=int((keep&v&central).sum())
        keep[v]=False
    remove('hors_communes',~shapely.intersects_xy(ctx.boundary,x,y))
    remove('pilote',in_pilot(x,y))
    # No duplicate across the pilot boundary, including axes shifted by a
    # later topographic correction. Bare planting sites do not spawn a peak.
    loc=(x>842340)&(x<843660)&(y>6518640)&(y<6519560)
    if loc.any():
        dup=np.zeros(count,bool);dup[loc]=survey.pilot.query(xy[loc])[0]<np.where(category[loc]<=2,2.4,5.2)
        remove('voisin_pilote',dup)
    remove('sans_cime_pcrs',(category==2)&(missing|(occupancy<.18)|(top<2.8)))
    remove('ancien_sans_cime',public&~recent&~subsequent&missing&~pcrs)
    remove('pic_pres_souche',(category>=3)&(survey.vacant.query(xy,distance_upper_bound=3.35)[0]<3.35))
    remove('pic_fragile',(category>=3)&((top<3.65)|(occupancy<.36)))
    remove('ortho_fragile',(category==4)&((top<5.4)|(green[iy,ix]<.64)|(occupancy<.47)))
    remove('hauteur_incoherente',~np.isfinite(top)|(top>47.))
    # For catalogue trees, favor the record in case of replacement or
    # strong disagreement with neighbours. Preserve pruned pollards.
    h0=attr['h'];d0=attr['d']
    trustworthy=(top>.50*h0)&(top<1.48*h0+1.5)&~subsequent&~missing
    weight=np.where(attr['year']<2022,.58,np.where(attr['year']<=2023,.36,.19))
    h=np.where(h0>1.7,h0+np.where(trustworthy,(top-h0)*weight,0.),np.where(top>1.8,top,3.8))
    h=np.clip(h,2.3,42.)
    diameter,elongation,angle=transects(elev,ix,iy,h)
    prior=np.minimum(17.,.46*h+1.55)
    radius_assisted=np.clip(.37*prior+.63*diameter,np.maximum(1.7,.215*h),np.minimum(19.2,.69*h+1.9))
    width_ok=trustworthy&(diameter>=.57*d0)&(diameter<=1.51*d0)
    d=np.where(d0>=1.15,d0+np.where(width_ok,.58*weight*(diameter-d0),0),radius_assisted)
    # Tall clipped standards are retained at their measured width. Only
    # implausible extremes are limited to preserve usable trunk thickness.
    d=np.clip(d,np.maximum(1.22,h*.168),np.minimum(26.,1.24*h+1.1))
    u=dither(x,y,7)
    a=np.where((elongation>.036)&~subsequent,np.minimum(1.18,1.+.87*elongation),.956+u*.098)
    yaw=np.where((elongation>.036)&~subsequent,np.rad2deg(angle)+np.where(u>.5,180.,0.)+13*(u-.5),360*u)%360.
    model=models(xy,attr,h,d,kind)
    # Keep aspect close to a physically plausible habit even in noisy data.
    sizes=DIM[model]
    scales=np.column_stack([d*a/sizes[:,1],d/(a*sizes[:,1]),h/sizes[:,0]])
    scales=np.clip(scales,.20,3.25)
    r=.5*sizes[:,1]*scales[:,:2].max(axis=1)
    h=sizes[:,0]*scales[:,2]
    base=np.maximum(attr['dbh'],sizes[:,3]*scales[:,:2].max(axis=1))*.8
    for name,obstacles in blocks.items():
        if not len(obstacles) or not keep.any():continue
        ii=np.flatnonzero(keep)
        margin={'chaussee':.095,'bati':.24,'murs':.084,'eau':.115}[name]
        safe=base[ii]+margin+np.where(category[ii]>=3,.42,0)
        hits=obstacles.query(shapely.points(xy[ii]),predicate='dwithin',distance=safe)[0]
        discard=np.zeros(count,bool);discard[ii[hits]]=True
        remove(name,discard)
    # Resolve duplicate peaks and overlaps before clipping the processing
    # halo. The next block sees the same points with the same priorities.
    idx=np.flatnonzero(keep)
    chosen=nonoverlap(xy[idx],r[idx],category[idx],h[idx])
    discard=np.zeros(count,bool);discard[idx[~chosen]]=True
    remove('doublon',discard)
    retained=keep&central
    ii=np.flatnonzero(retained)
    in_park=np.zeros(len(ii),bool)
    if len(ii):
        in_park[ctx.park.query(shapely.points(xy[ii]),predicate='intersects')[0]]=True
    town=ctx.districts(xy[ii])
    assert (town>=0).all()
    z=ctx.terrain(*xy[ii].T)
    ok=np.isfinite(z)&(z>130)&(z<900)
    diagnostics['sans_terrain']=int((~ok).sum())
    ii=ii[ok]
    result=dict(xy=xy[ii],z=z[ok],m=model[ii],cat=category[ii],h=h[ii],radius=r[ii],yaw=yaw[ii],scale=scales[ii],
                attr=attr[ii],park=in_park[ok],district=town[ok],mns=top[ii],cosia=kind[ii])
    diagnostics['poses']=len(ii)
    return result,diagnostics

