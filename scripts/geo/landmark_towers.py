"""Extract façade rhythms from the projected survey and generate the
glazing of the commercial towers. Coordinates and pitches are in metres."""
import numpy as np
from scipy.spatial import ConvexHull
from landmark_crowns import old_slice
from landmark_lighting import panes,remember
import cv2 as cv


def periodic_facade(cloud,tri):
    """Estimate the centre of a circular tower from 3D scan returns, then
    count the common angular rhythm of the terracotta ribs in each storey."""
    from scipy.optimize import least_squares
    from scipy.ndimage import gaussian_filter1d
    from scipy.signal import find_peaks
    lo=tri[:,:,1].min()
    centre=(tri[:,:,[0,2]].max((0,1))+tri[:,:,[0,2]].min((0,1)))/2
    radius=np.ptp(tri[:,:,0])/2
    xyz=cloud.xyz
    mask=(np.abs(np.linalg.norm(xyz[:,[0,2]]-centre,axis=1)-radius)<2.)
    p=xyz[mask][:,[0,2]]
    def resid(a):return np.linalg.norm(p[::9]-a[:2],axis=1)-a[2]
    fit=least_squares(resid,[*centre,radius],loss='soft_l1',f_scale=.2)
    centre=fit.x[:2]
    radius=fit.x[2]
    r=np.linalg.norm(p-centre,axis=1)
    g=cloud.rgb[mask].mean(1)
    az=np.arctan2(p[:,1]-centre[1],p[:,0]-centre[0])
    y=xyz[mask,1]
    sel=(np.abs(r-radius)<.65)&(y>lo+10)
    def rate(t,w,n):return np.histogram(t,bins=n,range=(-np.pi,np.pi),weights=w)[0]
    values=rate(az[sel],g[sel],1024)/np.maximum(1,rate(az[sel],None,1024))
    period=np.arange(52,95)
    axes=np.arange(1024)*np.pi/512.-np.pi
    w=np.exp(-1j*period[:,None]*axes)
    peaks=[]
    for sector in range(12):
        t=sector*np.pi/6.
        window=np.maximum(np.cos(axes-t)-.69,0.)
        centered=values-np.average(values,weights=window)
        peaks.append(period[np.abs(w@(centered*window)).argmax()])
    # Quarter-turn symmetry follows the four faces of the pyramid. Sector
    # votes tolerate shadows, occlusion and slight distortions of the scan.
    bays=4*round(np.median(peaks)/4)
    phase=-np.angle(np.fft.rfft(values)[bays])/bays

    k=np.rint((y-lo)*15.).astype(int)
    use=(k>=0)&(np.abs(r-radius)<.8)
    def sample(data):
        rgb=np.bincount(k[use],weights=data[use])
        total=np.bincount(k[use])
        return gaussian_filter1d(rgb,2.)/np.maximum(1,gaussian_filter1d(total.astype(float),2.))
    tone=sample(g)
    line=sample(r)
    amp=tone+35.*(line-radius)
    ledges=find_peaks(amp,prominence=9.,distance=2.28*15)[0]
    if len(ledges)<8 or not bays:return
    heights=ledges/15.+lo
    steps=np.diff(heights)
    normal=np.flatnonzero((steps>=2.6)&(steps<4.))
    if not len(normal):return
    lobby=heights[normal[0]]
    return centre,bays,phase,heights[normal[0]:],lobby



