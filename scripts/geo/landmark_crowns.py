"""Identify isolated historic roof crowns in the 2023 aerial mesh.

A candidate must be close to an ellipse across multiple height contours and
actually taper above a sizeable drum. Reject rectangular towers, roof ridges,
vegetation, and fragments on the edges of the survey.
"""
import numpy as np
import cv2 as cv
import math
from dataclasses import dataclass
from scipy.ndimage import median_filter


@dataclass
class Crown:
    center: np.ndarray
    sections: list
    top: float


def slices(cloud,step=.23):
    pos=cloud.xyz[:,[0,2]]
    origin=pos.min(0)
    x,z=np.rint((pos-origin)/step).astype(int).T
    image=np.zeros((z.max()+1,x.max()+1),'f')
    np.maximum.at(image,(z,x),cloud.xyz[:,1])
    image=cv.morphologyEx(image,cv.MORPH_CLOSE,np.ones((7,7),'u1'))
    # Examine only the upper skyline. Do not recover objects at street level.
    cutoff=max(np.percentile(cloud.xyz[:,1],55),image.max()-49.)
    for height in np.arange(np.floor(image.max()),cutoff,-.5):
        loops,_=cv.findContours((image>=height).astype('u1'),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)
        for contour in loops:
            area=cv.contourArea(contour)*step**2
            if len(contour)<14 or area<2.8 or area>900.:continue
            (x0,z0),(w,h),angle=cv.fitEllipse(contour)
            if w<h*.51:continue
            p=contour[:,0].astype('f')-[x0,z0]
            s,c=math.sin(math.radians(angle)),math.cos(math.radians(angle))
            radial=np.linalg.norm((p@[[c,-s],[s,c]])/[w*.5,h*.5],axis=1)
            deviation=np.median(np.abs(radial-1.))
            if deviation>.055:
                _,(rw,rh),theta=cv.minAreaRect(contour)
                # Several of Lyon's celebrated domes are curved square
                # mansards, not surfaces of revolution.
                if rw>rh:
                    rw,rh,theta=rh,rw,theta+90.
                s,c=math.sin(math.radians(theta)),math.cos(math.radians(theta))
                uv=np.abs(p@[[c,-s],[s,c]])
                a,b=np.percentile(uv,95,axis=0)
                rectangular=np.max(uv/[max(a,1),max(b,1)],axis=1)
                error=np.median(np.abs(rectangular-1))
                if error<.049 and np.percentile(np.abs(rectangular-1),85)<.135:
                    angle,w,h,deviation=theta,2*a,2*b,-error
                elif deviation>.076:continue
            center=origin+np.array([x0,z0])*step
            if min(x0,z0,image.shape[0]-z0,image.shape[1]-x0)<w*.41:continue
            yield center,float(height),float(w*step*.5),float(h*step*.5),float(angle),deviation


def detect(cloud):
    markers=[]
    for center,y,a,b,angle,error in slices(cloud):
        for c in markers:
            last=c.sections[-1]
            if abs(y-last[0])>2. or np.linalg.norm(center-c.center)>min(1.25,b*.31):continue
            if b>last[2]*2.2 and last[2]>2.5:continue
            c.sections.append((y,a,b,angle,error))
            c.center=c.center*.65+center*.35
            break
        else:
            markers.append(Crown(center,[(y,a,b,angle,error)],y))
    selected=[]
    for c in sorted(markers,key=lambda marker:-marker.top):
        data=np.asarray(c.sections)
        # A broad semicircular zinc cap can merge with the surrounding
        # roof in under six metres. Require a stronger lateral fit there.
        compact=(len(data)>=11 and data[-1,1]>6.2 and data[-1,1]>2.*data[0,1]
                 and np.percentile(np.abs(data[:,4]),90)<.05)
        if (len(data)<13 and not compact) or data[:,1].max()<2.45:continue
        if data[-1,1]<data[0,1]*1.47:continue
        if np.median(np.abs(data[data[:,1]>2.,4]))>.052:continue
        if any(np.linalg.norm(d.center-c.center)<max(d.sections[-1][2],data[-1,2])*1.15 for d in selected):
            continue
        selected.append(c)
    return selected
