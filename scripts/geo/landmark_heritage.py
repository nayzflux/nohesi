"""Survey architectural groups larger than the individual CityGML planes.
Use the official photomesh as a dimensional reference, never a texture."""
import cv2 as cv
import numpy as np
from scipy.spatial import cKDTree
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d
import shapely as sh


class UnobservedFront(ValueError):
    pass


class Front:
    def __init__(self,tri,rot,cloud,width=None,step=.10):
        self.rot=rot
        self.step=step
        local=(tri-tri[0,0])@rot
        lo,hi=local.min((0,1)),local.max((0,1))
        if width:
            lo[0],hi[0]=(lo[0]+hi[0])*.5+np.array([-width,width])*.5
        self.origin=tri[0,0]+rot[:,:2]@lo[:2]
        self.h=hi[1]-lo[1]
        self.w=hi[0]-lo[0]
        self.u=rot[:,0]
        self.n=rot[:,2]
        self.up=rot[:,1]
        w,h=np.ceil((hi[:2]-lo[:2])/step).astype(int)
        xyz=(cloud.xyz-self.origin)@rot
        select=(xyz[:,0]>=0)&(xyz[:,0]<w*step)&(xyz[:,1]>=0)&(xyz[:,1]<h*step)&(np.abs(xyz[:,2])<5.8)
        xyz=xyz[select]
        rgb=cloud.rgb[select]
        if len(xyz)<120:raise UnobservedFront("Insufficient façade returns")
        uv=np.stack(np.meshgrid(np.arange(w)*step,np.arange(h)*step),axis=-1)
        dist,idx=cKDTree(xyz[:,:2]).query(uv,k=6)
        dep=xyz[idx,2]
        choose=np.argmax(dep-dist*2.,axis=2)
        face=np.take_along_axis(idx,choose[:,:,None],axis=2)[:,:,0]
        self.valid=dist[:,:,0]<.36
        self.depth=xyz[face,2]
        self.gray=cv.GaussianBlur(rgb[face].mean(2).astype('f'),(0,0),1.35)
        self.gray[~self.valid]=110.

    def at(self,x,y,d=0):
        return self.origin+self.u*x+self.up*y+self.n*d

    def feature(self,kind,x,y,w,h,d=.39,tint=6,depth=None):
        return self.at(x-w*.5,y,d),self.u*w,self.up*h,depth or d+.16,kind,tint

def rose(front):
    gray=front.gray.clip(0,255).astype('u1')
    p=front.step
    circles=cv.HoughCircles(gray,cv.HOUGH_GRADIENT,1,6/p,param1=55,param2=30,minRadius=round(3.5/p),maxRadius=round(6.5/p))
    if circles is None:return
    y,x=np.indices(gray.shape)
    for X,Y,R in circles[0]:
        if not .40*gray.shape[0]<Y<.77*gray.shape[0]:continue
        d=np.hypot(x-X,y-Y)/R
        rim=(d>1.0)&(d<1.17)
        glass=d<.83
        if not rim.any() or not glass.any() or np.mean(front.valid[glass])<.7:continue
        if np.median(front.depth[rim])-np.median(front.depth[glass])<.44:continue
        if np.median(gray[rim])-np.median(gray[glass])<17.:continue
        return float(X*p),float(Y*p),float(R*p)


