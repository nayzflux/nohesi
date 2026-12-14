"""Compile stylised, relief-mapped landmark models from the Lyon 2023 survey.

Inputs and regeneration order from the repository root (Python 3.11,
Shapely >= 2.1, SciPy, NumPy, OpenCV, plus mesh_tiles.py dependencies):
    python scripts/geo/landmark_extra.py
    python scripts/geo/landmark_scan.py --fetch --requests 6000
    python scripts/geo/landmark_scan.py --surroundings

The first command must follow municipal.js regeneration so its replacement
tables match. Omit --fetch to use the local photomesh cache only. Use
--refresh if an input shell has moved since its last projection. Compiling
an individual site accepts a positional ID. Publishing always assembles
the complete catalogue, including the texture-free distant skyline.
    python scripts/geo/landmark_model.py
    python scripts/geo/landmark_model.py --publish
    python scripts/geo/landmark_support_test.py
    python scripts/geo/landmark_lighting_test.py
    node scripts/landmark-lights.mjs
    node scripts/landmark-check.mjs --roads
    node scripts/landmark-fallback.mjs
    node scripts/landmark-review.mjs F:/lyon-work/landmark/review 16 27 46 --street
    node scripts/landmark-review.mjs F:/lyon-work/landmark/night 56 62 123 --night --street

The atlas stores colour indices in the bottom six bits and masked evening
light in the top two. The mask is baked before UV packing and only survives
on unchanged glass pixels. To verify a lighting-only pass against an existing
catalogue before publishing, run landmark_lighting_check.py --stage in place
of the full compilation. This writes only verified packets to the local cache.

The survey supplies volume, surface relief, colours and opening rhythms.
The more ornate sites additionally use architectural templates in the
local coordinates of measured planes and contours. Sculptural profiles,
railings, entrance panels and missing or occluded bays are interpretations.
The generated model does not claim per-window or street-level accuracy.
Only the cached NumPy files and original CityGML landmarks are read here.
Units are metres in the game's coordinate system. The model stores material
indices and UVs for the original faces, a few refined islands, anchored trim
profiles and a palette atlas. Coordinates of new vertices are centimetres
relative to the first CityGML vertex. Never ship aerial imagery.
"""
import os
from landmark_scan import WORK, ROOT, DEFAULT, models, np, sh
from landmark_districts import districts,check_openings
from landmark_civic import civic
from landmark_sacred import sacred
from landmark_schools import schools
from landmark_venues import venues
from landmark_modern import modern
import json
import base64
import zlib
import cv2 as cv
from scipy.spatial import cKDTree, Delaunay, QhullError
from landmark_crowns import packet as crown_packet,fit_belfries
from collections import Counter
from landmark_arcades import apse,portals
from landmark_towers import circular_tower,curtain_wall,opera,crystal,green_shell
from landmark_heritage import heritage,stairs,back_wall
from landmark_far import skyline
from landmark_lighting import levels,remember,panes,encode
from landmark_hotel import grand_hotel
import argparse
import struct
import math

# Material order in src/landmark.js. Each entry has six shades.
SWATCHES=('cream','chalk','zinc','steel','glass','terra','gold','lime')


def normals(tri):
    n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    length=np.linalg.norm(n,axis=1)
    return n/np.maximum(length,1e-8)[:,None],length*.5


def charts(v,f):
    """Grow planar islands. A global angular test alone would bridge corners
    on a rotunda and project an arch onto the opposite side of the tower."""
    tri=v[f]
    n,area=normals(tri)
    connected=[[] for _ in v]
    for i,face in enumerate(f):
        for j in face:
            connected[j].append(i)
    used=np.zeros(len(f),bool)
    for seed in np.argsort(-area,kind='stable'):
        if used[seed]:
            continue
        if area[seed]<.012:
            break
        normal=n[seed]
        u=np.cross([0,1,0],normal)
        if np.linalg.norm(u)<.04:
            u=np.array([1.,0,0])
            u-=normal*normal[0]
        u/=np.linalg.norm(u)
        rot=np.column_stack([u,np.cross(normal,u),normal])
        anchor=tri[seed,0]
        island=[]
        queue=[seed]
        used[seed]=True
        while queue:
            i=queue.pop()
            island.append(i)
            for vertex in f[i]:
                for j in connected[vertex]:
                    if used[j] or n[j]@normal<.978:
                        continue
                    if np.abs((tri[j]-anchor)@normal).max()>.15:
                        continue
                    used[j]=True
                    queue.append(j)
        indices=np.array(island)
        yield indices,rot,area[indices].sum()


class Cloud:
    def __init__(self,ident):
        with np.load(WORK/f'{ident}.npz') as raw:
            tri=raw['tri']
            self.rgb=raw['rgb']
        self.xyz=tri.mean(axis=1)
        self.n,self.area=normals(tri)
        self.kd=cKDTree(self.xyz)

    def project(self,origin,rot,size,step):
        """Ortho-project measured triangles on one CityGML plane. Depth and
        normal reject other walls, the ground, ivy and overlapping roofs."""
        w,h=size
        centre=origin+rot[:,:2]@((size-1)*step*.5)
        ids=np.asarray(self.kd.query_ball_point(centre,np.hypot(*size)*step*.5+2.),int)
        if not len(ids):
            return
        orient=self.n[ids]@rot[:,2]
        xyz=(self.xyz[ids]-origin)@rot
        rgb=self.rgb[ids].astype('f')
        ok=((xyz[:,:2]>-.7)&(xyz[:,:2]<size*step+.7)).all(1)&(np.abs(xyz[:,2])<2.2)
        ok&=(orient>-.1)&(self.area[ids]>.0001)
        ok&=~((rgb[:,1]>rgb[:,0]*1.09)&(rgb[:,1]>rgb[:,2]*1.15))
        if ok.sum()<10:
            return
        xyz,rgb,orient=xyz[ok],rgb[ok],orient[ok]
        points=np.column_stack([xyz[:,:2],xyz[:,2]*.16,(1-orient)*.22])
        query=np.zeros((h,w,4))
        query[:,:,0]=np.arange(w)*step
        query[:,:,1]=np.arange(h)[:,None]*step
        dist,idx=cKDTree(points).query(query,k=3)
        good=dist[:,:,0]<.51
        weights=np.exp((dist[:,:,:1]-dist)*9)
        weights/=weights.sum(axis=2,keepdims=True)
        color=(rgb[idx]*weights[:,:,:,None]).sum(2).astype('f')
        depth=(xyz[:,2][idx]*weights).sum(2).astype('f')
        return color,depth,good