def section_shape(c):
    """Fit the lower, widest part of a crown independently of the finial.
    Estimate the heading with 90-degree symmetry to handle square sections."""
    rows=np.asarray(c.sections)
    lower=rows[rows[:,1]>.62*rows[:,1].max()]
    square=np.median(lower[:,4])<0
    if not square:return False,0.
    box=lower[lower[:,4]<0]
    heading=np.angle(np.exp(1j*np.deg2rad(4*box[:,3])).mean())/4
    return True,float(heading)


def old_slice(tri,y):
    a=tri.reshape(-1,3)
    b=tri[:,[1,2,0]].reshape(-1,3)
    hit=(a[:,1]<y)&(b[:,1]>=y)
    a,b=a[hit],b[hit]
    return a+(b-a)*((y-a[:,1])/(b[:,1]-a[:,1]))[:,None]


def intercept(c,cloud,tri):
    """Measured sections plus the old CityGML support. Keep the whole old
    model inside the ornamental shell, including the tip of each steeple."""
    square,angle=section_shape(c)
    s,b=math.sin(angle),math.cos(angle)
    rot=np.array([[b,-s],[s,b]])
    center=c.center
    max_radius=max(row[2] for row in c.sections)
    cloud_pt=cloud.xyz
    dist=np.linalg.norm(cloud_pt[:,[0,2]]-center,axis=1)
    top=cloud_pt[(dist<2.)&(cloud_pt[:,1]>c.top-3),1].max(initial=c.top)
    # landmark_scan keeps a six-metre allowance for small roof finials.
    top=min(top,tri[:,:,1].max()+6.)
    bounds=np.abs((tri[:,:,[0,2]]-center)@rot)
    local=tri[(bounds.min(1).max(1)<2.*max_radius)&(tri[:,:,1].max(1)>c.sections[-1][0]-2)]
    peak=local.reshape(-1,3)
    old_top=peak[np.linalg.norm(peak[:,[0,2]]-center,axis=1)<2.,1].max(initial=0.)
    top=max(top,old_top+.09)
    y0=c.sections[-1][0]
    nearby=cloud_pt[(dist<1.6*max_radius)&(cloud_pt[:,1]>=y0-.5)]
    rows=[]
    for y,a,b,theta,error in reversed(c.sections):
        if square:
            if math.cos(math.radians(theta)-angle)**2<.5:a,b=b,a
        else:a=b=(a+b)*.5
        if y<top-.08:rows.append((y,a,b))
    # Continue through narrow ornaments where contour fitting is unstable.
    for y in np.arange(c.top+.5,top-.12,.5):
        cut=nearby[np.abs(nearby[:,1]-y)<.32]
        if len(cut)<6:continue
        r=np.linalg.norm(cut[:,[0,2]]-center,axis=1)
        radius=np.percentile(r,72)
        if radius<max_radius*.62:rows.append((y,radius,radius))
    rows.append((top,.065,.065))
    output=[]
    for y,a,b in rows:
        hit=old_slice(local,y+.001)
        uv=np.abs((hit[:,[0,2]]-center)@rot)
        # Exclude skirt and ridge neighbours as the building grows wider
        # below an isolated cap. Preserve true width across the drum itself.
        limit=max(a,b)*1.32+.34
        use=np.linalg.norm(uv,axis=1) if not square else uv.max(1)
        uv=uv[use<limit]
        if len(uv):
            if square:
                u,v=uv.max(0)
                a,b=max(a,min(u,a*1.33+.13)),max(b,min(v,b*1.33+.13))
            else:
                radius=np.linalg.norm(uv,axis=1).max()
                a=b=max(a,min(radius,a*1.16+.12))
        output.append([y,a+.105,b+.105])
    # Suppress local measurement jitter, retaining overhanging cornices.
    values=np.asarray(output)
    values[:,1:]=np.maximum(values[:,1:]-.085,median_filter(values[:,1:],size=(3,1),mode='nearest'))
    # A thin profile approximated to 13 cm is sufficient even immediately
    # beneath a crown. Both dimensions must agree on every retained section.
    keep={0,len(values)-1}
    def split(i,j):
        if j<=i+1:return
        m=values[i+1:j]
        t=(m[:,0:1]-values[i,0])/(values[j,0]-values[i,0])
        delta=m[:,1:]-(values[i,1:]*(1-t)+values[j,1:]*t)
        errors=np.abs(delta).max(1)
        k=errors.argmax()
        if errors[k]>.13 or values[j,0]-values[i,0]>6.:
            k=i+k+1
            keep.add(k)
            split(i,k)
            split(k,j)
    split(0,len(values)-1)
    profile=values[sorted(keep)]
    return square,angle,profile