def gothic_front(front):
    measured=rose(front)
    if not measured:return
    x,y,r=measured
    p=front.step
    depth=np.median(front.depth[round(1./p):round(6.5/p)],axis=0)
    d=gaussian_filter1d(depth,sigma=.37/p)
    peaks,props=find_peaks(-d,distance=1.5*r/p,prominence=.95,width=1.4/p,rel_height=.6)
    # Require symmetry around the rose and the three recessed portals. A
    # church side wall or an unbroken block never receives a carved façade.
    if len(peaks)!=3 or abs(peaks[1]*p-x)>r*.37:return
    steps=np.diff(peaks)*p
    if np.ptp(steps)>r*.6 or min(steps)<r*1.6:return
    widths=props["widths"]
    if widths[1]<max(widths[0],widths[2]):return
    left,right=front.support
    yield front.feature(13,x,y-r,r*2,r*2,.83)
    for X,W in zip(peaks,widths):
        middle=np.median(front.depth[:,int(X-.15*W):int(X+.15*W)],axis=1)
        band=np.median(front.depth[:,int(X-.9*W):int(X+.9*W)],axis=1)
        diff=gaussian_filter1d(band-middle,.34/p)
        signal=np.flatnonzero(diff[:round(.58*y/p)]>.48)
        if not len(signal):continue
        height=p*signal[-1]
        width=min(W*p*1.33,min(steps)*.93)
        if height<width:continue
        yield front.feature(14,X*p,.04,width,height,1.43)
    # The return of the recesses gives the shared gallery altitude.
    horizontal=np.median(front.depth[:,int((x-r*2)/p):int((x+r*2)/p)],axis=1)
    j=round(.56*y/p)
    stop=round((y-r)/p)
    level=(j+np.argmax(horizontal[j:stop]))*p
    span=right-left
    mid=(left+right)*.5
    yield front.feature(17,mid,level-.24,span,1.43,1.24)
    yield front.feature(5,mid,y+r*1.37,span,.48,.86)
    for a,b in zip(peaks[:-1],peaks[1:]):
        centre=(a+b)*.5*p
        yield front.feature(16,centre,.18,1.13,level-.12,1.35)
        yield front.feature(16,centre,level+1.25,1.07,y+r*1.3-level-1.6,.68)
    for i,X in enumerate(peaks):
        if i!=1:
            yield front.feature(1,X*p,level+2.25,r*.49,r*1.55,.61)
            yield front.feature(16,X*p-1.68,level+2.,.57,r*1.8,.73)
            yield front.feature(16,X*p+1.68,level+2.,.57,r*1.8,.73)
        top=front.h-(4.8 if i!=1 else 5.2)
        yield front.feature(1,X*p,top-r*.96,r*.47,r*.99,.34)
    for X in [left+.62,right-.62]:
        yield front.feature(16,X,.03,1.28,level,.96)
        yield front.feature(16,X,level+.54,1.17,.92*front.h-level-1.4,.51)


def tracery(front):
    p=front.step
    gray=front.gray
    w,h=front.w,front.h
    side=cv.morphologyEx(gray,cv.MORPH_CLOSE,np.ones((1,round(3.3/p)),'u1'))
    tone=1-(gray+5)/(side+5)
    y0,y1=round(.43*h/p),round(.81*h/p)
    peaks,props=find_peaks(gaussian_filter1d(tone[y0:y1].mean(0),.21/p),distance=1.2/p,prominence=.15,width=.55/p)
    slices=[]
    for x in peaks:
        val=gaussian_filter1d(tone[:,x],.21/p)
        rel=np.flatnonzero((val>.21)&(np.arange(len(val))>.33*h/p))
        if not len(rel):continue
        runs=np.split(rel,np.flatnonzero(np.diff(rel)>3)+1)
        run=max(runs,key=len)
        slices.append([x*p,run[0]*p,run[-1]*p])
    groups=[]
    for a,b,c in zip(slices,slices[1:],slices[2:]):
        lengths=np.diff([a[0],b[0],c[0]])
        points=np.array([a,b,c])
        if not (1.3<min(lengths) and max(lengths)<2.6 and np.ptp(lengths)<.59):continue
        if np.ptp(points[:,2])>1.4:continue
        _,base,top=np.median(points,axis=0)
        if top-base<5.4:continue
        groups.append((b[0],base,top,np.mean(lengths)))
    if len(groups)<2:return
    coords=np.array(groups)
    pitch=np.median(np.diff(coords[:,0]))
    x0,sill,top,interval=np.median(coords,axis=0)
    if pitch<5.5*interval:return
    # A shadowed bay is extrapolated only when the image agrees with the
    # other piers on at least one of its three tall recesses.
    centres=list(coords[:,0])
    for candidate in [min(centres)-pitch,max(centres)+pitch]:
        if not pitch*.3<candidate<w-pitch*.3:continue
        if any(abs(x-candidate)<interval*1.25 and abs(Y-top)<1.1 for x,y,Y in slices):
            centres.append(candidate)
    centres.sort()
    width=interval*3
    for x in centres:
        yield front.feature(15,x,sill,width,top-sill,.67)
    for a,b in zip(centres,centres[1:]):
        centre=(a+b)*.5
        yield front.feature(16,centre,sill-1.94,pitch*.143,h-sill+.42,.98)
    yield front.feature(17,(centres[0]+centres[-1])*.5,h-2.27,
                        min(w-.4,pitch*len(centres)),1.62,.76)
    yield front.feature(5,(centres[0]+centres[-1])*.5,sill-1.8,
                        min(w-.4,pitch*len(centres)),.44,.78)


