"""Independent checks for the regional tiled tree export, including all seams."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','GDAL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from collections import Counter
import argparse,hashlib,time
import cv2,numpy as np,shapely
from scipy.spatial import cKDTree
from territoire import DEST,WORK,INDEX,SIZE,COLLECTION,overview,groups,fingerprint
from territoire_contexte import Context,in_pilot,tile_name
from territoire_detection import ALL,DIM,NAMES
from territoire_images import Images
from sources import ROOT,CACHE,load,save_json
from modeles import check,LODS
from ancrage import mask
cv2.setNumThreads(1)

def percentiles(v):
    return [round(float(x),3) for x in np.percentile(v,[0,5,25,50,75,95,100])] if len(v) else []

def physical_radius(mesh,z=0.):
    v=mesh['vertices'];f=mesh['faces']
    i=f.ravel();j=f[:,[1,2,0]].ravel()
    mask=(v[i,2]<z)&(v[j,2]>=z)
    if not mask.any():return 0.
    a,b=v[i[mask]],v[j[mask]]
    pts=a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None]
    return np.linalg.norm(pts[:,:2],axis=1).max()

def validate_models():
    contact=[];shaft=[];triangles=Counter()
    for s in ALL:
        for i,k in enumerate(LODS):
            for part in ('bark','leaf'):
                with np.load(CACHE/k/s.id/(part+'.npz'),allow_pickle=False) as m:
                    a=dict(m.items())
                q=check(a)
                assert q['opposite_pct']==0
                triangles[k]+=q['triangles']
                if i==0 and part=='bark':
                    contact.append(physical_radius(a))
                    shaft.append(physical_radius(a,z=.65))
    return np.array(contact),np.array(shaft),dict(triangles)

def calibration():
    images=Images()
    bounds=(842300,6518600,843700,6519600)
    poses=load(CACHE/'instances.json')
    x=np.array([int(t['e']-bounds[0]) for t in poses])
    y=np.array([int(bounds[3]-t['n']) for t in poses])
    truth=np.array([t.get('lidar_haut_m') or 0 for t in poses])
    retained=truth>2
    output={}
    central=images.central
    for use in (True,False):
        images.central=central if use else None
        h,_,_=images.read_all(bounds)
        pred=cv2.dilate(h,np.ones((3,3),np.uint8))[y,x]+.39
        p=pred[retained]-truth[retained]
        output['1m' if use else '2m']=dict(count=len(p),median_bias_m=round(float(np.median(p)),3),
                   median_absolute_m=round(float(np.median(np.abs(p))),3),p90_absolute_m=round(float(np.percentile(np.abs(p),90)),3))
    images.central=central;images.close()
    return output

def verify():
    index=load(INDEX)
    if not index['complete']:raise RuntimeError('Run territoire.py to completion before verification')
    t0=time.monotonic()
    ctx=Context();jobs=groups(ctx)
    assert len(index['districts'])==len(ctx.names)==58
    assert index['count']==sum(t['count'] for t in index['tiles'])
    inventory=ctx.inventory.attr
    known={int(k):i for i,k in enumerate(inventory['aid']) if k}
    public=set();pcrs=set()
    pilot_rows=load(CACHE/'instances.json')
    pilot_public={int(t['alignement']) for t in pilot_rows if t.get('alignement')}
    pilot_axes={int(t['pcrs']) for t in pilot_rows if t.get('pcrs')}
    contact,shaft,triangles=validate_models()
    rhone=mask('rhone');voirie=mask('voirie')
    count=0;points=[];kinds=[];tops=[];radii=[];residuals=[];surfaces=[]
    overlap=Counter();foot_overlap=Counter();trunk_overlap=Counter()
    marks=Counter();evicted=[];mismatches=[]
    digest=hashlib.sha256()
    for k,(corner,tiles) in enumerate(jobs):
        key=tile_name(*corner)
        rec=load(WORK/(key+'.json'))
        assert rec['roads']==fingerprint(ctx,rec['bounds']),'Regenerate '+key
        with np.load(WORK/(key+'.npz'),allow_pickle=False) as saved:out=dict(saved.items())
        xy=out['xy'];n=len(xy)
        if not n:
            assert all(load(DEST/(t['id']+'.json'))==[] for t in rec['tiles'])
            continue
        x,y=xy.T
        assert np.isfinite(xy).all() and not in_pilot(x,y).any()
        assert shapely.intersects_xy(ctx.boundary,x,y).all()
        assert np.isfinite(out['scale']).all() and np.all(out['scale']>0)
        assert np.isfinite(out['z']).all() and np.isfinite(out['h']).all()
        assert np.isfinite(out['yaw']).all() and np.all(out['radius']>.25)
        assert np.max(np.abs(out['scale'][:,2]*DIM[out['m'],0]-out['h']))<.002
        assert np.max(np.abs(out['scale'][:,:2].max(axis=1)*DIM[out['m'],1]*.5-out['radius']))<.002
        # The published JSON must reproduce the checked binary poses. Check
        # boundaries, source keys, and rounded dimensional consistency.
        total=0
        for item in rec['tiles']:
            path=DEST/(item['id']+'.json')
            raw=path.read_bytes()
            digest.update(path.name.encode());digest.update(raw)
            assert len(raw)==item['bytes']
            data=load(path)
            a,b,c,d=item['bbox']
            ii=np.flatnonzero((x>=a)&(x<c)&(y>=b)&(y<d))
            assert len(data)==item['count']==len(ii)
            if not len(ii):continue
            assert np.array_equal(np.array([[t['e'],t['n']] for t in data]),xy[ii])
            assert np.array_equal([t['id'] for t in data],NAMES[out['m'][ii]])
            assert np.max(np.abs(np.array([t['scale'] for t in data])-out['scale'][ii]))<.000006
            assert np.max(np.abs(np.array([t['h'] for t in data])-out['z'][ii]))<.00055
            assert np.max(np.abs(np.array([t['hauteur'] for t in data])-out['h'][ii]))<.0051
            assert np.max(np.abs(np.array([t['rayon'] for t in data])-out['radius'][ii]))<.0051
            assert all(0<=t['yaw']<360 and t['origine']==COLLECTION[out['cat'][j]] for t,j in zip(data,ii))
            for t,j in zip(data,ii):
                if out['aid'][j]:
                    aid=int(out['aid'][j])
                    assert t['source_id']=='A'+str(aid) and aid not in public
                    assert t['genre']==inventory['genre'][known[aid]]
                    public.add(aid)
                else: assert t['genre'] is None
                if out['pid'][j]:
                    pid=int(out['pid'][j])
                    assert pid not in pcrs
                    if out['aid'][j]:assert pid==t.get('pcrs')
                    else:assert t['source_id']=='P'+str(pid)
                    pcrs.add(pid)
            total+=len(ii)
        assert total==n
        src=np.flatnonzero(out['aid']>0)
        units=out['scale'][:,:2].max(axis=1)
        dbh=units*DIM[out['m'],3]
        dbh[src]=np.maximum(dbh[src],inventory['dbh'][[known[int(q)] for q in out['aid'][src]]])
        base=.8*dbh
        pts=shapely.points(xy)
        blocks=ctx.blockers(rec['bounds'])
        for name,obstacles in blocks.items():
            overlap[name]+=len(np.unique(obstacles.query(pts,predicate='dwithin',distance=base)[0]))
            # Check a second envelope at the root flare, plus the shaft
            # 65 cm above local zero in the nominal model.
            foot_overlap[name]+=len(np.unique(obstacles.query(pts,predicate='dwithin',distance=units*contact[out['m']])[0]))
            trunk_overlap[name]+=len(np.unique(obstacles.query(pts,predicate='dwithin',distance=units*shaft[out['m']])[0]))
        diff=np.abs(ctx.terrain(x,y)-out['z'])
        if np.any(~np.isfinite(diff)) or diff.max()>.0006:mismatches.append([key,float(np.nanmax(diff))])
        residuals.append(diff)
        for label,geom in [('rhone',rhone),('voirie',voirie)]:
            if geom.is_empty:continue
            mark=shapely.intersects_xy(geom,x,y)
            marks[label]+=int(mark.sum())
            for j in np.flatnonzero(mark):surfaces.append([label,float(x[j]),float(y[j]),round(float(out['z'][j]),3)])
        points.append(xy);kinds.append(out['cat']);tops.append(out['h']);radii.append(out['radius'])
        count+=n
        if k%20==0:print(k+1,len(jobs),count,round(time.monotonic()-t0,1),flush=True)
    assert count==index['count']
    allxy=np.concatenate(points);kinds=np.concatenate(kinds);tops=np.concatenate(tops);radii=np.concatenate(radii)
    dist=cKDTree(allxy).query(allxy,k=2,workers=1)[0][:,1]
    near=cKDTree(allxy).query(ctx.inventory.pilot.data,workers=1)[0]
    bad=np.nonzero(dist<1.899)[0]
    out=dict(checked=count,tiles=index['tiles_count'],communes=len(ctx.names),geometry_triangles=triangles,
        source_ids=dict(inventaire=len(public),pcrs=len(pcrs)),overlap=dict(overlap),
        shared_pilot_ids=dict(inventaire=sorted(public&pilot_public),pcrs=sorted(pcrs&pilot_axes)),
        root_flare_upper_bound=dict(foot_overlap),shaft_upper_bound=dict(trunk_overlap),
        terrain_mismatches=mismatches,terrain_residual_max=round(float(np.nanmax(np.concatenate(residuals))),6),
        pilot_overlays=dict(marks),overlay_points=surfaces[:100],minimum_gap_m=round(float(dist.min()),4),
        minimum_pilot_gap_m=round(float(near.min()),4),too_close=len(bad),too_close_positions=allxy[bad[:30]].tolist(),
        quantiles=[0,5,25,50,75,95,100],height_m=percentiles(tops),radius_m=percentiles(radii),
        calibration=calibration(),sha256_tiles=digest.hexdigest())
    out['passed']=not (len(bad) or mismatches or any(overlap.values()) or any(trunk_overlap.values()) or near.min()<1.899 or any(out['shared_pilot_ids'].values()))
    save_json(CACHE/'metropole_controles.json',out,2)
    print({k:v for k,v in out.items() if k not in ('overlay_points','too_close_positions')})
    if not out['passed']:raise RuntimeError('Revoir les contrôles régionaux')
if __name__=='__main__':verify()

