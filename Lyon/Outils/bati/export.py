"""Réunir les fragments de communes, projeter les couleurs de toiture et publier les dalles."""
import argparse, json, os, time
from pathlib import Path
from collections import Counter, defaultdict
from prepare import STAGE, combine, save_npz, save_features, selected
from citydata import ROOT,CACHE,atomic_json,catalog
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.windows import Window

MESH=CACHE/'meshes'
FOOT=CACHE/'empreintes'
REPORT=CACHE/'dalles'
ROOF=ROOT/'Donnees'/'terrain'/'Ortho2023_CC46_40cm.tif'
TO_CC46=Transformer.from_crs(2154,3946,always_xy=True)
VERSION=2

def median_rgb(rgb,group,total):
    count=np.bincount(group,minlength=total)
    keep=count>0
    out=np.zeros((total,3),np.uint8)
    mid=np.cumsum(count)-1-count//2
    for ch in range(3):
        order=np.lexsort((rgb[:,ch],group))
        out[keep,ch]=rgb[order[mid[keep]],ch]
    return out,count

def surface_keys(d):
    k=(d['building_id'].astype(np.int64)<<32)+d['surface_id'].astype(np.int64)
    keys,group=np.unique(k,return_inverse=True)
    byvertex=np.full(len(d['vertices']),-1,np.int32)
    byvertex[d['faces']]=group[:,None]
    if np.any(byvertex<0):raise ValueError('Sommet non référencé')
    return keys,group,byvertex

def roof_rgb(d,img,stats):
    keys,group,byvertex=surface_keys(d)
    f=d['faces']
    verts=d['vertices']
    x,y=TO_CC46.transform(verts[:,0],verts[:,1])
    c,r=~img.transform*(x,y)
    projected=np.column_stack((c,r))
    v=projected[f]
    sides=v[:,1:]-v[:,:1]
    area=.5*np.abs(sides[:,0,0]*sides[:,1,1]-sides[:,0,1]*sides[:,1,0])
    # Échantillonnage barycentrique uniforme par triangle. Éviter les sommets et les arêtes.
    counts=np.clip(np.ceil(area*.32),1,256).astype(np.int32)
    tri=np.repeat(np.arange(len(f)),counts)
    t=np.arange(len(tri))-np.repeat(np.cumsum(counts)-counts,counts)
    lu=np.sqrt((t+.5)/counts[tri])
    lv=(.5+t*.6180339887498949)%1
    bary=np.column_stack((1-lu,lu*(1-lv),lu*lv))
    bary=.91*bary+.03
    pixels=np.einsum('ij,ijk->ik',bary,v[tri]).astype(np.int64)
    px,py=pixels.T
    valid=(px>=0)&(px<img.width)&(py>=0)&(py<img.height)
    px,py,groups=px[valid],py[valid],group[tri[valid]]
    out=np.zeros(len(keys),np.uint8)
    if len(px):
        a,b=int(px.min()),int(py.min())
        w=Window(a,b,int(px.max())-a+1,int(py.max())-b+1)
        if w.width*w.height>80_000_000:raise ValueError(f'Emprise anormale {w}')
        rgb=img.read((1,2,3),window=w)[:,py-b,px-a].T
        mask=img.read_masks(1,window=w)[py-b,px-a]>0
        red,green,blue=rgb.astype(np.int16).T
        # Supprimer les fortes ombres et la plupart des cimes sans rendre les toits verts artificiels.
        mask&=(red+green+blue>117)&(red+green+blue<751)
        mask&=~((green>red+14)&(green>blue+8))
        measured,count=median_rgb(rgb[mask],groups[mask],len(keys))
        known=count>0
        out[known]=1
        stats['roof_rgb_samples']+=int(mask.sum())
        stats['roof_rgb_measured']+=int(known.sum())
        # Pour une petite joue de toiture masquée, reprendre uniquement son propre bâtiment.
        ids,bidx=np.unique(keys>>32,return_inverse=True)
        other,n=median_rgb(rgb[mask],bidx[groups[mask]],len(ids))
        borrow=(~known)&(n[bidx]>0)
        measured[borrow]=other[bidx[borrow]]
        out[borrow]=3
        stats['roof_rgb_borrowed']+=int(borrow.sum())
        use=out[byvertex]>0
        d['color'][use]=measured[byvertex[use]]
    stats['roof_rgb_fallback']+=int((out==0).sum())
    d['color_source']=out[byvertex]