def align_projections(v,front,profiles,offsets):
    """Some original walls carry a full-height box in place of a window
    triplet. Flatten it only with strong measured visibility through the
    entire span and no corresponding projection in the 2023 survey. Every
    facet shares the same updated vertices, including the cap and sides."""
    local=(v-front.origin)@front.rot
    p=front.step
    for start,u,up,depth,kind,tint in profiles:
        if kind!=15:continue
        X,Y,_=(start+u*.5-front.origin)@front.rot
        h,w=np.linalg.norm(up),np.linalg.norm(u)
        ys=slice(round(Y/p),round((Y+h)/p))
        xs=slice(round((X-w*.46)/p),round((X+w*.46)/p))
        valid=front.valid[ys,xs]
        if valid.mean()<.93:continue
        if np.percentile(front.depth[ys,xs][valid],96)>.28:continue
        hits=(np.abs(local[:,0]-X)<w*.74)&(local[:,2]>.5)&(local[:,2]<6.5)
        high=local[hits&(local[:,1]>Y+h)]
        if len(high)<2 or np.ptp(high[:,0])<w*.76 or np.ptp(high[:,2])>.34:continue
        if np.max(high[:,2])<2.8:continue
        for i in np.flatnonzero(hits):
            if i:offsets[i]=-front.n*local[i,2]*.978


def heritage(ident,v,f,cloud,charts,planes,offsets):
    tri=v[f]
    for rows,rot,a in charts(v,f):
        if abs(rot[1,2])>.018:continue
        points=tri[rows]
        if ident==16 and a>1000 and np.ptp(points[:,:,1])>25.:
            try:front=Front(points,rot,cloud)
            except ValueError:continue
            profiles=list(tracery(front))
            if not profiles:continue
            align_projections(v,front,profiles,offsets)
            for wall in planes:
                if rows[0] in wall.rows:
                    # Remove the old fragmented projections only on the part
                    # of the plane now represented by the complete triplet.
                    cut=min(p[0][1] for p in profiles)-.27
                    y=(cut-wall.origin[1])/wall.step
                    wall.paint[round(y):]=10
                    wall.features=[q for q in wall.features if q[4]<y]
            yield from profiles
        elif ident==16 and len(rows)>30 and np.ptp(points[:,:,1])>25.:
            try:front=Front(points,rot,cloud)
            except ValueError:continue
            yield from pediment(front,v,f[rows].ravel())
        elif ident==56 and a>600 and np.ptp(points[:,:,1])>36.:
            try:front=Front(points,rot,cloud,width=49.)
            except ValueError:continue
            local=(v-front.origin)@rot
            same=(np.abs(local[:,2])<.64)&(local[:,1]>-2.)
            if not np.any(same):continue
            front.support=local[same,0].min(),local[same,0].max()
            yield from gothic_front(front)