def arcade(c,cloud,tri):
    """Find a drum and its angular rhythm in the scan. Estimate the number of
    arches and azimuth from a common Fourier peak in luminance and recess."""
    if section_shape(c)[0]:return
    shape=np.asarray(c.sections)
    wide=shape[shape[:,1]>.85*shape[:,1].max()]
    radius=wide[:,1:3].mean()
    ledge=wide[:,0].max()
    if np.ptp(wide[:,0])<7. or radius<3.:return
    # A series of tall, nearly cylindrical storeys terminating at a parapet.
    if np.ptp(wide[:,1])>radius*.12:return
    xyz=cloud.xyz
    x,z=(xyz[:,[0,2]]-c.center).T
    dist=np.hypot(x,z)
    reach=(dist>radius*.48)&(dist<radius*1.16)&(xyz[:,1]>ledge-46)&(xyz[:,1]<ledge)
    r=dist[reach]
    light=cloud.rgb[reach].astype(float).mean(1)
    az=np.arctan2(z[reach],x[reach])
    frequencies=np.arange(5,19)
    stripes=[]
    for k in range(46):
        hit=np.abs(ledge-xyz[reach,1]-k-.5)<.63
        theta=az[hit]
        if len(theta)<60:break
        covered=np.histogram(theta,bins=32,range=(-math.pi,math.pi))[0]
        if (covered>1).sum()<14:break
        signal=light[hit]/110+r[hit]/radius
        # Aggregate evenly by azimuth. Highly decorated arches have many
        # more survey triangles than their smooth stone piers.
        ix=np.floor((theta+math.pi)*144/(2*math.pi)).astype(int)%144
        weighted=np.bincount(ix,signal,minlength=144)
        counts=np.bincount(ix,minlength=144)
        valid=counts>0
        theta=(np.flatnonzero(valid)+.5)*(2*math.pi)/144-math.pi
        signal=weighted[valid]/counts[valid]
        coeff=(np.exp(-1j*frequencies[:,None]*theta)@(signal-signal.mean()))/len(theta)
        stripes.append((coeff,np.median(r[hit])))
    if len(stripes)<15:return
    frequency=np.array([v[0] for v in stripes[:15]])
    best=np.abs(frequency.mean(0)).argmax()
    order=frequencies[best]
    amp=frequency[:,best]
    if abs(amp.mean())<.075:return
    # A dark reveal lies half a period from the brightest pier.
    angle=(math.pi-np.angle(amp.mean()))/order
    magnitude=np.real(amp*np.exp(-1j*np.angle(amp.mean())))
    rows=np.flatnonzero(magnitude>.45*magnitude.max())
    if not len(rows):return
    top=ledge-rows[0]
    sill=ledge-rows[-1]-1.
    shaft=ledge-len(stripes)+.5
    support=old_slice(tri,ledge-4)
    d=np.linalg.norm(support[:,[0,2]]-c.center,axis=1)
    r=max(radius,d[d<radius*1.29].max(initial=0.))+.16
    return order,angle,r+.13,shaft,sill,top,ledge