def pyramid(planes):
    facets=[w for w in planes if .45<w.rot[1,2]<.76 and len(w.rows)==1]
    if len(facets)!=4:return
    periods=[]
    for wall in facets:
        if not hasattr(wall,'color'):continue
        gray=wall.color.mean(2)
        valid=cv.erode(wall.use.astype('u1'),np.ones((5,5),'u1'))
        contrast=gray-cv.GaussianBlur(gray,(0,0),3.)
        harmonic=np.abs(np.fft.rfft((valid*contrast).sum(1)))
        if len(harmonic)>26:
            periods.append(np.argmax(harmonic[8:26])+8)
    if not periods:return
    n=round(np.median(periods))
    for wall in facets:
        # Glazing runs continuously into the hip rails. In local triangle
        # coordinates all three sets of bars have an integer pitch.
        y,x=np.indices(wall.paint.shape)
        a,b,c=wall.uv[0]
        u,v=np.linalg.inv(np.stack([b-a,c-a],axis=1))@(np.stack([x,y]).reshape(2,-1)-a[:,None])
        coords=np.stack([u,v,1-u-v])*n
        strip=np.min(np.abs(coords-np.rint(coords)),axis=0)
        tone=np.where((np.floor(coords).sum(0).astype(int)%2)==0,2,3)
        tone[strip<.082]=1
        tone[np.min(coords,axis=0)<.18]=4
        wall.paint[:]=24+tone.reshape(x.shape)
        # Diffuse roof glow only through clear triangular panes.
        remember(wall,(wall.paint==26)|(wall.paint==27))
        # Horizontal rails are physical so the low sun catches each course.
        left,right,tip=wall.uv[0,np.argsort(wall.uv[0,:,1])]
        if left[0]>right[0]:left,right=right,left
        for frac in np.arange(1,n)/n:
            A=wall.position(left*(1-frac)+tip*frac,.075)
            B=wall.position(right*(1-frac)+tip*frac,.075)
            yield A,B-A,wall.rot[:,1]*.093,.14,6,18


def circular_tower(cloud,tri,planes):
    """The cylinder outline remains the original solid. Locate every fin
    on that solid and use the measured storeys for a continuous UV atlas."""
    yield from pyramid(planes)
    rhythm=periodic_facade(cloud,tri)
    if not rhythm:return
    centre,count,phase,heights,lobby=rhythm
    lo=tri[:,:,1].min()
    hi=heights[-1]
    sections=old_slice(tri,(lo+hi)*.5)
    hull=ConvexHull(sections[:,[0,2]]-centre)
    for i in range(count):
        a=phase+i*np.pi*2/count
        n=np.array([np.cos(a),np.sin(a)])
        alignment=hull.equations[:,:2]@n
        support=alignment>.35
        r=np.min(-hull.equations[support,2]/alignment[support])
        dx,dz=n
        outward=np.array([dx,0,dz])
        side=np.array([dz,0,-dx])
        anchor=np.array([centre[0],0,centre[1]])+outward*(r+.18)
        for base,top,width in [(lo,lobby,.49),(lobby,hi,.34)]:
            if top-base<.5:continue
            yield anchor+np.array([0,base,0])-side*width*.5,side*width,np.array([0,top-base,0]),.41,10,30
    for wall in planes:
        if abs(wall.rot[1,2])>.08:continue
        if wall.origin[1]>=hi:continue
        y=np.arange(wall.size[1])*wall.step+wall.origin[1]
        h=heights[np.clip(np.searchsorted(heights,y)-1,0,len(heights)-1)]
        dist=y-h
        tone=np.full(len(y),30,'u1')
        tone[(dist>0)&(dist<.25)]=32
        tone[(dist>=.25)&(dist<.74)]=33
        tone[(dist>=.74)&(dist<.97)]=34
        tone[(y<lobby-.1)&(y>lobby-.75)]=32
        tone[(y<lobby-.75)]=25
        tone[y>=hi]=34
        wall.paint[:]=tone[:,None]
        # Phase-lock the window mask to the same physical terracotta
        # fins as the extrusion. UV resets cannot split a lit hotel room.
        x,z=wall.origin[[0,2],None]+wall.rot[[0,2],0,None]*np.arange(wall.size[0])*wall.step
        turn=(np.arctan2(z-centre[1],x-centre[0])-phase)%(np.pi*2)*count/(np.pi*2)
        clear=(np.abs(turn-np.rint(turn))>.07)&((tone[:,None]==30)|(tone[:,None]==25))
        panes(wall,clear,turn,np.searchsorted(heights,y)[:,None],62,46)
        wall.features=[]
