"""Lightweight skyline projection of a compiled near packet, independent of atlas streaming."""
import numpy as np
import struct
import base64
import zlib


def glass_courses(v,f,charts,paint,atlas,uv,shades):
    """Estimate a shared story module from horizontal bands in the compiled
    near atlas. Reconstruct only the main curtain-wall panels into geometry
    for the skyline. No imagery, UVs or textures are stored at this LOD."""
    import shapely as sh
    h,w=atlas.shape
    coords=np.zeros((len(f),3,2))
    coords[paint]=uv/8.
    p=v[f]
    valid=[]
    for ids,R,area in charts(v,f):
        if abs(R[1,2])>.015 or area<380.:continue
        patch=p[ids]
        y=patch[:,:,1]
        if np.ptp(y)<45.:continue
        anchor=patch[0,0]
        local=(patch-anchor)@R
        offset=local[:,:,2].max()+.19
        if np.ptp(local[:,:,2])>.27:continue
        shell=sh.union_all(sh.polygons(local[:,:,:2]),grid_size=.003)
        x0,y0,x1,y1=shell.bounds
        if x1-x0<5.4:continue
        use=np.array(ids)[paint[ids]]
        if not len(use):continue
        # The largest triangle determines an affine map into the atlas.
        # All triangles of a single chart share the same transformation.
        tri=(p[use]-anchor)@R
        index=np.abs(np.linalg.det(np.diff(tri[:,:,:2],axis=1))).argmax()
        source=tri[index,:,:2]
        uvw=np.linalg.solve(np.column_stack([source,np.ones(3)]),coords[use[index]])
        ys=np.arange(y0,y1,.15)
        xs=np.linspace(x0,x1,min(85,round((x1-x0)*3)))
        u,y=np.meshgrid(xs,ys)
        px,py=np.moveaxis(np.rint(np.stack([u,y,np.ones_like(u)],axis=2)@uvw).astype(int),2,0)
        data=atlas[py.clip(0,h-1),px.clip(0,w-1)]
        known=sh.contains_xy(shell,u,y)
        if known.mean()<.4:continue
        score=np.mean((data>=24)&(data<=29)&known)/known.mean()
        if score<.6:continue
        shades[ids]=26
        feature=((data==25)&known).sum(1)/np.maximum(1,known.sum(1))
        valid.append((feature,ys+anchor[1],R,shell,anchor,offset))
    if not valid:return
    heights=np.concatenate([q[1] for q in valid])
    light=np.concatenate([q[0]-q[0].mean() for q in valid])
    # DFT on irregularly sampled storeys. Reject planes lacking a consistent
    # floor cadence, e.g. continuous clear glass on lobbies or stairs.
    periods=np.arange(2.82,4.27,.01)
    coeff=np.exp(-2j*np.pi*heights[None,:]/periods[:,None])@light
    k=np.abs(coeff).argmax()
    if abs(coeff[k])<.044*len(light):return
    pitch=periods[k]
    phase=-np.angle(coeff[k])/(2*np.pi)*pitch
    for _,_,R,shell,anchor,offset in valid:
        a,b,c,d=shell.bounds
        bottom=b+np.mod(phase-b-anchor[1],pitch)
        for y in np.arange(bottom,d-.34,pitch):
            for run in sh.get_parts(sh.LineString([[a,y],[c,y]]).intersection(shell)):
                if run.length<3.6:continue
                l,_,r,_=run.bounds
                base=anchor+R@np.array([l,y-.2,offset])
                values=np.stack([base-v[0],R[:,0]*(r-l),R[:,1]*.48])
                yield np.rint(values*100).astype('<i2').tobytes()+bytes([42,25])