def gilded_figure(cloud,tri,c,top,profile):
    """Distinguish a gilded figure from a crossbar. Gold extends for at least
    three metres with a broad, strongly anisotropic centre and a narrow tip.
    Use the predominant horizontal axis as the spread of the mantle."""
    if np.max(profile[-1,1:])>1. or top-profile[0,0]<6.:return
    xyz=cloud.xyz
    chosen=(xyz[:,1]>top-7.)&(xyz[:,1]<top+.1)
    local=xyz[chosen]
    rgb=cloud.rgb[chosen].astype(float)
    uv=local[:,[0,2]]-c.center
    keep=np.linalg.norm(uv,axis=1)<1.9
    gold=(rgb[:,0]-rgb[:,2]>23)&(rgb[:,0]-rgb[:,1]>5)
    y=local[:,1]
    measured=keep&gold
    if measured.sum()<120:return
    low,high=np.percentile(y[measured],[2,98])
    if high-low<3. or top-high>1.:return
    points=uv[measured&(y>low+.23*(top-low))&(y<low+.69*(top-low))]
    if len(points)<60:return
    values,axes=np.linalg.eigh(np.cov(points.T))
    if values[1]<2.2*values[0]:return
    axis=axes[:,1]
    axis*=1 if axis[1]>=0 else -1
    breadth=np.ptp(np.percentile(points@axis,[2,98]))
    if not 1.65<breadth<.74*(top-low):return
    # Keep the whole original pedestal inside the base of the mantle.
    close=np.linalg.norm(tri[:,:,[0,2]]-c.center,axis=2)<1.6
    support=tri[close,1].max(initial=0.)
    start=max(low-.1,support+.04)
    if top-start<3.4:return
    base=np.array([c.center[0],start,c.center[1]])
    width=np.array([axis[0],0.,axis[1]])*breadth
    return base,width,np.array([0.,top-start,0.]),.1,9,36


