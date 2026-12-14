"""Check shipped station geometry against the shared 25 cm survey.

Run after railway_stations.py. Writes flat-shaded geometry previews into
LYON_STATIONS, without a GPU, photographic textures or browser state.
"""
import json
import subprocess

from railway_stations import CACHE, SITES, cv, np


def load():
    code = """
    import {railwayStations} from './src/railway-stations.js'
    import {terrain} from './src/terrain.js'
    const groups={}
    for (const [site,x,z] of [['perrache',-650,1030],['part-dieu',2030,-310],['part-dieu',2030,-200],
                              ['saint-paul',-526,-914]]){
      const {faces,props}=groups[site]??={faces:[],props:[]}
      railwayStations(terrain(x,z), {
        face(a,b,c,d,ink,material){faces.push([d?[a,b,c,d]:[a,b,c],ink,!!material?.map])},
        prop(x,y,z,w,h,d,ink,yaw,shape,pitch,roll){props.push([x,y,z,w,h,d,ink,yaw,roll])}
      })
    }
    console.log(JSON.stringify(groups))
    """
    return json.loads(subprocess.check_output(['node','--input-type=module','-e',code]))


def geometry(name,faces,props):
    (x,z), angle, *_ = SITES[name]
    a = np.deg2rad(angle)
    m = np.array([[np.cos(a),0,-np.sin(a)],[0,1,0],[np.sin(a),0,np.cos(a)]])
    for points,ink,hasmap in faces:
        if hasmap and ink==0xffffff:
            ink=0x5b8197
        yield (np.array(points)-[x,0,z]) @ m,ink
    corners = np.array([[1 if k>>bit & 1 else -1 for bit in range(3)] for k in range(8)])
    for u,y,v,w,h,d,ink,yaw,roll in props:
        c,s = np.cos(yaw),np.sin(yaw)
        p,q = np.cos(roll),np.sin(roll)
        transform = np.array([[p,q,0],[-q,p,0],[0,0,1]]) @ np.array([[c,0,s],[0,1,0],[-s,0,c]])
        points = ((corners*[w,h,d]*.5)@transform+[u-x,y,v-z])@m
        for indices in [[0,1,3,2],[4,5,7,6],[0,1,5,4],[2,3,7,6],[0,2,6,4],[1,3,7,5]]:
            yield points[indices],ink


def raster(shapes, matrix, offset, dims):
    w,h=dims
    depth=np.full((h,w),-10000.,dtype='f')
    img=np.full((h,w,3),224,dtype='uint8')
    for p,rgb in shapes:
        triangle=(p @ matrix)+offset
        normal=np.cross(p[1]-p[0],p[2]-p[0])
        bright=.59+.51*abs(normal@[.25,.84,-.48])/(np.linalg.norm(normal)+1e-8)
        tint=np.clip(np.array([rgb&255,rgb>>8&255,rgb>>16&255])*bright,0,255)
        for i in range(2,len(p)):
            xyz=triangle[[0,i-1,i]]
            a,b,c=xyz
            u,v=b-a,c-a
            det=u[0]*v[1]-u[1]*v[0]
            if abs(det)<.01:continue
            x,y=np.maximum(0,np.ceil(xyz[:,:2].min(0)).astype(int))
            X,Y=np.minimum([w,h],np.floor(xyz[:,:2].max(0)).astype(int)+1)
            if X<=x or Y<=y:continue
            A=np.arange(x,X)-a[0]
            B=np.arange(y,Y)[:,None]-a[1]
            l=(A*v[1]-B*v[0])/det
            r=(B*u[0]-A*u[1])/det
            z=a[2]+l*u[2]+r*v[2]
            visible=(l>=-1e-7)&(r>=-1e-7)&(l+r<=1.0000001)&(z>depth[y:Y,x:X])
            depth[y:Y,x:X][visible]=z[visible]
            img[y:Y,x:X][visible]=tint
    return depth,img


def inspect(name,data):
    shapes=list(geometry(name,**data))
    _,_,(l,t,r,b),_=SITES[name]
    measured=np.load(CACHE/f"{name}-z.npy")
    height,_=raster(shapes,np.array([[4,0,0],[0,0,1],[0,4,0]]),[-4*l,-4*t,0],((r-l)*4,(b-t)*4))
    if name=='saint-paul':
        # Compare the new canopy only. The original landmark (id 128) and
        # the parked trains on adjoining tracks aren't station additions.
        u=np.arange(height.shape[1])*.25 + l
        visible=(u<=-24)&(height>178.8)&(measured>178.7)&(measured<180.65)
    else:
        visible=(height>170)&(measured>170)
    err=np.abs(measured[visible]-height[visible])
    print(name,len(shapes),"faces",len(err),"roof cells, median / P90 / mean error:",
          np.round([np.median(err),np.percentile(err,90),err.mean()],2))
    image=cv.applyColorMap(np.clip(np.abs(height-measured)*50,0,255).astype('uint8'),cv.COLORMAP_TURBO)
    image[~visible]=30
    cv.imwrite(str(CACHE/f"{name}-diff.png"),image)
    views = [[-1,.46,-2],[.93,.31,1.22]] if name=='perrache' else [[-2,.67,.62],[1.3,.57,-.25]]
    for i,axis in enumerate(views):
        eye=np.array(axis)/np.linalg.norm(axis)
        right=np.cross([0,1,0],eye)
        right/=np.linalg.norm(right)
        down=np.cross(right,eye)
        scale=9.4 if name=='saint-paul' else 5.1
        matrix=np.column_stack([right*scale,down*scale,eye])
        centre={'perrache':[107,180,4],'part-dieu':[65,175,27],'saint-paul':[-53,180,16]}[name]
        _,img=raster(shapes,matrix,[810,334,0]-centre@matrix,(1620,668))
        cv.imwrite(str(CACHE/f"{name}-preview-{i}.png"),img)


if __name__=="__main__":
    for site, data in load().items():
        inspect(site,data)
