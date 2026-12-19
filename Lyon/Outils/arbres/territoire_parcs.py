"""Independent canopy-index comparison by public park or square.

The reference index is not used to fit sizes. Different dates and canopy
definitions mean that these are diagnostics, not individual tree ground truth.
"""
import csv,math,time
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import shapely
from rasterio.features import rasterize
from rasterio.transform import from_origin
from territoire import WORK,INDEX,CACHE,ROOT,load,save_json
from territoire_sources import features,read
from territoire_detection import DIM

def instances():
    parts=[]
    for path in sorted(WORK.glob('E*_N*.npz')):
        with np.load(path,allow_pickle=False) as t:
            if len(t['xy'])==0:continue
            radius=t['scale'][:,:2]*(DIM[t['m'],1:2]*.5)
            parts.append(np.column_stack([t['xy'],radius,t['yaw'],t['h'],t['cat']]))
    p=load(CACHE/'instances.json')
    parts.append(np.asarray([(t['e'],t['n'],t['rayon_x'],t['rayon_y'],t['yaw'],t['hauteur'],
                              2 if t['origine']=='pcrs+lidar' else 0) for t in p]))
    pts=np.vstack(parts)
    assert len(pts)==load(INDEX)['count']+len(p)
    return pts

def projected_cover(area,items):
    """Rasterize oriented analytic ellipses on the park domain, counting each pixel once."""
    lo,bot,hi,top=area.bounds
    # Prefer 50 cm, 1 m or 2 m only for exceptionally large parks.
    step=.5
    while (hi-lo)*(top-bot)/step**2>7_000_000:step*=2.
    w=max(1,int(math.ceil((hi-lo)/step)));h=max(1,int(math.ceil((top-bot)/step)))
    region=rasterize([area],out_shape=(h,w),transform=from_origin(lo,top,step,step),dtype='uint8')
    coverage=np.zeros_like(region)
    for x,y,rx,ry,yaw in items[:,:5]:
        r=max(rx,ry)
        x0=max(0,int(math.floor((x-r-lo)/step)));x1=min(w,int(math.ceil((x+r-lo)/step)))
        y0=max(0,int(math.floor((top-y-r)/step)));y1=min(h,int(math.ceil((top-y+r)/step)))
        if x1<=x0 or y1<=y0:continue
        X=(np.arange(x0,x1)[None,:]+.5)*step+(lo-x)
        Y=(top-y)-(np.arange(y0,y1)[:,None]+.5)*step
        a=math.radians(yaw);c=math.cos(a);s=math.sin(a)
        coverage[y0:y1,x0:x1]|=((X*c+Y*s)/rx)**2+((Y*c-X*s)/ry)**2<=1.
    cells=int(region.sum())
    return float((region&coverage).sum()/cells) if cells else None

def main():
    start=time.monotonic()
    index=load(INDEX);assert index['complete']
    points=instances()
    lookup=cKDTree(points[:,:2])
    radius=points[:,2:4].max()+.02
    domain=shapely.union_all([shapely.geometry.shape(t['geometry']) for t in read(ROOT/'Donnees'/'reseau'/'communes.geojson.gz')['features']])
    out=[]
    for source in ('canoparcs','parcs'):
        for f in features(source):
            props=f['properties']; name=props.get('nom') or ''
            if name.startswith(('=','@','-','+')):name="'"+name
            poly=shapely.force_2d(shapely.geometry.shape(f['geometry']))
            if not shapely.is_valid(poly):poly=shapely.make_valid(poly)
            area=shapely.intersection(domain,poly)
            if area.is_empty or area.area<10.:continue
            x0,y0,x1,y1=area.bounds
            ids=lookup.query_ball_point([(x0+x1)*.5,(y0+y1)*.5],.5*max(x1-x0,y1-y0)+radius,p=np.inf)
            loc=points[np.array(ids,dtype=np.int32)]
            shapely.prepare(area)
            inside=shapely.intersects_xy(area,*loc[:,:2].T)
            relevant=inside|shapely.dwithin(area,shapely.points(loc[:,:2]),np.max(loc[:,2:4],axis=1))
            candidates=loc[inside]
            fraction=projected_cover(area,loc[relevant])
            observed=props.get('indiccanop')
            if observed is not None and not 0<=observed<=1:observed=None
            difference=100*(fraction-observed) if observed is not None and fraction is not None else None
            out.append(dict(source=source,gid=props['gid'],nom=name,aire_m2=round(area.area,1),
                part_domaine_pct=round(100*area.area/poly.area,1),poses=len(candidates),
                inventaire=int((candidates[:,6]<=1).sum()),pcrs_seul=int((candidates[:,6]==2).sum()),
                estimees=int((candidates[:,6]>=3).sum()),
                hauteur_mediane_m=round(float(np.median(candidates[:,5])),2) if len(candidates) else None,
                couverture_pct=round(100*fraction,2) if fraction is not None else None,
                indice_metropole_pct=round(100*observed,2) if observed is not None else None,
                ecart_points=round(difference,2) if difference is not None else None))
    dest=CACHE/'parcs.csv'
    with dest.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(out[0]),delimiter=';')
        writer.writeheader();writer.writerows(out)
    ref=[p for p in out if p['ecart_points'] is not None and p['part_domaine_pct']>=99. and p['aire_m2']>=500]
    errors=np.asarray([p['ecart_points'] for p in ref])
    scopes=np.asarray([p['aire_m2'] for p in ref])
    stats=dict(polygones=len(out),comparables=len(ref),mediane_points=round(float(np.median(errors)),2),
       mediane_absolue_points=round(float(np.median(np.abs(errors))),2),
       ecart_pondere_points=round(float(np.average(errors,weights=scopes)),2),
       au_moins_une_pose=sum(int(p['poses']>0) for p in ref),sites=sorted(ref,key=lambda q:q['aire_m2'],reverse=True)[:30])
    save_json(CACHE/'parcs_controles.json',stats,2)
    print({k:v for k,v in stats.items() if k!='sites'},round(time.monotonic()-start,1),flush=True)
    for r in stats['sites'][:6]:print(r['nom'],r['poses'],r['couverture_pct'],r['indice_metropole_pct'])
if __name__=='__main__':main()