def dominant_band(signal,step,limits):
    """High precision band fit + phase for glazing survey. Reject weak
    peaks, especially shadow gradients and isolated air intake rows."""
    bands=np.arange(1/limits[1],1/limits[0],.0004)
    d=np.arange(len(signal))*step
    wave=np.exp(-2j*np.pi*bands[:,None]*d)@signal
    magnitude=np.abs(wave)
    best=np.argmax(magnitude)
    if magnitude[best]<3.65*np.median(magnitude) or magnitude[best]<.001:return
    pitch=1./bands[best]
    phase=-np.angle(wave[best])/(np.pi*2)*pitch
    return pitch,phase


def curtain_wall(cloud,tri,planes):
    """Absolute storeys shared by all sides, mullions fitted independently.
    A roof step truncates the upper frame rather than stretching glass."""
    from scipy.ndimage import gaussian_filter1d
    y=cloud.xyz[:,1]
    lo,hi=tri[:,:,1].min(),tri[:,:,1].max()
    sel=(np.abs(cloud.n[:,1])<.28)&(y>lo)&(y<hi)
    if sel.sum()<5000:return
    k=np.rint((y[sel]-lo)*10.).astype(int)
    mean=np.bincount(k,weights=cloud.rgb[sel].mean(1))/np.maximum(1,np.bincount(k))
    storeys=dominant_band(mean-gaussian_filter1d(mean,8.),.1,(2.7,4.4))
    if not storeys:return
    pitch,offset=storeys
    for wall in planes:
        if wall.finish!='glass' or abs(wall.rot[1,2])>.06:continue
        # The retail/gallery podium below the tower has its own structure.
        if wall.size[1]*wall.step<(hi-lo)*.36:continue
        w,h=wall.size
        band=None
        if w*wall.step>9. and hasattr(wall,'color'):
            gray=wall.color.mean(2)
            mask=cv.erode(wall.use.astype('u1'),np.ones((4,4),'u1'))
            signal=((gray-cv.GaussianBlur(gray,(0,0),3.))*mask).sum(0)
            band=dominant_band(signal,wall.step,(.9,2.7))
        span,x0=band or (1.65,-wall.origin@wall.rot[:,0])
        v,u=np.indices((h,w))
        col=(u*wall.step-x0)/span
        level=(v*wall.step+wall.origin[1]-lo-offset)/pitch
        fu=np.abs(col-np.rint(col))*span
        fv=np.abs(level-np.rint(level))*pitch
        # In a low-poly façade only the projecting metal ribs and terminal
        # edges need physical geometry. Variations in glazing remain flat.
        data=wall.paint
        data[:]=26
        data[(np.floor(col)+np.floor(level)*5)%11<4]=27
        data[(np.floor(col)+np.floor(level)*5)%13<2]=25
        data[fv<.48]=25
        data[fv<.18]=27
        data[fu<wall.step*.54]=28
        data[level<.9]=25
        panes(wall,(fu>=wall.step*.54)&(fv>=.48)&(level>=.9),col,level,41)
        if band is None:continue
        for x in np.arange(x0%span,(w-3)*wall.step,span):
            k=round(x/wall.step)
            if k<5:continue
            inside=np.all(wall.mask[:,k-1:k+2],axis=1)
            changes=np.flatnonzero(np.diff(np.r_[False,inside,False]))
            for a,b in changes.reshape(-1,2):
                if (b-a)*wall.step<17:continue
                origin=wall.position(np.array([x/wall.step,a+2]),wall.seam+.145)
                width=wall.rot[:,0]*.105
                height=wall.rot[:,1]*(b-a-4)*wall.step
                yield origin-width*.5,width,height,wall.seam*2+.23,6,18
