"""Reproduce the stadium alignment plates from local Lyon surveys.

Run python scripts/geo/sports.py --sections --existing from the project
root to reproduce the plates and section views. Then run with --audit
to compare the authored geometry against the laser. Only the derived
dimensions in src/map/sports.js ship. Coordinates are in the game frame,
heights IGN69 metres. Orthophoto and LiDAR Métropole de Lyon / CRAIG 2023
(Licence Ouverte). OSM by OpenStreetMap contributors (ODbL).

Historical and technical cross-checks:
https://www.lyon.fr/lieu/stade/matmut-stadium-ex-stade-de-gerland
https://aialifedesigners.fr/projet/matmut-stadium-gerland-lyon/
https://www.ffc.fr/app/uploads/sites/3/2021/08/V2-Guide-de-Competition-Coupe-de-France-FENIOUX-Piste-Lyon-2021.pdf
https://www.aleou.fr/salle-seminaire/49629-astroballe
"""
import pickle
import argparse
import json
import subprocess

from doua_survey import osmium, xy, cv, Patch, np, OUT, root

CACHE = OUT.parents[1] / 'sports'
SITES = {
    'gerland': (-109, 3781, 260, 320, 27.8),
    'astro': (5734, -955, 130, 180, -33.63),
    'velo': (1734.9, -2702, 130, 190, 15.58),
}