def roof_ornaments(cloud,c,slices,theta,tri,profile):
    """Continue the measured square roof profile through isolated, high
    contrast dormers. A lantern is the narrow upright above that cap."""
    axis=np.array([np.cos(theta),np.sin(theta)])
    lateral=np.array([-axis[1],axis[0]])
    basis=np.stack([axis,lateral],axis=1)
    H=cloud.xyz[:,1]
    uv=(cloud.xyz[:,[0,2]]-c.center)@basis
    y0,a,b=slices[0]
    slim=np.linalg.norm(uv,axis=1)<max(a,b)*1.6
    tips=H[slim]
    xy=uv[slim]
    colors=cloud.rgb[slim]
    if min(a,b)<5.4:return slices
    if max(a,b)>10.:
        added=[]
        # Decorative urns merge into the masonry in silhouette. Estimate
        # the missing lower 1–3 m from clean regions along both midlines.
        for h in y0-np.arange(.5,4.,.5):
            strips=[]
            tones=[]
            for j,half in enumerate((a,b)):
                mask=(np.abs(tips-h)<.34)&(np.abs(xy[:,1-j])<half*.72)
                coord=np.abs(xy[:,j])
                mask&=(coord>half*.73)&(coord<half*1.3)
                if mask.sum()<30:break
                strips.append(np.percentile(coord[mask],80))
                tones.append(np.median(colors[mask].mean(1)))
            if len(strips)<2 or np.median(tones)>110:break
            old=old_slice(tri,h)
            extent=np.abs((old[:,[0,2]]-c.center)@basis)
            nearby=extent[(extent[:,0]<a*1.29)&(extent[:,1]<b*1.29)]
            if len(nearby):strips=np.maximum(strips,nearby.max(0))
            added.append([h,*(np.asarray(strips)+.15)])
        if added:slices=np.vstack([added[::-1],slices])
        height=slices[0,0]
        u=np.array([axis[0],0.,axis[1]])
        v=np.array([lateral[0],0.,lateral[1]])
        # Small raised lead surrounds, in one line parallel to the ridge.
        # Their number is inferred from the recurring bright ridges.
        for side in (-1,1):
            d=xy[:,0]*side
            low=(tips>height)&(tips<height+3.1)
            mask=low&(d>a*.68)&(d<a*1.18)&(np.abs(xy[:,1])<b*.91)
            if mask.sum()<120:continue
            k=np.rint((xy[mask,1]+b)*8.).astype(int)
            bright=np.maximum(colors[mask].mean(1)-73,0.)
            values=np.bincount(k,weights=bright,minlength=round(2*b*8)+1)
            total=np.bincount(k,minlength=len(values))
            from scipy.ndimage import gaussian_filter1d
            from scipy.signal import find_peaks
            ratio=gaussian_filter1d(values,1.8)/np.maximum(1,gaussian_filter1d(total.astype(float),1.8))
            peaks=find_peaks(ratio,distance=2.55*8,prominence=3.,height=8.)[0]/8.-b
            widths=slices[:,1]
            r=np.interp(height+.4,slices[:,0],widths)
            # Pairs flank a large central stone cartouche. A bright stone
            # vase at either hip should not become an additional dormer.
            pairs=peaks[(np.abs(peaks)>.155*b)&(np.abs(peaks)<.88*b)]
            if len(pairs)<2:continue
            order=np.sort(np.abs(pairs))
            outer=np.max(order)
            inner=np.min(order)
            if outer-inner<2.:inner=outer*.43
            for pos in (-outer,-inner,inner,outer):
                width=-v*side*1.29
                loc=np.array([c.center[0],height+.78,c.center[1]])+u*(r+.14)*side+v*pos
                profile(loc-width*.5,width,np.array([0.,1.61,0.]),1.26,36,12)
        # Keep the cap dark. Its projecting gilded pins, seen from below,
        # belong to the stone cornice rather than the very first roof layer.
    # A small luminous lantern between the main roof and the finial.
    top=slices[-1,0]
    narrow=slices[(slices[:,0]>y0+(top-y0)*.44)&(slices[:,1]<a*.51)]
    if not len(narrow):return slices
    low=narrow[0,0]
    mask=(tips>low)&(tips<top-2.)&(np.linalg.norm(xy,axis=1)<3.6)
    if mask.sum()<80:return slices
    ladder=np.arange(low,top-1.,.25)
    scores=[]
    for y in ladder:
        use=mask&(np.abs(tips-y)<.34)
        scores.append(float(np.median(colors[use])) if use.sum()>10 else 128.)
    i=np.argmin(scores)
    if scores[i]>96:return slices
    floor=max(low,ladder[i]-1.4)
    ceil=min(top-1.6,floor+3.51)
    if ceil-floor<1.6:return slices
    width=np.interp(floor,slices[:,0],slices[:,1])*2
    depth=np.interp(floor,slices[:,0],slices[:,2])*2
    if width>8. or depth>8.:return slices
    for direction in (-1,1):
        for j in [0,1]:
            n=basis[:,j]*direction
            normal=np.array([n[0],0.,n[1]])
            edge=np.array([n[1],0.,-n[0]])*([depth,width][j]+.15)
            loc=np.array([c.center[0],floor,c.center[1]])+normal*([width,depth][j]*.5+.09)
            profile(loc-edge*.5,edge,np.array([0.,ceil-floor,0.]),1.14,37,12)
    return slices