class Plane:
    def __init__(self,v,f,rows,rot,step):
        tri=v[f[rows]]
        xyz=(tri-tri[0,0])@rot
        lo,hi=xyz.min((0,1)),xyz.max((0,1))
        self.rows=rows
        self.step=step
        self.rot=rot
        self.seam=np.max(np.abs(xyz[:,:,2]))
        self.origin=tri[0,0]+rot[:,:2]@(lo[:2]-2.*step)
        self.uv=(xyz[:,:,:2]-lo[:2])/step+2.
        self.size=np.ceil((hi[:2]-lo[:2])/step).astype(int)+5
        w,h=self.size
        mask=np.zeros((h,w),'u1')
        for face in self.uv:
            cv.fillConvexPoly(mask,np.rint(face).astype('i'),1)
        self.mask=mask>0

    def position(self,uv,depth):
        return self.origin+uv*self.step@self.rot[:,:2].T+depth*self.rot[:,2]

    def project(self,cloud):
        data=cloud.project(self.origin,self.rot,self.size,self.step)
        if data is None: return False
        self.color,self.depth,self.good=data
        self.use=self.mask&self.good
        return self.use.sum()>self.mask.sum()*.42

def palette(name,shade):
    return SWATCHES.index(name)*6+shade


# The catalogue's material families (e.g. the terracotta of the Crayon)
# affect appearance. No geographic offsets or hand-placed features.
def finish(ident,rgb,normal):
    # A small typology of recognisable Lyon materials for the material parser.
    # Absolute brightness largely depends on exposure, favour chroma instead.
    r,g,b=rgb
    pitched=abs(normal[1])>.35
    if ident==300: return 'lime'
    if ident in (1047,1088):
        if pitched:return 'steel'
        return 'chalk'
    if ident in (1008,1036) and not pitched:return 'chalk'
    if ident==62:
        if not pitched:return 'terra'
        if .45<normal[1]<.76:return 'glass'
    if ident in (64,66,123) and not pitched:return 'glass'
    if ident in (5,7,64,66,69,87,123,299,309,311):
        return 'glass' if b>r+6 or (r<103 and not pitched) else 'steel'
    if r>b+39 and g>b+20 and r>140 and ident in (16,25): return 'gold'
    if pitched:
        if r-b>22 and r-g>15: return 'terra'
        if r>=b+4 and abs(normal[1])<.66: return 'chalk'
        return 'zinc'
    if ident==45 and b>r+9:return 'glass'
    return 'chalk' if ident in (6,13,16,55,56,57,58,297,1003,1401,1402,1403,1404) else 'cream'


def nearest_fill(a,use):
    # Propagate the closest *valid* pixel into gutters and scan holes. Zero
    # (a very dark window) is a valid sample, distinct from missing data.
    _,labels=cv.distanceTransformWithLabels((~use).astype('u1'),cv.DIST_L2,5,
                                           labelType=cv.DIST_LABEL_PIXEL)
    return a[use][labels-1]


def paint(wall):
    """Discard aerial imagery after deriving local albedo classes. Suppress
    cast shadows (especially across tall arcades), keep window rhythms."""
    intensity=cv.cvtColor(wall.color,cv.COLOR_RGB2GRAY)
    v=nearest_fill(intensity,wall.use)
    v=cv.medianBlur(v,3)
    v=cv.bilateralFilter(v,5,21,1.3)
    # Close vertically and horizontally illuminated areas independently,
    # including shadowed bays. Large lateral contrast alone is unreliable.
    side=cv.morphologyEx(v,cv.MORPH_CLOSE,np.ones((1,round(4.5/wall.step)|1),'u1'))
    above=cv.morphologyEx(v,cv.MORPH_CLOSE,np.ones((round(5./wall.step)|1,1),'u1'))
    den=cv.GaussianBlur(side,(0,0),.34/wall.step)
    wall.light=v
    wall.level=(v+9)/(np.maximum(den,32)+9)
    wall.bands=(v+9)/(above+9)
    wall.relief=cv.GaussianBlur(nearest_fill(wall.depth,wall.use),(0,0),.32/wall.step)
    wall.paint=np.full(v.shape,palette(wall.finish,3),'u1')