def opera(v,f,cloud,charts,planes,shifts):
    """Fit the glass barrel in its own coordinate system. The older model
    has a circular roof too, but its springing line sits on the cornice."""
    from scipy.optimize import least_squares
    from scipy.ndimage import gaussian_filter1d
    from scipy.signal import find_peaks
    all_tri=v[f]
    sides=[]
    for rows,rot,a in charts(v,f):
        t=all_tri[rows]
        if t[:,:,1].min()<v[:,1].min()+.43*np.ptp(v[:,1]):continue
        if abs(rot[1,2])>.04 or a<250:continue
        sides.append((a,rows,rot))
    if len(sides)!=2:return
    _,rows,rot=max(sides,key=lambda q:q[0])
    axis,up,normal=rot.T
    p=all_tri[rows]
    local=(p-p[0,0])@rot
    lo=local.min((0,1))
    origin=p[0,0]+rot@lo
    radius=np.ptp(local[:,:,0])*.5
    xyz=(v-origin)@rot
    length=-xyz[xyz[:,1]>2.,2].min()
    x,h,z=((cloud.xyz-origin)@rot).T
    sel=(z<-1)&(z>1.-length)&(h>radius*.34)
    if sel.sum()<500:return
    def residual(q):
        return np.hypot(x[sel]-q[0],h[sel]-q[1])-q[2]
    mid,base,r=least_squares(residual,[radius,1.,radius],loss='soft_l1',f_scale=.1).x
    if not (.83<r/radius<1.17 and 0<base<5.):return
    # Anchor the skirt to the original cornice. All other roof vertices
    # retain their angle, with a radius measured on the public survey.
    for i,(X,Y,Z) in enumerate(xyz):
        if not i or Y<.75:continue
        dx=mid+(X-radius)*r/radius-X
        dy=base+Y*r/radius-Y
        shifts[i]=axis*dx+up*dy
    roof=np.hypot(x-mid,h-base)
    use=(np.abs(roof-r)<1.8)&(h>base+3)&(z<-1)&(z>1-length)
    # Derive structural spacing from the repeated dark transverse ribs.
    k=np.rint(-z[use]*12).astype(int)
    light=cloud.rgb[use].mean(1)
    count=np.bincount(k)
    mean=gaussian_filter1d(np.bincount(k,weights=light),1.2)/np.maximum(1.,gaussian_filter1d(count.astype(float),1.2))
    peak=dominant_band(mean-gaussian_filter1d(mean,7.),1/12.,(3.2,6.8))
    spacing=peak[0] if peak else 4.7
    divisions=round(length/spacing)
    start=origin+axis*(mid-r)+up*base
    for z0 in np.linspace(.28,-length-.08,divisions+1):
        yield start+normal*z0,axis*(2*r),up*r,.19,26,18
    # The central longitudinal skylight is visibly raised above the shell.
    ridge=origin+axis*(mid-1.08)+up*(r+base+.38)
    yield ridge,axis*2.16,-normal*length,.79,6,18
    for side in (-1,1):
        for t0 in np.linspace(.05,1.52,12):
            n=axis*(side*np.cos(t0))+up*np.sin(t0)
            anchor=origin+axis*mid+up*base+n*(r+.09)
            width=-normal*length
            height=np.cross(n,width/length)*.094
            yield anchor,width,height,.68,6,18
    # Recover the silhouettes of the statues against the entrance gable.
    grid=np.arange(0.,2*radius,.15)
    values=np.array([h[(z>2.4)&(np.abs(x-X)<.15)&(h<5)].max(initial=0.) for X in grid])
    idx=find_peaks(gaussian_filter1d(values,1.),height=2.5,distance=18,prominence=.19)[0]
    if 5<=len(idx)<=12:
        for i in idx:
            point=origin+normal*3.1+axis*(grid[i]-.64)
            yield point,axis*1.28,up*values[i],.69,27,6
        yield origin+normal*3.4+axis*1.23,axis*(radius*2-2.46),up*.71,.94,5,6
    yield from opera_arcade(v,f,cloud,charts,planes,origin,rot)
    for wall in planes:
        if wall.finish!='glass':continue
        yq,xq=np.indices(wall.paint.shape)
        points=wall.position(np.stack([xq,yq],axis=-1),0)
        local=(points-origin)@rot
        if np.max(local[:,:,1])<.9:continue
        X,Y,Z=np.moveaxis(local,2,0)
        if abs(normal@wall.rot[:,2])>.94:
            tint=np.where((Y%3.1)<.27,28,25)
            tint[(X%1.3)<.13]=26
        else:
            arc=np.arctan2(Y,X-radius)*r
            tint=np.where((arc%.84)<.29,26,25)
            tint[(Z%(length/divisions))<.21]=24
            tint[(Z%1.31)<.12]=27
        wall.paint[:]=tint
        # A continuous low glow from the vault. The ribs stay dark.
        remember(wall,tint==25)