def stairs(v,f,charts,profiles):
    # Rebuild flights on genuinely sloping entrance ramps. Exclude roof
    # facets by requiring an outward-facing edge on the building perimeter.
    tri=v[f]
    # Landings attach to a portico or colonnade. Its local reference
    # height rejects pitched roofs and descending basement foundations.
    portals=[p[0] for p in profiles if p[4] in (7,8)]
    if not portals:return
    landing=np.median(np.stack(portals),axis=0)
    for rows,rot,a in charts(v,f):
        if not .67<rot[1,2]<.94 or a<20:continue
        slope=tri[rows]
        side=rot[:,0]
        outward=rot[:,2].copy()
        outward[1]=0.
        outward/=np.linalg.norm(outward)
        origin=slope[0,0]
        local=(slope-origin)@np.column_stack([side,outward])
        low,high=slope[:,:,1].min(),slope[:,:,1].max()
        if not -.65<landing[1]-high<4.2:continue
        if np.linalg.norm(slope.mean((0,1))-landing)>23.:continue
        if high-low<.39 or high-low>6. or high>v[:,1].min()+20.:continue
        # The lower end is on the outside of an exposed building face.
        u0,u1=local[:,:,1].min(),local[:,:,1].max()
        if u1<((v-origin)@outward).max()-8.:continue
        if np.ptp(local[:,:,0])<6.:continue
        region=sh.union_all(sh.polygons(local),grid_size=.003).buffer(.018)
        step_count=round((high-low)/.166)
        rise=(high-low)/step_count
        tread=(u1-u0)/step_count
        if not .125<tread<.53:continue
        for i in range(step_count):
            top=high-i*rise
            z=u0+tread*(i+.98)
            across=sh.LineString([[-200.,z],[200.,z]])
            for span in sh.get_parts(region.intersection(across)):
                if span.length<.28:continue
                l,_,r,_=span.bounds
                start=origin+side*l+outward*z
                start[1]=top-rise+.05
                yield start,side*(r-l),np.array([0.,rise,0.]),tread+.02,18,6
        if high-low<1.6:continue
        # Handrails stand on common strips from first tread to last. Never
        # run a rail over a diagonal or across an intermediate landing.
        cuts=[]
        for t in np.linspace(.05,.95,9):
            z=u0+(u1-u0)*t
            part=region.intersection(sh.LineString([[-200,z],[200,z]]))
            if part.geom_type!='LineString' or part.is_empty:break
            cuts.append(part.bounds)
        if len(cuts)!=9:continue
        left,right=max(q[0] for q in cuts),min(q[2] for q in cuts)
        if right-left<6.:continue
        for x in [left+.36,right-.36]:
            start=origin+side*x+outward*(u0+tread*.5)
            start[1]=high+.02
            run=outward*(u1-u0-tread)
            run[1]=-(high-low)+rise
            yield start,run,np.array([0.,.92,0.]),.08,19,6
def pediment(front,v,ids):
    # The upper gable is bounded by the edge at the springing line
    # and the peak. Read both directly from the original profile.
    local=(v-front.origin)@front.rot
    relevant=(np.abs(local[:,2])<.17)&(local[:,0]>-.4)&(local[:,0]<front.w+.4)
    relevant&=local[:,1]>front.h*.74
    top=local[ids[relevant[ids]]]
    if len(top)<3:return
    gable=top[np.abs(top[:,0]-front.w*.5)>front.w*.34]
    if len(gable):
        base=gable[:,1].max()
        if 2.4<front.h-base<front.w*.41:
            yield front.feature(21,front.w*.5,base,front.w,front.h-base,.45)
            yield front.feature(17,front.w*.5,base-1.11,front.w,.97,.45)
    # A stone-faced entrance to the crypt can interrupt the outside stairs.
    # Require two elevated corners of the same slab near the portal axis.
    middle=np.abs(local[:,0]-front.w*.5)<front.w*.17
    below=local[middle&(local[:,1]<0)&(local[:,2]>front.w*.3)]
    if not len(below):return
    face=below[below[:,2]>below[:,2].max()-.62]
    if len(face)<4:return
    threshold=face[:,1].min()
    lintel=face[face[:,1]>threshold+2.7]
    if len(lintel)<2:return
    x=np.mean(lintel[:,0])
    width=np.ptp(lintel[:,0])
    height=lintel[:,1].min()-threshold
    if 2.3<width<5.2 and height>width*.95:
        yield front.feature(20,x,threshold,width*.91,height,face[:,2].max()+.13,depth=.68)