def proposals(wall):
    step=wall.step
    level=wall.level
    candidates=[]
    # Search several contrasts. A single global threshold joins openings to
    # their shadows on one side of a monument, erases them on the other.
    for cut in [.65,.78,.85]:
        mask=((level<cut)&wall.good).astype('u1')
        k=max(3,round(.6/step)|1)
        mask=cv.morphologyEx(mask,cv.MORPH_OPEN,np.ones((k,1),'u1'))
        mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((k,1),'u1'))
        n,labels,stats,_=cv.connectedComponentsWithStats(mask)
        for j in range(1,n):
            x,y,w,h,area=map(int,stats[j])
            if not (w*step>.43 and 1.<h*step<14. and 1.0*w<h<17.*w):continue
            region=labels[y:y+h,x:x+w]==j
            # Trim narrow protrusions and align slightly oblique scans to
            # the plane instead of painting torn openings into the texture.
            u=np.flatnonzero(region.mean(0)>.55)
            if not len(u):continue
            left,right=u[0],u[-1]+1
            r=np.flatnonzero(region[:,left:right].mean(1)>.46)
            if not len(r):continue
            lo,hi=r[0],r[-1]+1
            x,y,w,h=x+left,y+lo,right-left,hi-lo
            if not (.45<w*step<4.2 and 1.0<h*step<13. and 1.*w<h<13.*w):
                continue
            if min(y,x)<1 or y+h>=len(mask)-1 or x+w>=mask.shape[1]-1:continue
            if not wall.mask[y:y+h,x:x+w].all():continue
            band=max(1,round(.24/step))
            core=level[y:y+h,x:x+w]
            L=level[y:y+h,max(0,x-band):x].mean()
            R=level[y:y+h,x+w:x+w+band].mean()
            contrast=min(L,R)-core.mean()
            if contrast<.13 or core.mean()>.755:continue
            silhouette=region[lo:hi,left:right]
            arch=silhouette[-max(1,w//4):].mean()<.86
            score=h*w*(contrast+.13)*silhouette.mean()
            candidates.append((score,float(x),float(y),float(w),float(h),arch))
    return sorted(candidates,reverse=True)


def tiers(wall):
    """Recover arcades hidden by hard shadows. Demand a consistent wavelength
    *and* phase across the height of the openings, then verify every bay."""
    h,w=wall.mask.shape
    p=wall.step
    if w*p<10 or h*p<2.:return
    dark=np.clip(1.-wall.level,0.,.65)*wall.mask
    dark=cv.GaussianBlur(dark,(0,0),.13/p,.32/p)
    x=np.arange(w)
    waves=np.arange(max(3.9,w*p/6.2),w*p/1.82,.16)
    if not len(waves):return
    harmonics=np.exp(-2j*math.pi*waves[:,None]*x/w)
    fft=(dark-dark.mean(1)[:,None])@harmonics.T*(2./w)
    # A short, sharp response is more likely a railing or cornice.
    k=max(3,round(1./p)|1)
    smooth=np.column_stack([np.convolve(row,np.ones(k)/k,'same') for row in fft.T])
    scores=np.absolute(smooth)
    occupied=np.zeros(h,bool)
    best=np.argmax(scores,1)
    for i in np.argsort(-scores.max(1)):
        j=best[i]
        amp=scores[i,j]
        if amp<.055:break
        if occupied[i]:continue
        phase=np.angle(smooth[i,j])
        matches=(smooth[:,j]*np.exp(-1j*phase)).real
        valid=(matches>max(.04,.44*amp))&(~occupied)
        a,b=i,i
        while a>0 and valid[a-1]:a-=1
        while b<h-1 and valid[b+1]:b+=1
        H=b-a+1
        pitch=w/waves[j]
        if H*p<1.38 or H<.53*pitch or H*p>10.:continue
        j=np.abs(fft[a:b+1].mean(0)).argmax()
        pitch=w/waves[j]
        phase=np.angle(fft[a:b+1,j].mean())
        first=(-phase*pitch/(2*math.pi))%pitch
        row=dark[a:b+1].mean(0)
        centres=np.arange(first,w-.28*pitch,pitch)
        widths=[]
        locations=[]
        for c in centres:
            if c<.28*pitch:continue
            u=np.abs(x-c)/pitch
            if (wall.mask[a:b+1,u<=.19]).mean()<.98:continue
            mid=row[u<.12].mean()
            side=row[(u>.35)&(u<.51)].mean()
            if mid-side<.046 or mid<.075:continue
            widths.append(np.sum((u<.35)&(row>(mid+side)*.5)))
            locations.append(c)
        if len(widths)<max(4,.59*len(centres)):continue
        W=np.clip(np.median(widths),.26*pitch,.62*pitch)
        if H<W*1.12:continue
        occupied[a:b+1]=True
        # Continue a measured arcade across local low contrast only when
        # several neighbours agree and a weaker recess supports the gap.
        for c in centres:
            if c in locations or c<W*.5:continue
            u=np.abs(x-c)/pitch
            if not wall.mask[a:b+1,u<=.25].all():continue
            recess=wall.relief[a:b+1,u<.12].mean()
            datum=wall.relief[a:b+1,(u>.35)&(u<.51)].mean()
            if datum-recess>.045 or row[u<.12].mean()>.08:
                locations.append(c)
        for c in locations:yield 1e5,c-W*.5,a,W,H,wall.finish=='chalk' or H*p>3.1


def windows(wall):
    """Fit lights in dark reveals rather than decorating a regular grid."""

    if abs(wall.rot[1,2])>.19 or wall.finish not in ('cream','chalk'):return []
    result=[]
    occupied=np.zeros_like(wall.use)
    for score,x,y,w,h,arch in [*tiers(wall),*proposals(wall)]:
        if min(x,y)<1:continue
        sy,sx=int(y),int(x)
        if occupied[sy:sy+int(h),sx:sx+int(w)].any():continue
        occupied[sy-1:sy+int(h)+1,sx-1:sx+int(w)+1]=True
        arch=arch or wall.finish=='chalk' and h>w*2
        result.append((x,y,w,h,1 if arch else 0,.145))
    # Measured openings on the same tier tend to have identical sills and
    # vaults. Robust medians tolerate occlusion and slight registration error.
    aligned=[]
    for x,y,w,h,kind,d in result:
        row=[b for b in result if abs(b[1]-y)<max(.43/wall.step,.16*h)
             and abs(b[3]-h)<.25*h and abs(b[2]-w)<.50*w]
        if len(row)>1:
            _,Y,W,H,K,_=np.median(row,axis=0)
            x+=.5*(w-W)
            y,w,h,kind=Y,W,H,int(K>.49)
        aligned.append((x,y,w,h,kind,d))
    return aligned


def ridges(wall):
    """Morphological top hats isolate projecting piers and cornices. Recover
    rectilinear stonework instead of extruding the jagged measured contour."""
    step=wall.step
    if abs(wall.rot[1,2])>.45 or wall.finish not in ('cream','chalk'):return []
    out=[]
    depth=wall.relief
    for transpose in [False,True]:
        z=depth.T.copy() if transpose else depth
        mask=wall.mask.T if transpose else wall.mask
        # The local datum changes with the backing surface. Detect relative
        # depth, even where an old CityGML facade sits in front of the scan.
        minor=max(3,round(9./step)|1)
        major=max(3,round(3.2/step)|1)
        base=cv.morphologyEx(z,cv.MORPH_OPEN,np.ones((minor,1),'u1'))
        rise=z-base
        hit=(rise>.32)&mask
        hit=cv.morphologyEx(hit.astype('u1'),cv.MORPH_OPEN,np.ones((1,major),'u1'))
        n,labels,stats,_=cv.connectedComponentsWithStats(hit)
        for j in range(1,n):
            x,y,w,h,area=map(int,stats[j])
            if not (w>2.3*h and h*step<7.5 and area>w*h*.45 and area*step**2>.7):
                continue
            rows=labels[y:y+h,x:x+w]==j
            heights=np.flatnonzero(rows.sum(1)>.55*w)
            if not len(heights):continue
            u,v=y+heights[0],y+heights[-1]+1
            r=np.flatnonzero((labels[u:v,x:x+w]==j).mean(0)>.65)
            if len(r)<major*.5:continue
            i,k=x+r[0]+2,x+r[-1]-1
            if k-i<major*.65 or not mask[u:v,i:k].all():continue
            strength=np.median(rise[u:v,i:k])
            relief=min(.95,max(.095,.58*strength))
            if v-u>=3:u,v=u+.3,v-.3
            if transpose:out.append((u,i,v-u,k-i,3,relief))
            else:out.append((i,u,k-i,v-u,2,relief))
    # Keep the more prominent parallel features. Never overlap a cornice and
    # a window, or merge two depths across a recess.
    return sorted(out,key=lambda item:-item[2]*item[3]*item[5])


def mouldings(wall,opening):
    """Fold neighbouring lancets into a stone arcade and add continuous
    courses to floors with measured, aligned sills. Never bridge a void."""
    by_sill={}
    for x,y,w,h,kind,_ in sorted(opening):
        by_sill.setdefault(round(y),[]).append((x,y,w,h,kind))
    p=wall.step
    for row in by_sill.values():
        groups=[]
        for x,y,w,h,k in row:
            if not groups or x-groups[-1][-1][0]>max(3.*w,5.2/p):
                groups.append([])
            groups[-1].append((x,y,w,h,k))
        for group in groups:
            if len(group)<2:continue
            u,v,width,height,kind=group[0]
            x,y,w,h,k=group[-1]
            span=x+w-u
            if len(group)>=3:
                yield u-.5/p,v-.54/p,span+1./p,.29/p,5,.25
            if height*p>3.5 and len(group)<=4 and span*p<8.5 and wall.finish=='chalk':
                yield u-.65/p,v-.22/p,span+1.3/p,height+.72/p,4,.34
            if len(group)>=4 and height*p>2.25:
                yield u-.55/p,v+height+.32/p,span+1.1/p,.34/p,5,.3


def reliefs(wall,opening):
    if wall.seam>.15:return []
    out=[]
    for x,y,w,h,kind,d in [*mouldings(wall,opening),*opening,*ridges(wall)]:
        if kind in (2,3) and any(x<a+bw and x+w>a and y<b+bh and y+h>b for a,b,bw,bh,*_ in opening):
            continue
        if min(w,h)<.65:continue
        a,b,c,e=(x-.5,y-.5,x+w-.5,y+h-.5)
        # A complete one-pixel collar around the feature, even along triangular
        # roof edges. Depth incorporates any surveyed non-planarity.
        margin=max(1,round(.2/wall.step))
        r=int(b)-margin
        q=int(a)-margin
        top=math.ceil(e+(.34*w if kind==4 else 0))+margin
        right=math.ceil(c)+margin
        if min(q,r)<0 or top>=wall.size[1] or right>=wall.size[0] or not wall.mask[r:top+1,q:right+1].all():
            continue
        out.append((kind,a,b,c,e,min(1.,d+wall.seam)))
    return out


def style_surface(wall,ident,openings):
    """Render a fresh, flat-colour atlas from relief and classified openings.
    Neither shadows nor photographic pixels are included in the exported map."""
    out=wall.paint
    p=wall.step
    base=palette(wall.finish,0)
    h,w=out.shape
    if wall.finish in ('glass','steel','lime') or ident==62:
        # Panel joints follow the true orientation and surveyed glass/steel
        # classes. Align stacked panels in absolute Y for continuous storeys.
        y,x=np.indices((h,w))
        panel=wall.finish=='steel'
        span=2.65 if panel else 1.65
        pitch=1.5 if panel else 3.25
        u=x*p+wall.origin@wall.rot[:,0]
        v=y*p+wall.origin@wall.rot[:,1]
        if abs(wall.rot[1,2])<.1:
            v=y*p+wall.origin[1]
        fu=(u+(np.floor(v/pitch)%2*span*.5 if panel else 0))%span
        fv=v%pitch
        if ident==62:
            # Alternating upright terracotta fins and recessed tinted glazing.
            tone=np.full((h,w),3,'u1')
            tone[(fu>.30)&(fu<span-.32)&(fv>.56)&(fv<pitch-.35)]=0
            tone[(fu<.17)|(fv<.18)]=4
            tone[(fv>=.18)&(fv<.35)]=2
        elif panel:
            tone=4-((np.floor(u/span)+np.floor(v/pitch)*3)%7==1).astype('u1')
            tone[(fu<p*.63)|(fv<p*.66)]=3
        else:
            tone=np.full((h,w),3,'u1')
            tone[(np.floor(u/span)+np.floor(v/pitch)*3)%7<2]=2
            tone[(fv<.36)|(fu<p)]=1
            tone[(fv>.36)&(fv<.36+p)]=4
            if wall.finish=='lime':tone[fv>.72*pitch]=4
        out[:]=base+tone
        if wall.finish=='glass' and abs(wall.rot[1,2])<.24:
            panes(wall,(tone==2)|(tone==3),u/span,v/pitch,ident)
        return
    if wall.finish not in ('cream','chalk','terra'):return
    # Subtle courses follow measured horizontal edges. Favour the dominant
    # material even where the aerial mesh contains reflected trees and sky.
    out[:]=base+4
    kernel=max(5,round(4.5/p))
    line=cv.morphologyEx(((wall.bands<.74)&wall.use).astype('u1'),
                          cv.MORPH_OPEN,np.ones((1,kernel),'u1'))
    n,labels,stats,_=cv.connectedComponentsWithStats(line)
    for x,y,width,height,area in stats[1:]:
        if width<height*5 or height*p>1.3:continue
        row=y+height//2
        out[row,x:x+width]=base+2
        out[row+1,x:x+width]=base+5
    # Each opening carries one level, including both halves of a transom.
    # Mask with the final fill, never projecting through the painted bars.
    light=np.zeros_like(out)
    # Soft reveal bands are distinct from the arch opening and its glazing.
    for x,y,width,height,kind,_ in openings:
        X=int(round(x+width-1));Y=int(round(y+height-1))
        x,y=int(round(x)),int(round(y))
        radius=(X-x)*.5 if kind else 0
        center=(x+X)*.5
        arch=Y-radius
        def arch_poly(expansion):
            if radius:
                path=[(center+(radius+expansion)*math.cos(a),arch+(radius+expansion)*math.sin(a))
                      for a in np.linspace(0,math.pi,9)]
            else:path=[(X+expansion,Y+expansion),(x-expansion,Y+expansion)]
            return np.rint([(x-expansion,y-expansion),(X+expansion,y-expansion)]+path).astype('i')
        cv.fillConvexPoly(out,arch_poly(2),base+3)
        cv.fillConvexPoly(out,arch_poly(1),base+5)
        cv.fillConvexPoly(out,arch_poly(0),base)
        # On the two low pavilions the repeated ground-level shopfronts
        # are the only street windows. Single dark doors remain unlit.
        glazed_row=ident in (44,52) and len(openings)>=4 and not kind and width*p>1.45
        if glazed_row or wall.origin[1]+wall.rot[1,1]*y*p>wall.ground+1.:
            q=wall.position(np.array([center,y]),0)
            value=levels(q[0]*2+q[2]*.74,q[1]*2,ident,58)
            cv.fillConvexPoly(light,arch_poly(0),int(value))
        if width*p>1.45:
            cv.line(out,(round(center),y),(round(center),int(arch)),base+2)
        if height*p>2.6:
            cross=int(round(y+(arch-y)*.63))
            cv.line(out,(x,cross),(X,cross),base+2)
        if y>=1:out[y-1,max(x-1,0):X+2]=base+5
        if y>=2:out[y-2,max(x-1,0):X+2]=base+2
    if np.any(light):remember(wall,light*(out==base))


def plan(ident,step=.16):
    cloud=Cloud(ident)
    v,f=models()[ident]
    tri=v[f]
    n,_=normals(tri)
    # Tiny faces and unseen eaves keep a solid architectural colour, taking
    # their dominant hue from nearby measured samples where possible.
    centers=tri.mean(1)
    dist,ids=cloud.kd.query(centers,k=7)
    colors=np.median(cloud.rgb[ids],axis=1)
    colors[dist[:,0]>2.5]=[159,151,134]
    def material(rgb,normal,point):
        # Steep spires are not vertical façades. The survey catches their
        # material in shade; group the entire top instead of alternating
        # cream and zinc on opposing roof slopes.
        if 1411<=ident<=1424:
            drop=v[:,1].max()-point[1]
            if ((ident==1413 and drop<13.) or (ident==1418 and drop<8.)):
                return 'zinc'
            if ident==1415 and drop<11.5:return 'chalk'
            if abs(normal[1])<.24:
                if ident in (1412,1423):return 'cream'
                if ident==1422:return 'terra'
                return 'chalk'
        if ident in (1054,1305,1307,1236,1029,1304):
            drop=v[:,1].max()-point[1]
            if ident==1054 and drop<16.2:return 'zinc'
            if ident==1305 and drop<10.4 and abs(normal[1])>.16:return 'zinc'
            if ident in (1307,1236) and drop<6.8:return 'chalk'
            if ident==1029 and abs(normal[1])>.18 and drop<11:return 'zinc'
            if ident==1304 and abs(normal[1])>.6:return 'zinc'
            if abs(normal[1])<.24:return 'chalk'
        if ident==46 and point[1]<v[:,1].min()+7:
            return 'chalk'
        if ident==1003 and point[1]>v[:,1].max()-8.2:
            return 'cream'
        # The lower, near-horizontal surfaces of an exhibition hall include
        # its stone forecourt. Do not paint glass on projecting terraces.
        if ident==311 and abs(normal[1])>.86 and point[1]<v[:,1].min()+.27*np.ptp(v[:,1]):
            return 'steel'
        if ident==45 and point[1]>v[:,1].min()+.46*np.ptp(v[:,1]):return 'glass'
        return finish(ident,rgb,normal)
    def plain(name):
        return palette(name,4 if name in ('chalk','cream') else 3)
    shades=np.array([plain(material(rgb,normal,c)) for rgb,normal,c in zip(colors,n,centers)],'u1')
    planes=[]
    covered=0.
    for rows,rot,surface in charts(v,f):
        if surface<5.:continue
        pitched=abs(rot[1,2])>.32
        if pitched and surface<16.:continue
        scale=step*1.6 if pitched else step
        wall=Plane(v,f,rows,rot,scale)
        wall.ground=v[:,1].min()
        if min(wall.size)<8:continue
        observed=wall.project(cloud)
        fallback=material(colors[rows[0]],rot[:,2],centers[rows].mean(0))
        if not observed:
            # Regular metal roofs continue across patches missing from the
            # survey. Do not infer openings in unseen historic stonework.
            if fallback not in ('glass','steel','lime'):continue
            wall.finish=fallback
            wall.paint=np.full(wall.mask.shape,palette(wall.finish,3),'u1')
            wall.features=[]
            style_surface(wall,ident,[])
            planes.append(wall)
            continue
        rgb=np.median(wall.color[wall.use],axis=0)
        wall.finish=material(rgb,rot[:,2],centers[rows].mean(0))
        shades[rows]=plain(wall.finish)
        if pitched and wall.finish not in ('glass','steel','lime'):continue
        if wall.use.sum()<wall.mask.sum()*.48 and wall.finish not in ('glass','steel','lime'):continue
        paint(wall)
        opening=windows(wall)
        wall.features=reliefs(wall,opening)
        style_surface(wall,ident,opening)
        planes.append(wall)
        covered+=wall.use.sum()*scale**2
    return planes,shades,covered,cloud


def outline(faces):
    edges=Counter(tuple(sorted((a,b))) for a,b,c in faces for a,b in ((a,b),(b,c),(c,a)))
    return {edge for edge,n in edges.items() if n==1}


def sculpt(wall,f,budget):
    """Refine the shell at significant depth changes. New interior vertices
    sample actual depths. Boundary edges must match the CityGML shell exactly,
    including around porticos and skylights, or keep the original triangles."""
    step=wall.step
    if budget<4 or min(wall.size)*step<6. or wall.mask.sum()*step**2<80:return
    if abs(wall.rot[1,2])>.25 or wall.finish not in ('chalk','cream'):return
    depth=cv.GaussianBlur(wall.relief,(0,0),.63/step)
    lo,hi=np.percentile(depth[wall.use],[6,94])
    if hi-lo<.83:return
    flat=f[wall.rows].ravel()
    ids,first,local=np.unique(flat,return_index=True,return_inverse=True)
    faces=local.reshape(-1,3)
    uv=wall.uv.reshape(-1,2)[first]
    edge=outline(faces)
    if not edge:return
    source=sh.polygons(wall.uv)
    area=sh.union_all(source)
    if abs(area.area-sh.area(source).sum())>.001:return
    sh.prepare(area)
    # Lock each outer seam, and damp deviations near it. The shell's baseline
    # already includes deep alcoves, so apply only differential displacement.
    distance=cv.distanceTransform(wall.mask.astype('u1'),cv.DIST_L2,5)*step
    delta=np.clip((depth-np.median(depth[wall.use]))*.32,-.32,.37)
    delta*=np.clip((distance-.14)/1.22,0.,1.)
    stride=max(2,round(.83/step))
    sample=np.zeros_like(wall.mask)
    sample[stride//2::stride,stride//2::stride]=True
    y,x=np.nonzero(sample&(distance>.48)&wall.good)
    if len(x)<8:return
    test=np.column_stack([x,y])
    target=delta[y,x]
    desired=min(budget,round(area.area*step**2*.19))
    if desired<4:return
    pts=uv.copy()
    offsets=np.zeros(len(ids))
    best=None
    for _ in range(12):
        try:
            mesh=Delaunay(pts)
        except QhullError:
            return best
        polys=mesh.simplices
        centroids=pts[polys].mean(1)
        chosen=polys[sh.contains_xy(area,*centroids.T)]
        # A polygon with a gap or a hole cannot be recovered by centroid
        # selection alone. Verify both topology and coverage before accepting.
        if len(pts)>len(ids) and outline(chosen)==edge:
            tri=pts[chosen]
            a,b=(tri[:,1]-tri[:,0]).T
            c,d=(tri[:,2]-tri[:,0]).T
            signed=a*d-b*c
            if signed.min()>.001 and abs(signed.sum()*.5-area.area)<.001:
                best=(ids,pts,offsets,chosen)
        if len(pts)>=len(ids)+desired:break
        where=mesh.find_simplex(test)
        transform=mesh.transform[where]
        uvw=np.einsum('ijk,ik->ij',transform[:,:2,:],test-transform[:,2,:])
        weights=np.column_stack([uvw,1.-uvw.sum(1)])
        approx=(offsets[polys[where]]*weights).sum(1)
        error=np.abs(target-approx)
        error[where<0]=0
        # Thin the error field so one buttress cannot consume a whole budget.
        buf=np.zeros_like(delta)
        buf[y,x]=error
        peaks=cv.dilate(buf,np.ones((stride*2+1,stride*2+1),'u1'))
        candidates=np.flatnonzero((buf[y,x]>=peaks[y,x])&(error>.115))
        if not len(candidates):break
        top=np.argsort(-error[candidates],kind='stable')
        n=min(desired-len(pts)+len(ids),max(3,desired//4))
        take=candidates[top[:n]]
        pts=np.vstack([pts,test[take]])
        offsets=np.r_[offsets,target[take]]
    return best


def pack_atlas(planes):
    # Height-sorted strips. Rotate tall, thin surfaces into long strips.
    order=[]
    for wall in planes:
        encode(wall)
        if wall.paint.shape[0]>wall.paint.shape[1]:
            wall.paint=wall.paint.T.copy()
            wall.transpose=True
        else:wall.transpose=False
        order.append(wall)
    rows=[]
    total=sum(w.paint.size for w in order)
    width=max(64,math.ceil(math.sqrt(total)/64)*64,max((w.paint.shape[1] for w in order),default=1))
    height=0
    for wall in sorted(order,key=lambda w:-w.paint.shape[0]):
        h,w=wall.paint.shape
        slot=next((r for r in rows if r[0]+w<=width),None)
        if slot is None:
            slot=[0,height]
            rows.append(slot)
            height+=h
        wall.xy=slot.copy()
        slot[0]+=w
    image=np.zeros((max(1,height),width),'u1')
    for wall in order:
        x,y=wall.xy
        h,w=wall.paint.shape
        image[y:y+h,x:x+w]=wall.paint
    if max(image.shape)>4096:raise ValueError('Texture exceeds mobile budget')
    return image


def texcoords(wall,points):
    uv=points[...,::-1] if wall.transpose else points
    return np.rint((uv+wall.xy+.5)*8).astype('<u2')


def offsets(points,origin):
    cm=np.rint((points-origin)*100.)
    if np.abs(cm).max()>32767:raise ValueError('Landmark extent exceeds 655m')
    return cm.astype('<i2').tobytes()


def details(wall,shell):
    """Save a compact profile in the measured plane, with depth in cm.
    For sculpted walls, only extrude on locally stable regions."""
    if shell is not None:
        ids,pts,depth,faces=shell
        mesh=Delaunay(pts)
    for kind,a,b,c,e,d in wall.features:
        lo,hi=0.,0.
        if shell is not None:
            probe=np.array([[a,b],[a,e],[c,b],[c,e],[(a+c)*.5,(b+e)*.5]])
            i=mesh.find_simplex(probe)
            if np.any(i<0):continue
            tr=mesh.transform[i]
            w=np.einsum('ijk,ik->ij',tr[:,:2,:],probe-tr[:,2,:])
            levels=(depth[mesh.simplices[i]]*np.c_[w,1.-w.sum(1)]).sum(1)
            lo,hi=levels.min(),levels.max()
            if hi-lo>.42 or kind in (2,3) and hi>.25:continue
        side=wall.rot[:,0]*(c-a)*wall.step
        up=wall.rot[:,1]*(e-b)*wall.step
        start=wall.position(np.array([a,b]),hi+d)
        yield start,side,up,hi+d-lo+.17,kind,palette(wall.finish,0)


def mullions(wall):
    """Long high-contrast seams in glass roofs and curtain walls. Short
    reflections are not a structural signal. Reject duplicate parallel runs."""
    if wall.finish not in ('glass','steel','lime') or not hasattr(wall,'light'):return
    if min(wall.size)*wall.step<3.:return
    segments=cv.createLineSegmentDetector(cv.LSD_REFINE_STD).detect(wall.light.astype('u1'))[0]
    if segments is None:return
    lines=segments.reshape(-1,2,2)
    lengths=np.linalg.norm(lines[:,1]-lines[:,0],axis=1)*wall.step
    kept=[]
    for i in np.argsort(-lengths):
        if lengths[i]<6.5 or len(kept)>=16:break
        a,b=lines[i]
        test=np.rint(np.linspace(a,b,24)).astype(int)
        x,y=test.T
        if np.any(test<0) or np.any(test>=wall.size) or not wall.use[y,x].all():continue
        axis=(b-a)/np.linalg.norm(b-a)
        if any(abs(axis@u)>.97 and abs(np.array([-u[1],u[0]])@(v-a))*wall.step<.74
               for u,v in kept):continue
        kept.append((axis,a))
        width=wall.rot[:,:2]@(b-a)*wall.step
        normal=wall.rot[:,2]
        up=np.cross(normal,width)/lengths[i]*.125
        start=wall.position(a,.10+wall.seam)
        yield start,width,up,.15+wall.seam*2,6,palette('steel',0)


def seams(v,f,shades):
    """Recover roof-wall junctions and folded-metal edges on the actual
    envelope, including stepped cornices, without hand-placed world points."""
    n,area=normals(v[f])
    adjacent={}
    for i,face in enumerate(f):
        for a,b in zip(face,np.roll(face,-1)):
            pair=tuple(sorted((a,b)))
            adjacent.setdefault(pair,[]).append(i)
    for (a,b),rows in adjacent.items():
        if len(rows)!=2:continue
        width=v[b]-v[a]
        length=np.linalg.norm(width)
        if length<3. or min(area[rows])<.25:continue
        i,j=sorted(rows,key=lambda k:abs(n[k,1]))
        normal=n[i]
        material=int(shades[i])//6*6
        metal=material in (18,24,42)
        if abs(normal@n[j])>(.91 if metal else .76):continue
        if metal:
            if length<5.5:continue
            kind,thick,lip=6,.17,.14
            material=18
        elif abs(normal[1])<.13 and n[j,1]>.55 and abs(width[1])<.21:
            kind,thick,lip=5,.31,.29
        else:continue
        up=np.cross(normal,width)/length*thick
        start=v[a]+normal*lip
        if up[1]>.0:start-=up
        yield start,width,up,lip+.095,kind,material


def colonnade(v,f):
    """Repeated isolated round piers already exist in some historic solids.
    Cross-section makes them discoverable even when the facade is occluded."""
    tri=v[f]
    aa=tri.reshape(-1,3)
    bb=tri[:,[1,2,0]].reshape(-1,3)
    best=[]
    for y in v[:,1].min()+np.arange(3.017,15.,3.):
        cut=(aa[:,1]<y)!=(bb[:,1]<y)
        if not cut.any():continue
        a,b=aa[cut],bb[cut]
        xz=(a+(b-a)*((y-a[:,1])/(b[:,1]-a[:,1]))[:,None])[:,[0,2]]
        lines=sh.linestrings(np.round(xz.reshape(-1,2,2),3))
        rows=[]
        for poly in sh.polygonize(lines).geoms:
            if not (.30<poly.area<3.2 and 4*math.pi*poly.area>poly.length**2*.64):continue
            radius=math.sqrt(poly.area/math.pi)
            x,z=poly.centroid.coords[0]
            d=np.linalg.norm(v[:,[0,2]]-[x,z],axis=1)
            pts=v[d<radius*1.17]
            if len(pts)<16:continue
            low=pts[pts[:,1]<y,1].max(initial=-1)
            high=pts[pts[:,1]>y,1].min(initial=1e3)
            if not (low>0 and 5.<high-low<21.):continue
            rows.append((x,z,low,high,radius))
        if len(rows)>len(best):best=rows
    if len(best)<6:return []
    data=np.asarray(best)
    centers=data[:,:2]
    axis=np.linalg.svd(centers-centers.mean(0),full_matrices=False)[2][0]
    perpendicular=np.array([-axis[1],axis[0]])
    if np.std(centers@perpendicular)>.24:return []
    if np.std(data[:,2])>.25 or np.std(data[:,3])>.25:return []
    return best


def portico(v,f,columns,planes,shades):
    if not columns:return
    data=np.array(columns)
    mid=data[:,:2].mean(0)
    axis=np.linalg.svd(data[:,:2]-mid,full_matrices=False)[2][0]
    span=np.max(abs((data[:,:2]-mid)@axis))
    low,high=data[0,2:4]
    # The recessed back wall is several metres in shadow. Shade the whole
    # surface consistently, across its constituent triangles.
    n,_=normals(v[f])
    center=v[f].mean(1)
    xz=center[:,[0,2]]-mid
    delta=(xz*n[:,[0,2]]).sum(1)
    behind=(np.abs(xz@axis)<span+.75)&(delta< -1.6)&(delta> -11.)
    behind&=(center[:,1]>low)&(center[:,1]<high)&(abs(n[:,1])<.05)
    shades[behind]=palette('cream',1)
    for plane in planes:
        if np.all(behind[plane.rows]):
            plane.paint[:]=np.maximum(plane.paint.astype(int)%6-3,0)
    for x,z,low,high,r in columns:
        yield (np.array([x,low,z]),np.array([r,0,0]),np.array([0,high-low,0]),.15,7,6)


def front_rectangles(wall,base):
    """Intervals that support a complete storefront and a lintel. Intersect
    over the entire height, not just at a single horizontal contour."""
    p=wall.step
    low=wall.origin[1]+2.*p
    width,height=(wall.size-4)*p
    if abs(wall.rot[1,2])>.005 or width<3. or height<4.2:return
    if low>base+2.25 or wall.seam>.15:return
    span=min(6.6,height-.3)
    support=sh.union_all(sh.polygons(wall.uv)).buffer(-.08/p)
    strip=sh.box(0.,2.+.12/p,width/p+2.,2.+span/p)
    missing=strip.difference(support)
    gaps=sorted((poly.bounds[0],poly.bounds[2]) for poly in sh.get_parts(missing)
                if not poly.is_empty)
    left=2.
    for a,b in gaps+[(width/p+2.,width/p+2.)]:
        length=(a-left)*p
        if length>3.1:
            yield left,length,span
        left=max(left,b)


def retail_spans(wall,base):
    """Erosion conservatively excludes the corners of imprecise walls.
    Eligibility for a shop still depends on street alignment, clearance and
    an actual retail POI in the game. This only records the support."""
    material=6 if wall.finish in ('cream','chalk') else 24
    for left,width,height in front_rectangles(wall,base):
        start=wall.position(np.array([left,2.]),wall.seam+.015)
        yield start,wall.rot[:,0]*width,wall.rot[:,1]*height,.15+wall.seam,11,material


def compile_model(ident):
    v,f=models()[ident]
    step=.145 if ident in (16,45,56) else .22 if ident in (27,311) else .205
    # Bound texture memory even for very large shopping centres.
    _,surface_area=normals(v[f])
    step=max(step,math.sqrt(surface_area.sum()/1_900_000))
    planes,shades,covered,cloud=plan(ident,step)
    columns=list(portico(v,f,colonnade(v,f),planes,shades))
    historical=ident in (4,6,16,25,27,43,55,56,57,58,297)
    columns.extend(civic(ident,v,f,cloud,charts,planes))
    columns.extend(modern(ident,v,f,cloud,charts,planes))
    if historical:
        columns.extend(apse(v,f,cloud,charts))
        for wall in planes:
            columns.extend(portals(wall,v[f]))
    if ident==62:
        columns.extend(circular_tower(cloud,v[f],planes))
    elif ident in (64,66,123):
        columns.extend(curtain_wall(cloud,v[f],planes))
    shifts={}
    columns.extend(districts(ident,v,f,cloud,charts,planes,shades))
    columns.extend(venues(ident,v,f,cloud,charts,planes,shades))
    columns.extend(schools(ident,v,f,cloud,charts,planes,shades))
    columns.extend(sacred(ident,v,f,cloud,charts,planes,shades,shifts))
    if ident==45:
        columns.extend(opera(v,f,Cloud('outer-45'),charts,planes,shifts))
    if ident==311:
        columns.extend(crystal(cloud,v,f,planes,shades))
    if ident==300:
        columns.extend(green_shell(v,f,cloud,charts,planes,shades,shifts))
    if ident==27:
        columns.extend(grand_hotel(v,f,cloud,charts,planes))
    if ident==46:
        columns.extend(back_wall(v,f,columns,charts))
        # The pale limestone appears ochre in shade in the survey. Keep
        # the shade gradient, neutralise the hue of adjacent masonry.
        shades[shades<6]+=6
        for wall in planes:wall.paint[wall.paint<6]+=6
    if ident in (16,46):
        columns.extend(stairs(v,f,charts,columns))
    if ident in (16,56):
        wide=Cloud('outer-'+str(ident))
        columns.extend(heritage(ident,v,f,wide,charts,planes,shifts))
    if ident==16:
        fit_belfries(cloud,v,f,shifts)
    texture=pack_atlas(planes)
    uv=np.zeros((len(f),3,2),'<u2')
    budget=950 if ident in (16,27,56) else 450
    shells=[]
    profiles=[]
    def profile(start,width,height,depth,kind,tint):
        record=offsets(start,v[0])+offsets(np.stack([width,height]),0)
        profiles.append(record+struct.pack('BBB',round(depth*100),kind,tint))
    aligned=v.copy()
    for i,shift in shifts.items():aligned[i]+=shift
    edges=sorted(seams(aligned,f,shades),key=lambda obj:-np.linalg.norm(obj[1]))
    for item in [*columns,*edges[:155]]:profile(*item)
    indoor_market=ident in (27,64,87,309)
    surveyed=[]
    for wall in planes:
        if indoor_market:
            columns_for_shops=retail_spans(wall,v[:,1].min())
            for item in columns_for_shops:profile(*item)
        fitted=getattr(wall,'framed',False) or shifts and any(i in shifts for i in f[wall.rows].ravel())
        shell=None if fitted else sculpt(wall,f,budget)
        if shell is None:
            uv[wall.rows]=texcoords(wall,wall.uv)
            shades[wall.rows]=254
        else:
            ids,points,displacement,faces=shell
            budget-=len(points)-len(ids)
            shades[wall.rows]=255
            out=bytearray(struct.pack('<HHH',len(ids),len(points),len(faces)))
            out+=ids.astype('<u2').tobytes()
            extra=points[len(ids):]
            xyz=wall.position(extra,displacement[len(ids):,None])
            out+=offsets(xyz,v[0])
            out+=texcoords(wall,points).tobytes()
            out+=faces.astype('<u2').tobytes()
            shells.append(out)
        if fitted:continue
        for item in [*details(wall,shell),*mullions(wall)]:
            if indoor_market:
                start,width,height,depth,kind,tint=item
                if kind==1 and np.linalg.norm(width)>1.75 and start[1]-v[:,1].min()<2.4:
                    item=(start,width,height,depth,12,tint)
            surveyed.append(item)
    if indoor_market:
        # Keep the more visible ground-floor reveals before rooftop accents.
        surveyed.sort(key=lambda item:item[0][1]>v[:,1].min()+4.5)
    for item in surveyed[:185]:profile(*item)
    h,w=texture.shape
    crowns=crown_packet(cloud,aligned,f,profile,ident==27) if ident in (
        4,6,16,25,27,43,55,58,297,1068,1054,1305,1307,1236,1029,1414,1416,1418) else b''
    # Register any shop frontage before openings are assigned to it.
    if 1411<=ident<=1424:check_openings(ident,aligned,f,profiles)
    profiles.sort(key=lambda block:block[19]!=11)
    version=3 if shifts else (2 if crowns else 1)
    blob=struct.pack('<HHHHHH',version,len(f),w,h,len(shells),len(profiles))
    if shifts:
        blob+=struct.pack('<H',len(shifts))
        for i,shift in sorted(shifts.items()):
            blob+=struct.pack('<H',i)+offsets(shift,0)
        if not crowns:crowns=b'\0'
    blob+=shades.tobytes()+uv[shades==254].tobytes()
    blob+=b''.join(shells)+b''.join(profiles)+crowns+texture.tobytes()
    compressed=zlib.compress(blob,9)
    print(f'{ident:3d}: {covered:6.0f} m², {len(planes):4d} planes, {len(shells):3d} sculpted, '
          f'{len(profiles):3d} profiles, {w}x{h}, {len(compressed):7d} B',flush=True)
    return base64.b64encode(compressed).decode('ascii')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ids',type=int,nargs='*')
    parser.add_argument('--publish',action='store_true',help='write generated game assets')
    args=parser.parse_args()
    if args.publish and args.ids:
        parser.error('Publish requires the entire catalogue. Omit IDs to use all cached models.')
    entries={}
    for ident in args.ids or DEFAULT:
        out=WORK/f'{ident}.txt'
        if not args.publish:
            out.write_text(compile_model(ident),encoding='ascii')
        entries[ident]=out.read_text(encoding='ascii')
    if not args.publish:return
    loc={}
    catalogue=models()
    for ident in entries:
        xyz,_=catalogue[ident]
        x,_,z=np.floor(xyz.mean(0)/240).astype(int)
        loc[ident]=int(x*1000+z)
    header='''// Derived geometry and colour classes, not photographic textures.
// Métropole de Lyon, Photomaillage 3D 2023, Licence Ouverte 2.0.
// https://www.data.gouv.fr/datasets/photomaillage-3d-de-la-metropole-de-lyon
// Generated by scripts/geo/landmark_model.py. Near and skyline packets share the same CityGML shell.
'''
    distant={k:skyline(v,k,*catalogue[k],charts) for k,v in entries.items()}
    far=header+'export default '+json.dumps(distant,indent=2)+'\n'
    target=WORK if os.environ.get('LYON_LANDMARK_STAGE')=='1' else ROOT/'src/map'
    (target/'landmark-far.js').write_text(far,encoding='utf-8',newline='\n')
    print(f'{len(distant)} skyline packets, {len(far)} bytes in module')
    header+='export const locations = '+json.dumps(loc)+'\n'
    js=header+'export default '+json.dumps(entries,indent=2)+'\n'
    (target/'landmark.js').write_text(js,encoding='utf-8',newline='\n')
    print(f'{len(entries)} landmarks, {len(js)} bytes in module')


if __name__=='__main__':
    main()