class Stadia(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.rows = []

    def way(self, w):
        if len(w.nodes)<2 or not w.nodes[0].location.valid():
            return
        x,z=xy(w.nodes[0])
        if any(abs(x-u)<200 and abs(z-v)<200 for u,v,*_ in SITES.values()):
            if any(k in w.tags for k in ('leisure','building','barrier','highway','sport')):
                self.rows.append((w.id,[xy(n) for n in w.nodes if n.location.valid()],dict(w.tags)))


def frame(name):
    x,z,w,h,angle=SITES[name]
    c,s=np.cos(np.radians(angle)),np.sin(np.radians(angle))
    return np.array([x,z]),np.array([[c,s],[-s,c]]),np.array([w,h])


def plates(name):
    centre,axes,extent=frame(name)
    step=.2
    bounds=centre+np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*extent*.5@axes
    patch=Patch(bounds,step,1)
    transform=np.column_stack([axes.T,(bounds[0]-patch.start)/step])
    for kind in ('photo','lidar'):
        view=cv.warpAffine(patch.get(lidar=kind=='lidar'),transform,tuple(np.rint(extent/step).astype(int)),
                           flags=cv.WARP_INVERSE_MAP | cv.INTER_NEAREST)
        if kind=='lidar':
            np.save(CACHE/(name+'.npy'),view)
            print(name,np.percentile(view[view>15000],[1,10,50,90,98,99.9]))
            view=cv.applyColorMap(np.clip((view*.01-162)*7,0,255).astype('uint8'),cv.COLORMAP_TURBO)
        cv.imwrite(str(CACHE/(name+'-'+kind+'.jpg')),view)
        w,h=extent//2
        for u in range(-w//10*10,w,10):
            i=(u+w)*5
            for v in range(-h//10*10,h,10):
                j=(v+h)*5
                cv.circle(view,(i,j),1,(0,0,255),-1)
                if u==0:
                    cv.putText(view,str(v),(1,j),cv.FONT_HERSHEY_SIMPLEX,.38,(70,255,255))
            cv.putText(view,str(u),(i,11),cv.FONT_HERSHEY_SIMPLEX,.38,(70,255,255))
        cv.imwrite(str(CACHE/(name+'-'+kind+'-grid.jpg')),view)


def plans(name):
    path=CACHE/'osm.pkl'
    if not path.exists():
        target=Stadia()
        target.apply_file(str(root/'lyon.osm.pbf'),locations=True)
        path.write_bytes(pickle.dumps(target.rows,protocol=5))
    centre,axes,extent=frame(name)
    for k,coords,tags in pickle.loads(path.read_bytes()):
        uv=(np.array(coords)-centre)@axes.T
        if (np.abs(uv.mean(0))>extent/2).any():
            continue
        if 'leisure' in tags or 'building' in tags:
            print(k,tags.get('name',tags.get('building',tags.get('leisure'))),uv.min(0).round(2),
                  uv.max(0).round(2),np.round(uv[:2],1).flatten())


def sections(name):
    """Keep local laser returns. All classifications are useful for seating,
    the concrete arcades and the position of light arrays above the roof."""
    from lyon_survey import laspy, raw, to_l93, Transformer
    reverse=Transformer.from_crs(2154,4326,always_xy=True)
    centre,axes,extent=frame(name)
    x,z=centre
    e,n=to_l93.transform(4.83365+x/77800,45.7578-z/111140)
    rx,rz=(extent*.5)@np.abs(axes)+3
    points=[]
    for i in range(int((e-rx)//500),int((e+rx)//500)+1):
        for j in range(int((n-rz)//500),int((n+rz)//500)+1):
            with laspy.open(raw/f'{i*5}-{j*5+5}.laz',laz_backend=laspy.LazBackend.Lazrs) as cloud:
                for part in cloud.chunk_iterator(1_000_000):
                    east,north,alt=np.asarray(part.x),np.asarray(part.y),np.asarray(part.z)
                    near=(np.abs(east-e)<rx)&(np.abs(north-n)<rz)
                    if not near.any():
                        continue
                    lon,lat=reverse.transform(east[near],north[near])
                    uv=(np.column_stack([(lon-4.83365)*77800,(45.7578-lat)*111140])-centre)@axes.T
                    valid=(np.abs(uv)<extent/2).all(1)
                    points.append(np.column_stack([uv[valid],alt[near][valid]]).astype('f4'))
    layer=np.vstack(points)
    print(name,len(layer))
    np.save(CACHE/(name+'-sections.npy'),layer)


def elevations(name):
    u,v,y=np.load(CACHE/(name+'-sections.npy')).T
    strips={
        'gerland':[(u,v,75,83,-82,82,160,186),(np.hypot(u,np.maximum(0,np.abs(v)-77)),np.arctan2(u,np.abs(v)-77)*77,74,79,-120,120,160,177),
                   (u,v,49,56,-66,66,159,207),(v,u,72,122,-65,65,161,197)],
        'astro':[(-u,v,25,34,-66,55,171,199),(v,u,-63,-4,-38,38,172,198),(u,v,15,34,-45,54,173,199)],
        'velo':[(v,u,-4,4,-56,56,165,174),(u,v,-5,5,-80,80,164,193)],
    }
    for i,(depth,horiz,a,b,l,r,low,top) in enumerate(strips[name]):
        mask=(depth>=a)&(depth<=b)&(horiz>=l)&(horiz<r)&(y>low)&(y<=top)
        img=np.zeros(((top-low)*10,(r-l)*10),'B')
        np.maximum.at(img,(((top-y[mask])*10).astype(int).clip(0,len(img)-1),
                           ((horiz[mask]-l)*10).astype(int).clip(0,img.shape[1]-1)),
                      (75+(depth[mask]-a)/(b-a)*180).astype('B'))
        img=cv.applyColorMap(cv.dilate(img,np.ones((2,2),'B')),cv.COLORMAP_TURBO)
        for k in range(l//5*5,r,5):
            for h in range(low,top,2):
                cv.circle(img,((k-l)*10,(top-h)*10),1,(255,255,255),-1)
            cv.putText(img,str(k),((k-l)*10,11),cv.FONT_HERSHEY_SIMPLEX,.38,(70,255,255))
        cv.imwrite(str(CACHE/f'{name}-elevation-{i}.jpg'),img)


def existing():
    # Inspect the actual source geometry and its ownership after municipal
    # overrides. Save the game terrain separately to check footing heights.
    code = """
import {terrain,landHeight} from './src/terrain.js'
import {buildings,footprints} from './src/placement.js'
import {footprintKey} from './src/facades.js'
import {writeFileSync} from 'node:fs'
const [out,sites]=process.argv.slice(1)
for(const [id,[x,z,w,h,ang]] of Object.entries(JSON.parse(sites))){
  const c=Math.cos(ang*Math.PI/180),s=Math.sin(ang*Math.PI/180)
  let solids=[],points=[],paths=[]
  for(let i=-2;i<=2;i++)for(let j=-2;j<=2;j++){
    const tile=terrain(x+i*240,z+j*240)
    if(!tile)continue
    const uv=(a,b)=>[(a/10-x)*c+(b/10-z)*s,(b/10-z)*c-(a/10-x)*s]
    const inside=([u,v])=>Math.abs(u)<w/2&&Math.abs(v)<h/2
    for(let [k,[bridge,xyz]] of buildings(tile).entries()){
      const xy=[],alt=[]
      for(let t=0;t<xyz.length;t+=3){xy.push(uv(xyz[t],xyz[t+2]));alt.push(xyz[t+1]/10)}
      if(xy.some(inside))solids.push([tile.key,[k,xyz.length,...xyz.slice(0,3)],xy,Math.min(...alt),Math.max(...alt)])
    }
    for(let [height,,,rings] of footprints(tile)){
      const xy=[]
      for(let t=0;t<rings[0].length;t+=2)xy.push(uv(...rings[0].slice(t,t+2)))
      if(xy.some(inside))solids.push([tile.key,footprintKey(rings),xy,0,height/10])
    }
    for(let [kind,a,b] of tile.points)if(inside(uv(a,b)))points.push([kind,...uv(a,b)])
    for(let [kind,,,coords] of tile.paths??[]){
      if(!Array.isArray(coords))continue
      let xy=[]
      for(let t=0;t<coords.length;t+=2)xy.push(uv(coords[t],coords[t+1]))
      if(xy.some(inside))paths.push([kind,xy])
    }
  }
  const ground=new Float32Array(w*h)
  let p=0
  for(let v=-h/2;v<h/2;v++)for(let u=-w/2;u<w/2;u++)
    ground[p++]=landHeight(x+c*u-s*v,z+c*v+s*u)
  writeFileSync(out+'/'+id+'-ground.f32',ground)
  writeFileSync(out+'/'+id+'-existing.json',JSON.stringify({solids,points,paths}))
}
"""
    subprocess.run(['node','--input-type=module','-e',code,str(CACHE),json.dumps(SITES)],check=True)
    for site in SITES:
        rows=json.loads((CACHE/(site+'-existing.json')).read_text())
        print(site,len(rows['paths']),len(rows['points']))
        for owner,identifier,vertices,low,top in rows['solids']:
            uv=np.asarray(vertices)
            print(owner,identifier,uv.min(0).round(1),uv.max(0).round(1),low,top)


def audit(names):
    """Compare fitted roofs and terraces to the same LiDAR survey. Project
    the actual meshes, keeping collars and prop instances out of the survey.
    No terrain or ground-level samples count towards the roof statistics.
    """
    owners={'gerland':[-985,-984],'astro':[22996],'velo':[6988]}
    code = """
import {sports} from './src/sports.js'
const result={}
for(const [name,keys] of Object.entries(JSON.parse(process.argv[1]))){
  const faces=result[name]=[]
  for(const key of keys)sports({key},{
    face(a,b,c,d){faces.push([a,b,c]);if(d)faces.push([a,c,d])},prop(){}
  })
}
console.log(JSON.stringify(result))
"""
    out=subprocess.check_output(['node','--input-type=module','-e',code,json.dumps(owners)])
    for name,triangles in json.loads(out).items():
        if name not in names:
            continue
        centre,axes,extent=frame(name)
        laser=np.load(CACHE/(name+'.npy'))*.01
        height,width=laser.shape
        tops=np.zeros_like(laser)
        tri=np.array(triangles)
        projected=((tri[:,:,[0,2]]-centre)@axes.T+extent/2)*5
        for points,alt in zip(projected,tri[:,:,1]):
            mat=np.column_stack([points,np.ones(3)])
            if abs(np.linalg.det(mat))<1e-4:
                continue
            a,b,c=np.linalg.solve(mat,alt)
            l,t=points.min(0).astype(int).clip(0)
            r,d=np.minimum([width,height],np.ceil(points.max(0)).astype(int)+1)
            if r<=l or d<=t:
                continue
            mask=np.zeros((d-t,r-l),'B')
            cv.fillConvexPoly(mask,np.rint(points-[l,t]).astype('i'),1)
            v,u=np.nonzero(mask)
            v+=t
            u+=l
            tops[v,u]=np.maximum(tops[v,u],a*u+b*v+c)
        z,x=np.indices(tops.shape)*.2
        x-=extent[0]/2
        z-=extent[1]/2
        if name=='gerland':
            masks={
                'long roofs':(abs(x)>45)&(abs(x)<76)&(abs(z)<60)&(abs(abs(x)-52.35)>2.5),
                'end canopies':(abs(x)<58)&(abs(z)>77)&(abs(z)<116)&(laser>183),
                'concourse':(abs(z)>87)&(laser>172)&(laser<174.5)&(np.hypot(x,abs(z)-77)>71),
            }
        elif name=='astro':
            masks={'main roof':(abs(x)<32)&(abs(z)<38)&(laser>195)&(laser<197)}
        else:
            masks={'terraces':(abs(x)>41.5)&(abs(x)<48.4)&(abs(z-1)<26)}
        for part,mask in masks.items():
            good=mask&(laser>160)
            delta=tops-laser
            paired=good&(tops>160)
            print(name,part,'matched',round(paired.sum()/good.sum(),3),'samples',int(paired.sum()),
                  'absolute m p50 / p90',np.percentile(np.abs(delta[paired]),[50,90]).round(2),
                  'bias',round(float(np.median(delta[paired])),2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--existing',action='store_true')
    parser.add_argument('--sections',action='store_true')
    parser.add_argument('--elevations',action='store_true')
    parser.add_argument('--audit',action='store_true')
    parser.add_argument('sites',nargs='*')
    options=parser.parse_args()
    CACHE.mkdir(parents=True,exist_ok=True)
    if options.existing:
        existing()
    if options.audit:
        audit(options.sites or SITES)
        raise SystemExit
    for site in options.sites or SITES:
        if options.sections:
            sections(site)
        if options.sections or options.elevations:
            elevations(site)
        plates(site)
        plans(site)