def back_wall(v,f,columns,charts):
    # A recessed portico usually lies in deep shadow of the colonnade.
    # Follow the measured rhythm of the columns, keeping the entrance
    # on the monumental stair's axis. The ironwork itself is stylised.
    piers=np.array([p[0] for p in columns if p[4]==7])
    if len(piers)<8:return
    centre=piers.mean(0)
    for rows,rot,a in charts(v,f):
        if abs(rot[1,2])>.03:continue
        origin=v[f[rows][0,0]]
        wall=(v[f[rows]]-origin)@rot
        lo,hi=wall.min((0,1)),wall.max((0,1))
        along,up,normal=rot.T
        uv=(centre-origin)@rot
        if not 1.6<uv[2]<11. or abs(uv[1]-lo[1])>.83:continue
        stations=np.sort((piers-origin)@along)
        pitch=np.median(np.diff(stations))
        if hi[0]-lo[0]<.95*np.ptp(stations):continue
        height=hi[1]-lo[1]
        yield origin+lo[0]*along+lo[1]*up+normal*.38,along*(hi[0]-lo[0]),up*height,.53,22,6
        for i in range(0,len(stations)-1,2):
            x=(stations[i]+stations[i+1])*.5
            w=pitch*.78
            if x-w*.5<lo[0] or x+w*.5>hi[0]:continue
            main=abs(x-uv[0])<pitch*1.55
            offset=.18 if main else 1.26
            base=origin+along*(x-w*.5)+up*(lo[1]+offset)+normal*.55
            yield base,w*along,up*(height-offset-1.1),.68,23 if main else 24,6
        # The cornice facing the river spans all surveyed column capitals.
        from_axis=centre+along*(stations[0]-uv[0]-.45)+normal*.78
        top=np.median([p[2][1] for p in columns if p[4]==7])
        yield from_axis+up*(top+.28),along*(np.ptp(stations)+.9),up*.37,1.3,5,6
        # Find the wall panels supporting the colonnade, leaving the full
        # gap of the monumental stairs. Restore the entablature on the two
        # ledges instead of treating the triangular bevel as a bare roof.
        for panel,R,area in charts(v,f):
            if normal@R[:,2]<.99:continue
            piece=(v[f[panel]]-centre)@rot
            low,high=piece.min((0,1)),piece.max((0,1))
            span=high-low
            if not (.45<low[2]<1.6 and span[2]<.5 and span[0]>6*pitch):continue
            a=centre+along*low[0]+up*low[1]+normal*(high[2]+.14)
            if abs(high[1])<.2 and span[1]>3:
                yield a,along*span[0],up*span[1],.68,39,6
                # The two inner edges of the podium flank the top flight.
                base=a+along*(span[0]-1.09 if high[0]<0 else 1.09)
                yield base+up*(span[1]-.06),along*1.13,up*.86,1.31,59,6
            elif low[1]>=top-.15 and span[0]>19*pitch:
                kind=40 if low[1]<top+.65 else 57
                yield a,along*span[0],up*span[1],.7,kind,6
                if kind==40:
                    # Measure the overhanging bevel and rebuild its visible
                    # lion-head frieze on the outer edge, not in the wall.
                    front=(v-centre)@rot
                    raised=front[(front[:,1]>high[1]-.05)&(front[:,1]<high[1]+2.1)&(front[:,2]>.5)]
                    if len(raised):
                        depth=raised[:,2].max()+.04
                        x0,x1=raised[:,0].min(),raised[:,0].max()
                        start=centre+along*x0+up*high[1]+normal*depth
                        yield start,along*(x1-x0),up*(raised[:,1].max()-high[1]),1.83,58,6
        return