def crystal(cloud,v,f,planes,shades):
    """Distinguish the glass atrium from the folded stainless envelope.
    Measure runs of cool translucent glass along the hull's principal axis.
    Clip the atrium lattice to each actual triangular panel in its own plane,
    with one common 3D grid across the joins and independent of atlas UVs.
    """
    import shapely as sh
    xz=v[:,[0,2]]
    origin=xz.mean(0)
    axis=np.linalg.svd(xz-origin,full_matrices=False)[2][0]
    u=(cloud.xyz[:,[0,2]]-origin)@axis
    h=cloud.xyz[:,1]
    lo=v[:,1].min()
    height=np.ptp(v[:,1])
    # Infer the stone terrace from the dominant horizontal level in the base.
    slabs=(np.abs(cloud.n[:,1])>.86)&(h<lo+.30*height)&(h>lo)
    if slabs.sum()<100:return
    # The terrace is a broad horizontal plane. The nearest wall foot is
    # often on a lower service level, where the survey also sees the quay.
    deck=[wall for wall in planes if wall.rot[1,2]>.99 and wall.origin[1]<lo+.3*height]
    if not deck:return
    top=max(deck,key=lambda w:w.mask.sum()*w.step**2).origin[1]
    indices=np.floor(u/5).astype(int)
    bins=[]
    for i in np.unique(indices):
        sel=(indices==i)&(h>top+1.)
        if sel.sum()<200:continue
        r,g,b=np.median(cloud.rgb[sel],axis=0)
        if b-r>=10 and r<105:bins.append(i)
    if not bins:return
    spans=np.split(bins,np.where(np.diff(bins)!=1)[0]+1)
    run=max(spans,key=len)
    if len(run)<4:return
    direction=1 if np.mean(run)<0 else -1
    along=axis*direction
    across=np.array([-along[1],along[0]])
    edge=max(run*5*direction)+2.5*(1+direction)
    def local(q):
        p=q[...,[0,2]]-origin
        return p@along,p@across,q[...,1]-top
    def grid(q):
        a,b,y=local(q)
        # Diagonal struts on both the pitched and the vertical panes.
        t=.64*a+.88*y
        return np.stack((b+t,b-t),axis=-1)
    # Estimate glazing rhythm from the spectral contrast of the survey.
    glass=(u*direction<edge)&(h>top+1.5)
    freq=[]
    for coords in grid(cloud.xyz[glass]).T:
        k=np.rint((coords-coords.min())*12).astype(int)
        signal=np.bincount(k,weights=cloud.rgb[glass].mean(1))/np.maximum(1,np.bincount(k))
        low=cv.GaussianBlur(signal[:,None],(1,0),10.)[:,0]
        fit=dominant_band(signal-low,1/12.,(3.1,5.25))
        if fit:freq.append(fit[0])
    pitch=np.median(freq) if freq else 4.2
    tri=v[f]
    au,_,elev=local(tri.mean(1))
    glass=(au<edge)&(elev>.55)
    shades[:]=np.where(glass,26,np.where(elev<.25,21,22))
    frames=[]
    for wall in planes:
        normal=wall.rot[:,2]
        points=tri[wall.rows]
        a,b,y=local(points)
        atrium=np.mean(glass[wall.rows])>.5
        if np.max(y)<.6:
            # Distinct darker concrete plinth and public raised terrace.
            tone=21 if abs(normal[1])>.65 else 20
            if wall.finish=='glass' and abs(normal[1])<.24:continue
            wall.paint[:]=tone
            continue
        if not atrium and np.mean(y)<.5:continue
        iy,ix=np.indices(wall.paint.shape)
        world=wall.position(np.stack([ix,iy],axis=-1),0)
        wall.features=[]
        if not atrium:
            # Keep small verified strips of side glazing below the cloud.
            if wall.finish=='glass' and abs(normal[1])<.3 and np.median(y)<.28*height:continue
            wall.finish='steel'
            # Stagger the short joints in the brushed stainless sheets.
            a,b,y=local(world)
            r=(.74*a+.76*b)/3.2
            c=(y+.32*a-.45*b)/1.98
            r+=np.floor(c)%2*.5
            tone=22 if normal[1]>.28 else 21
            tint=np.full(iy.shape,tone,dtype='u1')
            if normal[1]>.28:tint[(np.floor(c)*11+np.floor(r)*7)%41<1]=tone-1
            tint[(np.abs(c-np.rint(c))<.037)&(normal[1]>.28)]=21
            wall.paint[:]=tint
            continue
        wall.finish='glass'
        s=grid(world)/pitch
        U,V=np.moveaxis(s,2,0)
        tint=np.where((np.floor(U)+np.floor(V))%3==0,26,25)
        tint[np.abs(U*2-np.rint(U*2))<.045]=27
        tint[np.abs(V*2-np.rint(V*2))<.045]=27
        tint[np.min(np.abs(s-np.rint(s)),axis=2)<.038]=28
        wall.paint[:]=tint
        remember(wall,(tint==25)|(tint==26))
        if np.prod(wall.size)*wall.step**2<8.:continue
        # A family of equally spaced 3D planes intersects the actual
        # CityGML facets. Intersections across folds meet at the same seam.
        surface=sh.union_all(sh.polygons(wall.uv))
        for dim in range(2):
            gradient=s[0,1,dim]-s[0,0,dim],s[1,0,dim]-s[0,0,dim]
            length=np.linalg.norm(gradient)
            if length<1.e-5:continue
            line=np.array([-gradient[1],gradient[0]])/length
            extent=np.linalg.norm(wall.size)+1.
            limits=grid(points)[...,dim]/pitch
            for n in range(int(np.ceil(limits.min())),int(np.floor(limits.max()))+1):
                center=np.array(gradient)*(n-s[0,0,dim])/length**2
                cut=sh.LineString([center-line*extent,center+line*extent])
                for path in sh.get_parts(cut.intersection(surface)):
                    if path.length*wall.step<1.6 or path.geom_type!='LineString':continue
                    a,b=wall.position(np.array([path.coords[0],path.coords[-1]]),.12+wall.seam)
                    w=b-a
                    up=np.cross(normal,w)*.117/np.linalg.norm(w)
                    frames.append((a-up*.5,w,up,.24+2*wall.seam,6,18))
    yield from sorted(frames,key=lambda q:-np.linalg.norm(q[1]))[:315]
