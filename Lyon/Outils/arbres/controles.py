"""Verify the asset contract, footprint and vegetation overlap. Offline, read-only on upstream files."""
from pathlib import Path
import math
from collections import Counter
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import shapely
from shapely import geometry as geom,affinity
from scipy.spatial import cKDTree
import rasterio
from rasterio.features import rasterize
from sources import ROOT,DATA,CACHE,BBOX,load,save_json
from implantation import layers
from specimens import SPEC
from modeles import LODS,check

def pct(x):
    return round(float(100*x),2)

def shade(inst,output='couverture'):
    with rasterio.open(ROOT/'Cache'/'releves'/'sol.tif') as r:
        z=r.read(1); tr=r.transform
        bounds=r.bounds
    with rasterio.open(CACHE/'cime.tif') as r:
        h=r.read(1,window=r.window(*bounds))-z
    ell=[affinity.rotate(affinity.scale(geom.Point(t['e'],t['n']).buffer(1,quad_segs=12),xfact=t['rayon_x'],yfact=t['rayon_y']),t['yaw']) for t in inst]
    road=layers(ROOT/'Cache'/'voirie'/'chaussees.geojson')
    water=layers(ROOT/'Donnees'/'voirie'/'fpcplandeau.geojson')
    result={}
    for factor in (1,1.15):
        masks=ell if factor==1 else [affinity.scale(p,xfact=factor,yfact=factor) for p in ell]
        ma=rasterize(masks,h.shape,transform=tr).astype(bool)
        if factor==1: geomask=ma.copy()
        p=dict(surf_m2=round(float(ma.sum()*(tr.a**2)),1),lidar_m2=round(float((h>2).sum()*(tr.a**2)),1),
              support=pct((h[ma]>2).mean()))
        p['recouvrement']={x:pct(ma[h>x].mean()) for x in (2,5,8,15,20)}
        result[str(factor)]=p
    # Four colours isolate measured-only canopy, model-only extent, shared
    # footprint and context. This is a geometric QA map, not a game render.
    w=1300; hh=900
    base=np.array([243,240,234],np.uint8)
    rgb=np.broadcast_to(base,(*h.shape,3)).copy()
    if water: rgb[rasterize(water,h.shape,transform=tr)>0]=[172,205,220]
    if road: rgb[rasterize(road,h.shape,transform=tr)>0]=[173,172,168]
    colors=[(24,93,76),(206,106,38),(120,97,181)]
    rgb[geomask&(h>2)]=colors[0]; rgb[(~geomask)&(h>2)]=colors[1];rgb[geomask&(h<=2)]=colors[2]
    base_map=Image.fromarray(rgb).resize((w,hh),Image.Resampling.BOX)
    final=Image.new('RGB',(w+48,hh+138),'#fcfaf6')
    final.paste(base_map,(24,71))
    d=ImageDraw.Draw(final)
    fonts=Path('C:/Windows/Fonts')
    def font(n,b=False):
        file=fonts/('segoeuib.ttf' if b else 'segoeui.ttf')
        return ImageFont.truetype(file,n) if file.exists() else ImageFont.load_default(size=n)
    d.text((24,12),'Lyon · Contrôle des houppiers',fill='#17332b',font=font(29,True))
    d.text((w+24,22),f'{len(inst):,} arbres • Emprise Lambert-93 de 1 300 × 900 m'.replace(',',' '),fill='#32433c',font=font(18),anchor='ra')
    labels=['LiDAR et couronne modélisée','LiDAR seul, végétation au-dessus de 2 m','Couronne seule, plantation ou écart de gabarit']
    for x,label,col in zip((24,395,854),labels,colors):
        d.rectangle((x,hh+95,x+17,hh+112),fill=col)
        d.text((x+28,hh+91),label,fill='#32433c',font=font(17))
    d.rectangle((40,hh+39,144,hh+49),fill='#fcfaf6')
    d.rectangle((42,hh+41,142,hh+47),fill='#1c322f')
    d.text((151,hh+44),'100 m',anchor='lm',font=font(16,True),fill='#1c322f',stroke_width=2,stroke_fill='#fcfaf6')
    final.save(CACHE/(output+'.png'))
    return result