def wall_info(d,levels,tones,stats):
    keys,group,byvertex=surface_keys(d)
    size=np.zeros((len(keys),2),np.float32)
    np.maximum.at(size,byvertex,d['uv'])
    d['wall_size']=size[byvertex]
    ids,bidx=np.unique(keys>>32,return_inverse=True)
    d['levels']=np.asarray([levels[int(i)] for i in ids],np.uint8)[bidx[byvertex]]
    d['color_source']=np.zeros(len(byvertex),np.uint8)
    stats['walls']+=len(keys)
    if not tones:return
    rgb=np.zeros((len(keys),3),np.uint8)
    provenance=np.zeros(len(keys),np.uint8)
    for j,key in enumerate(keys.tolist()):
        color=tones.get(key)
        if color is not None:
            rgb[j]=color[:3]
            provenance[j]=color[3]
    use=provenance[byvertex]!=0
    d['color'][use]=rgb[byvertex[use]]
    d['color_source']=provenance[byvertex]
    stats['wall_rgb_measured']+=int((provenance==2).sum())
    stats['wall_rgb_borrowed']+=int((provenance==4).sum())

def load(path):
    with np.load(path,allow_pickle=False) as d:return {k:d[k] for k in d.files}

def assemble(tile,fragments,img,force):
    outfile=REPORT/(tile+'.json')
    texture=CACHE/'teintes'/(tile+'.json')
    stamp=[VERSION,[(uid,(STAGE/uid/'done.json').stat().st_mtime_ns) for uid in fragments],
           texture.stat().st_mtime_ns if texture.exists() else 0,ROOF.stat().st_mtime_ns]
    stamp=json.loads(json.dumps(stamp))
    if outfile.exists() and not force:
        old=json.loads(outfile.read_bytes())
        if old.get('stamp')==stamp and all((MESH/name).exists() for name in old['meshes']) and (FOOT/(tile+'.geojson')).exists():
            return old
    features=[]
    bymat=defaultdict(list)
    for uid,mats in fragments.items():
        folder=STAGE/uid
        features.extend(json.loads((folder/(tile+'.geojson')).read_bytes())['features'])
        for mat in mats:bymat[mat].append(load(folder/(tile+'_'+mat+'.npz')))
    levels={p['properties']['building_id']:p['properties']['levels'] for p in features}
    if len(levels)!=len(features):raise ValueError('Bâtiment compté deux fois')
    tones={int(k):v for k,v in json.loads(texture.read_bytes()).items()} if texture.exists() else {}
    stats=Counter(buildings=len(features))
    files=[]
    minp=np.array([np.inf]*3)
    maxp=-minp
    for mat,parts in sorted(bymat.items()):
        arr=combine(parts)
        arr['material']=np.array(mat)
        arr['role']=np.array('barrier')
        if mat=='roof':roof_rgb(arr,img,stats)
        else:wall_info(arr,levels,tones,stats)
        stats['vertices']+=len(arr['vertices'])
        stats['triangles']+=len(arr['faces'])
        minp=np.minimum(minp,arr['vertices'].min(axis=0))
        maxp=np.maximum(maxp,arr['vertices'].max(axis=0))
        p=MESH/(tile+'_'+mat+'.npz')
        save_npz(p,arr,compress=True)
        stats['npz_bytes']+=p.stat().st_size
        files.append(p.name)
    save_features(FOOT/(tile+'.geojson'),features)
    info=dict(tile=tile,stamp=stamp,meshes=files,bounds_min=minp.tolist(),bounds_max=maxp.tolist(),stats=stats)
    atomic_json(outfile,info)
    return info

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--groupe',choices=['pilote','lyon','disponible','metropole'],default='pilote')
    a.add_argument('--force',action='store_true')
    a.add_argument('--tiles',nargs='+')
    opts=a.parse_args()
    for folder in (MESH,FOOT,REPORT):folder.mkdir(parents=True,exist_ok=True)
    cat=catalog()
    sectors=selected(opts.groupe,[],cat)
    fragments=defaultdict(dict)
    for uid in cat:
        path=STAGE/uid/'done.json'
        if uid not in sectors:continue
        if not path.exists():
            if opts.groupe=='disponible':continue
            raise FileNotFoundError(path)
        doc=json.loads(path.read_bytes())
        for tile,mats in doc['tiles'].items():fragments[tile][uid]=mats
    # Affecter la priorité aux dalles de la rue de la Barre et du Rhône.
    def distance(tile):
        x,y=tile[1:].split('_N')
        return (int(x)+125-843000)**2+(int(y)+125-6519125)**2
    stats=Counter()
    start=time.monotonic()
    data=[]
    with rasterio.open(ROOF) as img:
        if img.crs.to_epsg()!=3946:raise ValueError('Orthophoto non CC46')
        for i,tile in enumerate(sorted(opts.tiles or fragments,key=distance),1):
            info=assemble(tile,fragments[tile],img,opts.force)
            stats.update(info['stats'])
            data.append({k:info[k] for k in ('tile','bounds_min','bounds_max','meshes')})
            if i%50==0 or i==len(fragments):
                print(i,len(fragments),stats['buildings'],'bâtiments',round(time.monotonic()-start,1),'s',flush=True)
    print(dict(stats),flush=True)
    if not opts.tiles:
        atomic_json(CACHE/('index-'+opts.groupe+'.json'),dict(crs='EPSG:2154',unit='m',stats=stats,tiles=data))

if __name__=='__main__':main()