def fit_belfries(cloud,v,f,shifts):
    """Where all around the shaft is observed, contract overly broad
    polygonal CityGML drums to a common observed radius. Never displace
    a courtyard wall, roof or stair on the basis of an isolated return.
    """
    for c in detect(cloud):
        drum=arcade(c,cloud,v[f])
        if drum is None:continue
        n,angle,r,base,sill,top,ledge=drum
        xz=cloud.xyz[:,[0,2]]-c.center
        radial=np.linalg.norm(xz,axis=1)
        ring=(cloud.xyz[:,1]>sill+1.)&(cloud.xyz[:,1]<top-.5)
        ring&=(radial>r*.38)&(radial<r)
        if ring.sum()<500:continue
        measured=np.percentile(radial[ring],98)
        az=np.arctan2(xz[ring,1],xz[ring,0])
        if np.histogram(az,bins=16,range=(-math.pi,math.pi))[0].min()<10:continue
        if not measured*.99<r<measured*1.6:continue
        d=v[:,[0,2]]-c.center
        dist=np.linalg.norm(d,axis=1)
        # Identify the drum's two matching horizontal rings and only the
        # lower vertices which project to the same planar column.
        outer=(dist>measured*.93)&(dist<r+.08)
        upper=(v[:,1]>top-.35)&(v[:,1]<ledge)&outer
        if upper.sum()<10:continue
        xy=d[upper]
        from scipy.spatial import cKDTree
        dd,_=cKDTree(xy).query(d)
        same=(dd<.215)&(v[:,1]>base-10.)
        ids=np.flatnonzero(same&(dist>measured+.06))
        if not len(ids):continue
        for i in ids:
            if not i or i in shifts:continue
            u,w=d[i]*((measured+.06)/dist[i]-1.)
            shifts[i]=np.array([u,0.,w])
        # The old, lower brass cross is kept under the calibrated finial,
        # otherwise its arms can poke out sideways through the spire.
        old=(dist>0.36)&(dist<2.1)&(v[:,1]>ledge+6.)
        for i in np.flatnonzero(old):
            if not i or i in shifts:continue
            u,w=d[i]*(.23/dist[i]-1.)
            shifts[i]=np.array([u,0.,w])


def belfry_lights(cloud,c,drum,profile):
    """Measure rows of smaller lights on exposed sides of a stone shaft.
    Vote over the observed azimuths. An isolated dark blemish is not a bay.
    """
    from scipy.signal import find_peaks
    from scipy.ndimage import gaussian_filter1d
    n,angle,r,base,sill,top,ledge=drum
    p=cloud.xyz
    mask=(p[:,1]>base+.1)&(p[:,1]<sill-1.6)
    d=np.linalg.norm(p[:,[0,2]]-c.center,axis=1)
    mask&=(d<r*1.12)&(d>r*.48)
    if mask.sum()<250:return
    q=p[mask][:,[0,2]]-c.center
    az=np.arctan2(q[:,1],q[:,0])
    light=cloud.rgb[mask].mean(1)
    level=p[mask,1]
    y=np.rint((level-base)*10).astype(int)
    scores=[]
    def estimate(mask):
        hist=np.bincount(y[mask],minlength=y.max()+1)
        values=np.bincount(y[mask],weights=light[mask],minlength=y.max()+1)
        count=gaussian_filter1d(hist.astype(float),2.1)
        return count,gaussian_filter1d(values,2.1)/np.maximum(.01,count)
    for k in range(n):
        pos=np.abs(np.angle(np.exp(1j*(az-angle-k*math.pi*2./n))))*4.4
        a,centre=estimate(pos<.35)
        b,stone=estimate((pos>.7)&(pos<1.38))
        scores.append((stone-centre)*(a>.36)*(b>.39))
    # The rhythmic cluster must be tall, narrow and legible on more than
    # one exposed face. The shared peak elevation suppresses survey jitter.
    scores=np.asarray(scores)
    response=np.mean(np.clip(scores,0.,130.),axis=0)
    peaks,props=find_peaks(response,height=9.,distance=30,width=4.,prominence=6.)
    for j,k in enumerate(peaks):
        rise=np.clip(props['widths'][j]*.105,.78,1.4)
        width=min(1.,rise*1.04)
        votes=np.flatnonzero(np.max(scores[:,max(0,k-2):k+3],axis=1)>29.)
        if len(votes)<2:continue
        for i in votes:
            a=angle+i*math.pi*2./n
            u=np.array([math.sin(a),0.,-math.cos(a)])
            normal=np.array([math.cos(a),0.,math.sin(a)])
            origin=np.array([c.center[0],base+k*.1-rise*.5,c.center[1]])+normal*(r+.14)
            profile(origin-u*width*.5,u*width,np.array([0.,rise,0.]),.42,38,6)