def validate():
    all_models=load(CACHE/'modeles.json')
    instances=load(CACHE/'instances.json')
    assert set(SPEC)=={s['id'] for s in all_models}
    assert set(t['id'] for t in instances)<=set(SPEC)
    assert len({t['source_id'] for t in instances})==len(instances)
    total_bytes=0
    quality={}
    for lod in LODS:
        triangles=[]
        for s in all_models:
            tri=0; shapes=[]
            for part in ('bark','leaf'):
                p=CACHE/lod/s['id']/(part+'.npz')
                total_bytes+=p.stat().st_size
                with np.load(p,allow_pickle=False) as archive:
                    a=dict(archive.items())
                tag=str(a['material'])
                assert str(a['role'])=='decor' and tag==('leaf' if part=='leaf' else 'planebark' if s['group']=='Platanus' else 'bark')
                for k,dt in dict(vertices='float64',faces='int32',uv='float32',normals='float32',color='uint8').items():
                    assert a[k].dtype==np.dtype(dt)
                assert a['uv'].shape==(len(a['vertices']),2)
                if part=='leaf': assert 0<=a['uv'].min()<=a['uv'].max()<=1
                else: assert a['vertices'][:,2].min()<-.1
                measured=check(a)
                assert measured==s['lods'][lod][part] and measured['opposite_pct']==0
                tri+=len(a['faces'])
                shapes.append(a['vertices'])
            height=max(v[:,2].max() for v in shapes)
            assert abs(height-s['hauteur'])<.01
            triangles.append(tri)
        quality[lod]=dict(min=min(triangles),max=max(triangles),total=sum(triangles))
    atlas=np.array(Image.open(CACHE/'leaf.png'))
    assert atlas.shape==(2048,2048,4) and atlas[:,:,3].min()==0 and atlas[:,:,3].max()==255
    coords=np.array([[t['e'],t['n'],t['h']] for t in instances])
    assert np.isfinite(coords).all() and (coords[:,2]>150).all() and (coords[:,2]<190).all()
    assert (coords[:,:2]>=BBOX[:2]).all() and (coords[:,:2]<BBOX[2:]).all()
    scales=np.array([t['scale'] for t in instances])
    assert np.isfinite(scales).all() and (scales>0.).all()
    gap=float(cKDTree(coords[:,:2]).query(coords[:,:2],k=2)[0][:,1].min())
    assert gap>=2.25
    aligned=sum('surface' in t and t['surface']!='lidar' for t in instances)
    if (CACHE/'ancrage.json').exists() and load(CACHE/'ancrage.json').get('applique'):
        assert aligned==len(instances), 'Au moins un axe non recale, relancer ancrage.py --appliquer'
    road=shapely.union_all(layers(ROOT/'Cache'/'voirie'/'chaussees.geojson'))
    water=shapely.union_all(layers(ROOT/'Donnees'/'voirie'/'fpcplandeau.geojson'))
    footprint=np.asarray([.77*max(t['diametre_tronc_m'],SPEC[t['id']].dbh*max(t['scale'][:2])) for t in instances])
    near=shapely.points(coords[:,:2])
    road_dist=shapely.distance(road,near)-footprint
    water_dist=shapely.distance(water,near)-footprint
    overlap=dict(chaussee=int(np.count_nonzero(road_dist<0)),eau=int(np.count_nonzero(water_dist<0)))
    result=dict(instances=len(instances),poses_recalees=aligned,modeles=len(all_models),triangles=quality,octets_maillages=total_bytes,
                 ecart_min_m=round(gap,3),echelles=[round(float(v),3) for v in (scales.min(),scales.max())],
                 intrusions=overlap,hauteurs_m=[round(float(v),2) for v in (coords[:,2].min(),coords[:,2].max())],
                 canopee=shade(instances))
    save_json(CACHE/'controles.json',result,2)
    print(result)
    if any(overlap.values()): raise ValueError(f'Intersection chaussée ou eau {overlap}')
if __name__=='__main__': validate()