def luminous_bays(v,f,charts,paint,mask,uv,shades):
    """Reuse only larger lit rooms of the four curtain-wall towers.
    Discard narrow slivers, dark rooms and non-rectangular fragments. The
    chart's actual UV transform keeps the panels stable over tile changes.
    """
    import cv2 as cv
    import shapely as sh
    coords=np.zeros((len(f),3,2))
    coords[paint]=uv/8.
    for ids,R,area in charts(v,f):
        if abs(R[1,2])>.015 or area<120. or not np.all(paint[ids]):continue
        pos=v[f[ids]]
        anchor=pos[0,0]
        tri=(pos-anchor)@R
        if np.ptp(tri[:,:,1])<20. or np.ptp(tri[:,:,2])>.21:continue
        # The atlas contains both transposed and upright chart patches.
        # Estimate the affine UV transform on the largest triangle.
        source=coords[ids]
        idx=np.abs(np.linalg.det(np.diff(source,axis=1))).argmax()
        M=np.linalg.solve(np.column_stack([source[idx],np.ones(3)]),tri[idx,:,:2])
        start=np.floor(source.min((0,1))).astype(int)
        stop=np.ceil(source.max((0,1))).astype(int)
        sub=mask[start[1]:stop[1],start[0]:stop[0]]
        if not sub.any():continue
        _,_,stats,_=cv.connectedComponentsWithStats((sub>=2).astype('u1'),connectivity=4)
        if len(stats)<2:continue
        x,y,w,h,n=stats[1:].T
        a=np.column_stack([x,y])+start+.4
        b=np.column_stack([x+w,y+h])+start-.4
        first=a@M[:2]+M[2]
        last=b@M[:2]+M[2]
        lo=np.minimum(first,last)
        hi=np.maximum(first,last)
        size=hi-lo
        support=(n==w*h)&(size[:,0]>=.92)&(size[:,1]>=1.31)&(size[:,1]<=4.9)
        if not np.any(support):continue
        shell=sh.union_all(sh.polygons(tri[:,:,:2]),grid_size=.003)
        support&=sh.covers(shell,sh.box(*lo.T,*hi.T))
        origin=anchor-v[0]+R[:,2]*(tri[:,:,2].max()+.072)
        tint=int(np.median(shades[ids]))
        for point,(width,height) in zip(lo[support],size[support]):
            values=np.stack([origin+R[:,:2]@point,R[:,0]*width,R[:,1]*height])
            yield np.rint(values*100).astype('<i2').tobytes()+bytes([85,tint])


def skyline(encoded,ident,v,f,charts):
    """Reuse exact displaced shell vertices and measured height contours.
    Reduce each triangle's palette atlas to a single shade. Only the largest
    openings, projecting tower fins and roof ornaments merit a silhouette.
    """
    data=zlib.decompress(base64.b64decode(encoded))
    version,n,w,h,ns,npf=struct.unpack_from('<HHHHHH',data)
    cursor=12
    shifts=b'\0\0'
    if version==3:
        count=struct.unpack_from('<H',data,cursor)[0]
        cursor+=2+8*count
        shifts=data[12:cursor]
    shades=np.frombuffer(data,'u1',n,cursor).copy()
    cursor+=n
    painted=shades==254
    uv=np.frombuffer(data,'<u2',int(np.count_nonzero(painted))*6,cursor).reshape(-1,3,2)
    cursor+=uv.nbytes
    pixels=np.frombuffer(data,'u1',w*h,len(data)-w*h).reshape(h,w)
    atlas=pixels&63
    weights=np.array([[1,1,1],[4,1,1],[1,4,1],[1,1,4],[1,4,4],[4,1,4],[4,4,1]],float)
    sample=np.rint((weights/weights.sum(1,keepdims=True))@uv/8).astype(int)
    # Retain the dominant material family. A single glazing sample at a
    # window centre must not turn a whole masonry facade into a dark wall.
    colors=atlas[sample[:,:,1].clip(0,h-1),sample[:,:,0].clip(0,w-1)]
    shades[painted]=np.median(colors,axis=1)
    shades[shades==255]=9
    for _ in range(ns):
        anchors,vertices,faces=struct.unpack_from('<HHH',data,cursor)
        cursor+=6+2*anchors+6*(vertices-anchors)+4*vertices+6*faces
    details=[]
    if ident in (123,64,66):
        details.extend(glass_courses(v,f,charts,painted,atlas,uv,shades))
    if ident in (62,123,64,66):
        details.extend(luminous_bays(v,f,charts,painted,pixels>>6,uv,shades))
    for _ in range(npf):
        block=data[cursor:cursor+21]
        cursor+=21
        kind=block[19]
        if kind==6 and ident in (123,64,66):
            vertical=np.frombuffer(block,'<i2',3,12)
            if vertical[1]>3000:details.append(block[:18]+bytes([42,27]))
        if kind not in (0,1,8,9,10,12,13,14,15,23,24,28,29,32,37,43,48,50,51,53,56,60,61,62,63,64,65,70,71,72,77,78,79,81):continue
        side,up=np.frombuffer(block,'<i2',6,6).reshape(2,3)/100.
        if np.linalg.norm(side)*np.linalg.norm(up)<(2.2 if ident in (16,1003) else 4.):continue
        details.append(block[:18]+block[19:])
    crowns=data[cursor:len(data)-w*h] if version>=2 else b'\0'
    blob=struct.pack('<HH',n,len(details))+shifts+shades.tobytes()+b''.join(details)+crowns
    return base64.b64encode(zlib.compress(blob,9)).decode('ascii')
