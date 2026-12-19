"""Contrôle du terrain livré. Lit les NPZ, les JPG et les échantillons de référence sur disque."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import rasterio as rio
import shapely as sh

from relief import ROOT,CACHE,INDEX,MESHES,TEXTURES,Tile,Terrain,pattern,topology
from sources_sol import Survey,PILOT,SURVEY
from construire import domain,save
from masques import MASK_INDEX,MASKS

def ensure(value,text):
    if not value:
        raise ValueError(text)

def stats(error):
    err=np.asarray(error,dtype='float64')
    ensure(len(err)>0 and np.isfinite(err).all(),'Échantillons absents ou invalides')
    return dict(n=int(len(err)),abs_median_m=float(np.median(np.abs(err))),
                abs_p95_m=float(np.percentile(np.abs(err),95)),abs_p99_m=float(np.percentile(np.abs(err),99)),
                abs_max_m=float(np.abs(err).max()),bias_m=float(err.mean()),rmse_m=float(np.sqrt((err**2).mean())))

def seams(vertices,bbox):
    x,y,x1,y1=bbox
    for axis,value in ((0,x),(0,x1),(1,y),(1,y1)):
        subset=vertices[vertices[:,axis]==value]
        line=subset[np.argsort(subset[:,1-axis])]
        if len(line)!=x1-x+1 or not np.all(np.diff(line[:,1-axis])==1):
            raise ValueError('Pas incorrect sur un raccord de dalle')
        for i in range(0,x1-x,250):
            key=(axis,int(line[i,0]),int(line[i,1]))
            yield key,line[i:i+251,2].copy()

def geometry(row):
    x,y,x1,y1=row['bbox']
    key=row['id']
    size=x1-x
    step=row['step_m']
    path=MESHES/(key+'.npz')
    ensure(path.stat().st_size==row['mesh_bytes'],key+' taille du NPZ')
    with np.load(path,allow_pickle=False) as archive:
        v=archive['vertices']
        f=archive['faces']
        uv=archive['uv']
        c=archive['color']
        offset=archive['cell_offsets'] if 'cell_offsets' in archive else None
        ensure(str(archive['role'])==str(archive['material'])=='terrain',key+' rôle')
        ensure(str(archive['texture'])==key,key+' texture')
    ensure(v.shape==(row['vertices'],3) and v.dtype==np.float64 and np.isfinite(v).all(),key+' sommets')
    ensure(f.shape==(row['faces'],3) and f.dtype==np.int32 and f.min()>=0 and f.max()<len(v),key+' triangles')
    xy=pattern(size,step)[0]
    ensure(np.array_equal(v[:len(xy),:2],xy+[x,y]),key+' origine')
    if offset is not None:
        from falaises import SPECIAL,verify
        ensure(key in SPECIAL and row.get('adaptive_step_m')==.5,key+' niveau de détail inattendu')
        verify(v,f,offset)
        xy=v[:,:2]-[x,y]
    else:
        ensure(len(v)==len(xy),key+' nombre de points')
    ensure(uv.shape==(len(v),2) and np.isfinite(uv).all() and uv.min()==0. and uv.max()==1.,key+' UV')
    ensure(np.max(np.abs(uv*size-np.column_stack([xy[:,0],size-xy[:,1]])))<.0002,key+' orientation des UV')
    ensure(c.dtype==np.uint8 and c.shape==v.shape and c.min()==255,key+' couleur')
    if offset is None:
        ensure(np.array_equal(topology(size,step,v[:,2]),f),key+' topologie')
    # Aire positive et exactement égale à la surface planimétrique de la dalle.
    a,b,d=xy[f[:,0]],xy[f[:,1]],xy[f[:,2]]
    ab,ad=b-a,d-a
    cross=ab[:,0]*ad[:,1]-ab[:,1]*ad[:,0]
    ensure(cross.min()>0 and cross.sum()==2*size**2,key+' orientation ou aire')
    path=TEXTURES/(key+'.jpg')
    ensure(path.stat().st_size==row['texture_bytes'],key+' taille du JPG')
    with Image.open(path) as image:
        ensure(image.format=='JPEG' and image.mode=='RGB' and image.size==(row['pixels'],)*2,key+' format du JPG')
        image.draft('RGB',(90,90))
        image.load()
        ensure(np.asarray(image).max()>0,key+' texture vide')
    return Tile(v,f,size,step,offset)

def check_mask(row,params):
    key=row['id']
    path=MASKS/(key+'.png')
    ensure(path.stat().st_size==params['bytes'],key+' taille du PNG')
    a=cv2.imread(str(path),cv2.IMREAD_UNCHANGED)
    ensure(a.dtype==np.uint8 and a.shape==(params['pixels'],params['pixels'],3),key+' format PNG')
    b,g,r=cv2.split(a)
    for channel,name in ((r,'grass_px'),(g,'mineral_px'),(b,'slope_px')):
        ensure(cv2.countNonZero(channel)==params[name] and int(cv2.sumElems(channel)[0])==255*params[name],key+' '+name)
    conflicts=cv2.bitwise_or(cv2.bitwise_and(r,g),cv2.bitwise_and(cv2.bitwise_or(r,g),b))
    ensure(cv2.countNonZero(conflicts)==0,key+' matières superposées')

def direct_lidar():
    """Centres de cellules LiDAR classe 2, uniquement là où le support est mesuré sans interpolation."""
    with np.load(SURVEY/'points.npz',allow_pickle=False) as ds:
        height=ds['sol']
    with rio.open(SURVEY/'qualite.tif') as ds:
        quality=ds.read(1)
    with rio.open(SURVEY/'tremies.tif') as ds:
        outside=ds.read(1)==ds.nodata
    i,j=np.nonzero((quality==1)&np.isfinite(height)&outside)
    ids=np.random.default_rng(2023).choice(len(i),min(len(i),100000),replace=False)
    i,j=i[ids],j[ids]
    x=PILOT[0]+(j+.5)/4
    y=PILOT[3]-(i+.5)/4
    z=Terrain(maxsize=3)(x,y)
    return stats(z-height[i,j])

def check(pilot=False,with_masks=False,samples=384):
    cv2.setNumThreads(1)
    doc=json.loads(INDEX.read_bytes())
    rows=[r for r in doc['tiles'] if not pilot or r['pilot']]
    if not pilot:
        ensure(doc['complete'] and len(rows)==doc['target_tiles'],'Production géométrique incomplète')
    masks={}
    if with_masks:
        masks={r['id']:r for r in json.loads(MASK_INDEX.read_bytes())['tiles']}
    ensure(len({r['id'] for r in rows})==len(rows),'Identifiants en double')
    polygons=[sh.box(*r['bbox']) for r in rows]
    footprint=sh.union_all(polygons)
    target=sh.box(*PILOT) if pilot else domain()
    ensure(abs(sum(g.area for g in polygons)-footprint.area)<.001,'Chevauchement des dalles')
    ensure(target.difference(footprint).area<.001,'Lacune dans l’emprise')
    sh.prepare(target)
    rng=np.random.default_rng(2154)
    mismatch=0.
    paired=mixed=0
    open_edges={}
    residuals=defaultdict(list)
    extremes=[]
    slopes=[]
    with Survey() as ref:
        for i,row in enumerate(rows):
            tile=geometry(row)
            if with_masks:
                check_mask(row,masks[row['id']])
            for edge,h in seams(tile.vertices,row['bbox']):
                if edge in open_edges:
                    level,prev=open_edges.pop(edge)
                    mixed+=int(level!=row['lod'])
                    paired+=1
                    mismatch=max(mismatch,float(np.abs(h-prev).max()))
                else:
                    open_edges[edge]=(row['lod'],h)
            u=rng.random(samples)*tile.size+tile.x0
            v=rng.random(samples)*tile.size+tile.y0
            expected,missing,_=ref.heights(u,v)
            inside=sh.intersects_xy(target,u,v)&(~missing|ref.last_rge)
            if inside.any():
                sampled=tile.at(u[inside],v[inside])
                difference=sampled-expected[inside]
                residuals[row['lod']].extend(difference)
                for k in np.flatnonzero(np.abs(difference)>1):
                    extremes.append(dict(id=row['id'],x=float(u[inside][k]),y=float(v[inside][k]),
                        reference_m=float(expected[inside][k]),ground_m=float(sampled[k]),
                        error_m=float(difference[k]),rge=bool(ref.last_rge[inside][k])))
            nodes=tile.vertices[:(tile.n+1)**2].reshape(tile.n+1,tile.n+1,3)
            for axis in (0,1):
                jump=np.abs(np.diff(nodes[:,:,2],axis=axis))
                for j,k in np.argwhere(jump>max(5.,tile.step*2.)):
                    n=nodes[j,k]
                    slopes.append(dict(id=row['id'],x=float(n[0]),y=float(n[1]),axis='NS' if axis==0 else 'EO',
                                       length_m=tile.step,delta_m=float(jump[j,k])))
            if (i+1)%50==0:
                print(i+1,'dalles vérifiées, écart de bord max.',mismatch,'m',flush=True)
    ensure(mismatch<1e-8,'Fissures entre dalles')
    ensure(len(open_edges)*250==footprint.length,'Contour interne non refermé')
    control=direct_lidar()
    result=dict(tiles=len(rows),levels=dict(Counter(r['lod'] for r in rows)),
                vertices=sum(r['vertices'] for r in rows),faces=sum(r['faces'] for r in rows),
                target_m2=target.area,tile_area_m2=footprint.area,uncovered_m2=target.difference(footprint).area,
                paired_250m=paired,mixed_lod_250m=mixed,max_seam_error_m=mismatch,
                zmin=min(t['zmin'] for t in rows),zmax=max(t['zmax'] for t in rows),
                dem_fallback_nodes=sum(t['dem_fallback_vertices'] for t in rows),
                dem_fallback_inside=sum(t['dem_fallback_inside'] for t in rows),
                rge_nodes=sum(t.get('rge_vertices',0) for t in rows),
                rge_inside=sum(t.get('rge_inside',0) for t in rows),
                ortho_fallback_px=sum(t.get('rgb_fallback_px',0) for t in rows),
                bd_ortho_px=sum(t.get('bd_ortho_px',0) for t in rows),
                masks_checked=with_masks,mesh_bytes=sum(t['mesh_bytes'] for t in rows),
                texture_bytes=sum(t['texture_bytes'] for t in rows),
                max_projection_error_m=max(t['project_error_m'] for t in rows),
                pilot_lidar_class_2=control,interpolation_vs_source={k:stats(e) for k,e in residuals.items()})
    ensure(result['dem_fallback_nodes']==result['rge_nodes'],'Complément d’altitude incomplet')
    ensure(result['ortho_fallback_px']==result['bd_ortho_px'],'Complément orthophoto incomplet')
    if with_masks:
        result.update(mask_bytes=sum(masks[r['id']]['bytes'] for r in rows),
                      pixels={k:sum(masks[r['id']][k] for r in rows)
                              for k in ('grass_px','mineral_px','slope_px','low_added_px')})
    save(CACHE/('ecarts_pilote.json' if pilot else 'ecarts.json'),
         dict(samples_over_1m=sorted(extremes,key=lambda r:-abs(r['error_m'])),
              steep_edges=sorted(slopes,key=lambda r:-r['delta_m'])))
    save(CACHE/('controle_pilote.json' if pilot else 'controle.json'),result)
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--pilot',action='store_true')
    args.add_argument('--masks',action='store_true')
    params=args.parse_args()
    check(params.pilot,params.masks)
