"""Orthographically project the 2023 survey onto the same frames as facade_rectify.

Only real triangles of the highest resolution leaves contribute. The first
intersection toward the facade must itself be a near-vertical, outward-facing
piece of this wall. Trees, parapets and adjoining surfaces occlude the wall
even when they are not valid texture sources themselves.
"""
from mesh_tiles import MeshCity
import cv2
import numpy as np


def fragments(pos, w, h):
    """Vectorised barycentric scan conversion in bounded batches.

    pos holds one row of three (x, y, depth) corners per triangle.
    Pixel coordinates are relative to the upper left corner of the raster.
    """
    lo=np.maximum(np.ceil(pos[:,:,:2].min(axis=1)-.5).astype('i'),0)
    hi=np.minimum(np.floor(pos[:,:,:2].max(axis=1)-.5).astype('i'),[w-1,h-1])
    size=np.maximum(hi-lo+1,0)
    counts=size[:,0]*size[:,1]
    ends=counts.cumsum()
    for start in range(0,int(ends[-1]),131072):
        index=np.arange(start,min(start+131072,ends[-1]))
        tri=np.searchsorted(ends,index,side='right')
        step=index-ends[tri]+counts[tri]
        x=lo[tri,0]+step%size[tri,0]
        y=lo[tri,1]+step//size[tri,0]
        a,b,c=pos[tri].transpose(1,2,0)
        ux,uy=b[0]-a[0],b[1]-a[1]
        vx,vy=c[0]-a[0],c[1]-a[1]
        det=ux*vy-uy*vx
        s,t=x+.5-a[0],y+.5-a[1]
        with np.errstate(divide='ignore',invalid='ignore'):
            m=(s*vy-t*vx)/det
            n=(t*ux-s*uy)/det
        ok=(np.abs(det)>1e-8)&(m>=-1e-8)&(n>=-1e-8)&(m+n<=1+1e-8)
        depth=a[2]+m*(b[2]-a[2])+n*(c[2]-a[2])
        yield tri[ok], y[ok]*w+x[ok], depth[ok], m[ok], n[ok]


def render(parts, bounds, frame, scale, reach, near=5., with_depth=False, holes=()):
    w,h=bounds
    x,z,dx,dz,top,facing=frame
    image=np.zeros((h*w,3),np.uint8)
    depth=np.full(h*w,-np.inf)
    quality=np.zeros(h*w,np.float32)
    source=np.full(h*w,-1,np.int32)
    names=[]
    # Allow glazing to sit behind a wall near the back of the search
    # interval. It must still be close to a well-supported wall plane.
    radius=reach+.75
    for name,(points,indices,uv,tex) in parts:
        # Keep *all* potential foreground fragments for the z buffer.
        a,b=points[:,0]-x,points[:,2]-z
        projected=np.column_stack(((a*dx+b*dz)*scale,(top-points[:,1])*scale,
                                   (b*dx-a*dz)*facing))
        faces=projected[indices]
        lo,hi=faces.min(axis=1),faces.max(axis=1)
        keep=(lo[:,0]<w)&(lo[:,1]<h)&(hi[:,0]>0)&(hi[:,1]>0)&(lo[:,2]<near)&(hi[:,2]>-radius)
        if not keep.any(): continue
        indices=indices[keep]
        corners=points[indices]
        normal=np.cross(corners[:,1]-corners[:,0],corners[:,2]-corners[:,0])
        score=(normal[:,2]*dx-normal[:,0]*dz)*facing/np.maximum(np.linalg.norm(normal,axis=1),1e-12)
        texcoord=uv[indices]
        th,tw=tex.shape[:2]
        names.append(name)
        for tri,px,d,m,n in fragments(faces[keep],w,h):
            front=(d>=-radius)&(d<=near)&(d>depth[px])
            if not front.any(): continue
            np.maximum.at(depth,px[front],d[front])
            seen=front&(d==depth[px])
            ids=px[seen]
            score0=score[tri[seen]]
            quality[ids]=score0
            source[ids]=len(names)-1
            chosen=seen&(d<=radius)&(score[tri]>.63)
            if not chosen.any(): continue
            u,v,t=texcoord[tri[chosen]].transpose(1,0,2)
            loc=u+(v-u)*m[chosen,None]+(t-u)*n[chosen,None]
            loc=(loc*[tw,th]-.5).astype(np.float32)
            # OpenCV limits either remap axis to 32766.
            ids=px[chosen]
            for i in range(0,len(ids),32000):
                image[ids[i:i+32000]]=cv2.remap(tex,loc[i:i+32000,None,:],None,
                    cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)[:,0]
    valid=(quality>.63)&(depth<=radius)
    if holes:
        # An absent source leaf may contain a tree or an entirely different
        # wall. A return is safe only when in front of its whole 3D box.
        unobstructed=valid.reshape(h,w)
        grid=depth.reshape(h,w)
        for left,right,nearby,low,high in holes:
            i,j=max(0,int(np.floor(left*scale))),min(w,int(np.ceil(right*scale)))
            a,b=max(0,int(np.floor((top-high)*scale))),min(h,int(np.ceil((top-low)*scale)))
            if i<j and a<b:
                unobstructed[a:b,i:j]&=grid[a:b,i:j]>nearby
    seed=valid&(np.abs(depth)<=reach)
    if seed.any():
        # A rounded OSM footprint has a larger search radius. Use the
        # dominant wall plane there, not a second facade or a foreground tree.
        samples=depth[seed]
        edges=np.linspace(-reach,reach,max(5,round(10*reach)+1))
        counts=np.histogram(samples,edges)[0]
        best=np.convolve(counts,[1,2,3,2,1],mode='same').argmax()
        offset=(edges[best]+edges[best+1])/2
        valid&=np.abs(depth-offset)<.84
    else:
        valid[:]=False
    used=sorted(set(names[i] for i in np.unique(source[valid])))
    image[~valid]=0
    result=image.reshape(h,w,3),valid.reshape(h,w).astype(np.uint8)*255,used
    if not with_depth: return result
    # Zero is missing; 32768 is coincident with the game wall; +1000
    # means a metre toward the street. Preserve the original datum.
    mm=np.zeros(h*w,np.uint16)
    mm[valid]=np.rint(depth[valid]*1000+32768).astype(np.uint16)
    return (*result,mm.reshape(h,w))