def cross_axis(cloud,c,top):
    q=cloud.xyz[:,[0,2]]-c.center
    mask=(np.linalg.norm(q,axis=1)<1.86)&(cloud.xyz[:,1]>top-2.4)
    if mask.sum()<20:return 0.
    values,axes=np.linalg.eigh(np.cov(q[mask].T))
    return math.atan2(axes[1,1],axes[0,1]) if values[1]>values[0]*2 else 0.


def packet(cloud,v,f,profile,ornate=False):
    """Little-endian sections relative to the same CityGML origin. Per row:
    elevation, half-span in each local direction, and material class."""
    import struct
    records=[]
    tri=v[f]
    for c in detect(cloud):
        box,theta,slices=intercept(c,cloud,tri)
        if len(slices)<3 or slices[0,0]<np.min(v[:,1])+8:continue
        if ornate and box:
            slices=roof_ornaments(cloud,c,slices,theta,tri,profile)
        drum=arcade(c,cloud,tri)
        if drum is not None:
            n,angle,r,base,sill,top,ledge=drum
            belfry_lights(cloud,c,drum,profile)
            # One ledge at the scanned rim. Do not duplicate the old cap.
            tower=slices[slices[:,0]>ledge+.1]
            # Preserve the measured finial height. A broad return just below
            # the tip is a crossbar: do not lathe it into a flying disc.
            apex=tower[-1,0]
            theta=cross_axis(cloud,c,apex)
            slender=tower[:,0]>apex-2.85
            tower[slender,1:]=np.minimum(tower[slender,1:],.28)
            slices=np.vstack([[ledge,r+.4,r+.4],tower])
            if len(slices)<3:continue
        elif not box:
            figure=gilded_figure(cloud,tri,c,slices[-1,0],slices)
            if figure is not None:
                profile(*figure)
                base=figure[0][1]
                width=np.linalg.norm(figure[1])*.35
                slices=np.vstack([slices[slices[:,0]<base-.15],[base,width,width]])
        delta=np.rint((c.center-v[0,[0,2]])*100.).astype(int)
        data=struct.pack('<hhhBBB',*delta,round(theta*1000),box,len(slices),0 if drum is None else n)
        if drum is not None:
            data+=struct.pack('<hHhhhh',round(angle*1000),round(r*100),
                              *[round((y-v[0,1])*100) for y in (base,sill,top,ledge)])
        dx=cloud.xyz[:,0]-c.center[0]
        dz=cloud.xyz[:,2]-c.center[1]
        selected=(dx*dx+dz*dz<4.*np.max(slices[:,1:])**2)&(cloud.xyz[:,1]>=slices[0,0]-1)
        heights=cloud.xyz[selected,1]
        color=cloud.rgb[selected]
        for j,(y,a,b) in enumerate(slices):
            next_y=slices[min(len(slices)-1,j+1),0]
            rgb=color[(heights>=y-.15)&(heights<=next_y+.15)]
            r,g,blue=np.median(rgb,axis=0) if len(rgb) else [85,85,85]
            # Faceted zinc and raised stone trim. The sparse gilded figures
            # and finials receive their own warm material.
            shade=14 if j%3!=1 else 15
            if ornate and box:shade=12 if j%4 else 13
            if j<len(slices)-1:
                slope=abs(a-slices[j+1,1])/max(.01,next_y-y)
                if slope<.26 and r>95 and r+5>blue:shade=9
                if slope>1.3:shade=10
            if r>blue+20 and r>g+5 and a<2.1:shade=40
            if drum is not None:shade=13 if j else 14
            if y>=slices[-1,0]-1.15:shade=40
            data+=struct.pack('<hHHB', round((y-v[0,1])*100),round(a*100),round(b*100),shade)
        records.append(data)
    return bytes([len(records)])+b''.join(records)