def opera_arcade(v,f,cloud,charts,planes,origin,rot):
    """Match the two projecting ledges of the portico to the depth returns
    and pair every arcade of the existing colonnade with a piano nobile bay.
    The outer pavilions are separate staggered planes in the city model.
    """
    from scipy.ndimage import gaussian_filter1d
    from scipy.signal import find_peaks
    side,up,normal=rot.T
    local=(v-origin)@rot
    spans=[]
    for rows,R,area in charts(v,f):
        if normal@R[:,2]<.96 or area<9:continue
        face=local[f[rows]]
        lo,hi=face.min((0,1)),face.max((0,1))
        if lo[2]<.7 or lo[1]>local[:,1].min()+.45:continue
        spans.append((lo,hi))
    bays=sorted([(a[0]+b[0])*.5 for a,b in spans
                 if 1.8<b[0]-a[0]<3.2 and 4.<b[1]-a[1]<7.])
    if len(bays)<6:return
    pitch=np.median(np.diff(bays))
    if not 2.85<pitch<4.6:return
    x,h,z=((cloud.xyz-origin)@rot).T
    # Look for the two real horizontal maxima in the projecting cornice.
    deck=max(spans,key=lambda t:t[1][0]-t[0][0])
    dx=deck[1][2]
    base=deck[0][1]
    sel=(x>deck[0][0])&(x<deck[1][0])&(z>dx-.6)&(h>base)&(h<.2)
    if sel.sum()<360:return
    k=np.rint((h[sel]-base)*10).astype(int)
    hist=np.bincount(k,weights=z[sel])/np.maximum(1,np.bincount(k))
    filtered=gaussian_filter1d(hist,2.)
    peaks=find_peaks(filtered,distance=44,prominence=.34)[0]
    peaks=sorted(sorted(peaks,key=lambda p:-filtered[p])[:2])
    if len(peaks)!=2:return
    middle,top=base+np.asarray(peaks)/10.
    if not (5.<middle-base<9. and 8.<top-middle<12.5):return
    for X in bays:
        facade=[(a,b) for a,b in spans if a[0]<X<b[0] and b[1]>-2.]
        if not facade:continue
        a,b=facade[0]
        width=min(pitch,b[0]-a[0])
        x0=np.clip(X-width*.5,a[0],b[0]-width)
        corner=origin+side*x0+normal*(b[2]+.79)
        yield corner+up*base,side*width,up*(middle-base),1.33,28,6
        yield corner+up*middle,side*width,up*(top-middle),1.33,29,6
        yield corner+up*top,side*width,up*(-top),1.33,30,6
    for wall in planes:
        if normal@wall.rot[:,2]<.9:continue
        pts=local[f[wall.rows]]
        if pts[:,:,2].mean()<.5 or pts[:,:,1].min()>.5:continue
        wall.paint[:]=9
        wall.features=[]
        wall.framed=True