def corridor(origin, direction, facing, center):
    """Translate only across the facade. Preserve legacy along-wall UVs."""
    dx,dz=direction
    step=facing*center/(dx*dx+dz*dz)
    return origin[0]-dz*step,origin[1]+dx*step


def encode_observation(image, mask, used, depth):
    """Keep alpha and depth validity identical for all downstream readers."""
    if not used or not np.array_equal(mask>0,depth>0):
        raise ValueError('Mismatched 2023 colour and depth observations')
    ok,png=cv2.imencode('.png',np.dstack((image,mask)))
    if not ok: raise ValueError('PNG encoding failed')
    ok,mm=cv2.imencode('.png',depth)
    if not ok: raise ValueError('Depth encoding failed')
    return (png.tobytes(),used),mm.tobytes()


def rectify(city,origin,direction,width,base,top,facing=0,reach=.9,scale=12,with_depth=False,
            center=0.,partials=False,min_fraction=0.,include_complete=False):
    """Return BGR, uint8 coverage and names of the source leaves.
    The orientation and vertical extent are identical to facade_rectify.rectify.
    """
    w,h=max(1,round(width*scale)),max(1,round((top-base)*scale))
    if w*h>15_000_000: raise ValueError('Unreasonably large facade')
    if center and facing not in (-1,1):
        raise ValueError('A shifted search corridor needs an oriented wall')
    origin=corridor(origin,direction,facing,center)
    if partials and (city.store.fetch or not facing):
        raise ValueError('Partial projections require local sources and an oriented wall')
    holes=[] if partials else None
    keys=sorted(set(city.candidates(origin,direction,width,base,top,facing,reach+.75,holes)))
    if partials and (not keys or (not holes and not include_complete)):
        raise FileNotFoundError('No partially observed corridor')
    if partials and min_fraction:
        # If a whole unknown box is between us and every possible facade
        # return, no vertex or JPEG decode can restore those pixels.
        upper=np.ones((h,w),np.uint8)
        for left,right,nearby,low,high in holes:
            if nearby<reach+.75: continue
            i,j=max(0,int(np.floor(left*scale))),min(w,int(np.ceil(right*scale)))
            a,b=max(0,int(np.floor((top-high)*scale))),min(h,int(np.ceil((top-low)*scale)))
            if i<j and a<b:
                upper[a:b,i:j]=0
        if cv2.countNonZero(upper)<min_fraction*h*w:
            raise FileNotFoundError('Insufficient known surface')
    # Do not decompress textures for an incomplete offline observation.
    if not city.store.fetch:
        for key in keys:
            if not (city.store.path / key).is_file():
                raise FileNotFoundError(key)
    def side(sign):
        parts=((k,part) for k in keys for part in city.parts(k))
        return render(parts,(w,h),(*origin,*direction,top,sign),scale,reach,
                      with_depth=with_depth,holes=holes)
    if facing:
        result=side(facing)
        if with_depth and center:
            # Depth consumers expect the unshifted survey frame. Correct the
            # origin in the values, leaving the zero occlusion mask untouched.
            mm=result[3]
            use=mm!=0
            mm[use]=(mm[use].astype(np.int32)+round(center*1000)).clip(1,65535)
        return result
    return max((side(1),side(-1)),key=lambda result:result[1].sum())