def green_shell(v,f,cloud,charts,planes,shades,shifts):
    """Anticipate deep funnel-shaped openings only when a ring of triangular
    facets is already present in the input shell and the photomesh confirms
    recessed blue glass. Do not cut holes through a wall or an occupied roof.
    """
    sides=[R for rows,R,a in charts(v,f) if abs(R[1,2])<.02 and a>430.]
    strongest=None
    for R in sides:
        local=v@R
        local-=np.array([local[:,0].min(),local[:,1].min(),local[:,2].max()])
        x,y,z=local.T
        w,h=x.max(),y.max()
        # Mid-ring plus the original central control point. Exclude roof
        # terraces and the covered ground-floor entrances.
        inside=(z<-.85)&(z>-7.)&(y>h*.17)&(y<h*.8)&(x>w*.1)&(x<w*.9)
        split=np.array_split(np.argsort(x[inside]),2)
        if len(split[0])<10:continue
        pos=np.flatnonzero(inside)
        if min(np.ptp(x[pos[s]]) for s in split)<6.:continue
        if x[pos[split[1]]].min()-x[pos[split[0]]].max()<3.:continue
        if strongest is None or inside.sum()>strongest[0]:strongest=(inside.sum(),R,inside,local)
    if strongest is None:return
    _,R,inside,local=strongest
    base=v[0]@R-local[0]
    x,y,z=local.T
    void=inside[f].any(1)
    surface=np.flatnonzero(void)
    inset=np.flatnonzero((z>-.5)&np.isin(np.arange(len(v)),np.unique(f[surface])))
    X,H,D=(cloud.xyz@R-base).T
    # Keep each closed rim separate. The first ring bounds the aperture,
    # the next ring and its centre are adjusted to the measured cavity.
    cuts=[]
    inner=np.flatnonzero(inside)
    mid=np.median(x[inner])
    for sign in (-1,1):
        ids=inner[(x[inner]-mid)*sign>0]
        border=inset[(x[inset]-mid)*sign>0]
        if len(ids)<10 or len(border)<8:return
        centre=local[border,:2].mean(0)
        radius=np.ptp(local[border,:2],axis=0)*.5
        samples=((X-centre[0])/radius[0])**2+((H-centre[1])/radius[1])**2
        core=(samples<.52)&(D>-.62*radius.max())&(D<-.5)
        if core.sum()<125 or np.median(D[core])>-1.2:return
        rgb=np.median(cloud.rgb[core],axis=0)
        if rgb[2]<rgb[0]+4:return
        cuts.append((ids,border,centre,radius))
    panel={k:w for w in planes for k in w.rows}
    covered=set()
    for ids,border,centre,radius in cuts:
        # Project the two short axes from the survey. Keep each vertex
        # shared by all facets; no coincident geometry is introduced.
        for i in ids:
            if i==0:continue
            local_disk=(np.hypot(X-x[i],H-y[i])<.86)&(D>-7.8)&(D<.1)
            if local_disk.sum()<5:continue
            shift=float(np.clip(np.median(D[local_disk])-z[i],-2.4,.78))
            shifts[i]=R[:,2]*shift
        faces=np.flatnonzero(np.isin(f,ids).any(1))
        for j in faces:
            # Overall colour classes by normal and illumination. The
            # lime-green lower sill reflects daylight into the reveal.
            ring=np.count_nonzero(inside[f[j]])
            h=np.mean(y[f[j]])
            shades[j]=24 if ring==3 else (25 if ring==2 else 43)
            if h<centre[1]-.52*radius[1] and ring<3:shades[j]=46
            if j in panel:covered.add(panel[j])
        angles=np.arctan2(y[border]-centre[1],x[border]-centre[0])
        loop=border[np.argsort(angles)]
        for i,j in zip(loop,np.roll(loop,-1)):
            span=v[j]-v[i]
            length=np.linalg.norm(span)
            if length<.45:continue
            outward=np.cross(span,R[:,2])/length*.29
            yield v[i]+R[:,2]*.115,span,outward,.23,5,42
    planes[:]=[w for w in planes if w not in covered]
    # Replace the generic ribbon windows with a perforated green skin. The
    # two regularly sampled coordinates run across triangle and UV seams.
    for wall in planes:
        normal=wall.rot[:,2]
        wall.framed=True
        if abs(normal[1])>.70:
            wall.paint[:]=45 if normal[1]>0 else 43
            continue
        if abs(normal[1])>.10:continue
        yy,xx=np.indices(wall.paint.shape)
        P=wall.position(np.stack([xx,yy],axis=-1),0)@R-base
        a,b,d=np.moveaxis(P,2,0)
        U=a if abs(normal@R[:,2])>.8 else d
        cells=np.floor(U/.91)
        rows=np.floor(b/.75)
        # Uniform thin horizontal joints and alternating recessed facets.
        hatch=((cells*11+rows*7+np.floor(cells*.24))%9)<4
        tint=np.where(hatch,45,46)
        thickness=np.abs(b%3.8-.14)
        tint[thickness<.16]=44
        tint[(b<3.85)&(U%2.1>.22)]=25
        tint[(b<1.09)]=43
        wall.paint[:]=tint
        panes(wall,tint==25,U/2.1,0,300,67)
