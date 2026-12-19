"""Vérification des fichiers publiés, maillages, correspondances et couleurs."""
from collections import Counter
import os,json,time,argparse
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['NUMEXPR_NUM_THREADS']='1'
import numpy as np
import pyogrio
import shapely as sh
from citydata import CACHE,atomic_json
from comparer import DEST,OUT
from export import load
from prepare import save_npz
from normales import correct

TYPES=dict(vertices=('float64',3),faces=('int32',3),color=('uint8',3),uv=('float32',2),
           color_source=('uint8',1),building_id=('int32',1),surface_id=('int32',1))
def verify_file(path,stats,context=None):
    d=load(path)
    if context is not None:
        ids,geo,base,changed=context
        owners=np.searchsorted(ids,d['building_id'])
        if not np.all(ids[owners]==d['building_id']):raise ValueError(f'{path} identifiant orphelin')
        fixes=correct(d,str(d['material']),owners,geo,base)
        if fixes:
            save_npz(path,d,compress=True)
            d=load(path)
            stats.update(fixes)
            changed[path.name]=dict(fixes)
    v=d['vertices'];f=d['faces'];uv=d['uv']
    mat=str(d['material'])
    if not path.stem.endswith('_'+mat) or str(d['role'])!='barrier':raise ValueError(path)
    schemas=dict(TYPES)
    if mat!='roof':schemas.update(dict(wall_size=('float32',2),levels=('uint8',1)))
    for field,(dtype,dim) in schemas.items():
        a=d[field];n=len(f) if field in ('faces','building_id','surface_id') else len(v)
        shape=(n,) if dim==1 else (n,dim)
        if a.dtype!=dtype or a.shape!=shape or not np.isfinite(a).all():raise ValueError(f'{path} {field}')
    if f.min()<0 or f.max()>=len(v) or len(np.unique(f))!=len(v):raise ValueError(f'{path} indices')
    if not (815000<=v[:,0].min()<=v[:,0].max()<=870000 and 6480000<=v[:,1].min()<=v[:,1].max()<=6550000 and 100<v[:,2].min()<=v[:,2].max()<850):raise ValueError(f'{path} coordonnées')
    tri=v[f]
    cp=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    area=np.linalg.norm(cp,axis=1)*.5
    if np.min(area)<1e-10:raise ValueError(f'{path} aire nulle')
    u=uv[f].astype(np.float64)
    e=u[:,1:]-u[:,:1]
    sign=e[:,0,0]*e[:,1,1]-e[:,0,1]*e[:,1,0]
    stats['uv_inverted']+=int((sign<-.00001).sum())
    if mat=='roof':
        neg=cp[:,2]<-.00001
        stats['roof_down_faces']+=int(neg.sum())
        stats['roof_down_area_m2']+=float(np.sum(area[neg]))
    if np.min(uv)<-.0001:raise ValueError(f'{path} UV négatives')
    if mat!='roof' and np.any(uv>d['wall_size']+.0005):raise ValueError(f'{path} UV hors façade')
    stats['files']+=1
    stats['vertices']+=len(v)
    stats['triangles']+=len(f)
    stats['npz_bytes']+=path.stat().st_size
    stats['area_mesh_m2']+=float(area.sum())
    stats[mat+'_faces']+=len(f)
    return d,mat,cp,area

def audit_set(folder,df,reference,primary=False,repair=False):
    df=df.sort_values('building_id').reset_index(drop=True)
    ids=df.building_id.to_numpy()
    geo=df.geometry.to_numpy()
    n=len(df)
    walls=np.zeros(n,np.int32)
    roofs=np.zeros(n,np.int32)
    facing=np.zeros((n,2),np.int32)
    projected=np.zeros(n)
    stats=Counter()
    anomalies=[]
    listed=set()
    changed={}
    correction=(ids,geo,df.z_min.to_numpy(),changed) if primary and repair else None
    start=time.monotonic()
    for no,tile in enumerate(reference,1):
        for name in tile['meshes']:
            if name in listed:raise ValueError('Fichier répété '+name)
            listed.add(name)
            path=folder/name
            d,mat,cp,area=verify_file(path,stats,correction)
            index=np.searchsorted(ids,d['building_id'])
            if not np.all(ids[index]==d['building_id']):raise ValueError(f'{path} identifiant orphelin')
            if mat=='roof':
                np.add.at(roofs,index,1)
                np.add.at(projected,index,np.abs(cp[:,2])*.5)
            else:np.add.at(walls,index,1)
            if primary and mat!='roof':
                if not np.all(df.tile.to_numpy()[index]==tile['tile']):raise ValueError(f'{path} mauvaise dalle')
                if (cp[:,2]<-1e-5).any():stats['sloped_wall_faces']+=int((cp[:,2]<-1e-5).sum())
                # Contrôle géométrique de plusieurs murs par bâtiment. Écarter les
                # pignons, acrotères et retraits non situés au droit de la semelle.
                usable=(area>.50)&(np.abs(cp[:,2])<.0005)
                samples=np.flatnonzero(usable)[::7]
                if len(samples):
                    x=d['vertices'][d['faces'][samples]].mean(axis=1)
                    normal=cp[samples,:2]/(2*area[samples,None])
                    j=index[samples]
                    a=x[:,:2]-.06*normal
                    b=x[:,:2]+.06*normal
                    behind=sh.contains_xy(geo[j],a[:,0],a[:,1])
                    front=sh.contains_xy(geo[j],b[:,0],b[:,1])
                    np.add.at(facing[:,0],j,(behind&~front).astype(np.int32))
                    np.add.at(facing[:,1],j,(front&~behind).astype(np.int32))
        if primary and any(k in changed for k in tile['meshes']):
            tag=CACHE/'dalles'/(tile['tile']+'.json')
            metadata=json.loads(tag.read_bytes())
            metadata['stats']['npz_bytes']=sum((folder/name).stat().st_size for name in tile['meshes'])
            atomic_json(tag,metadata)
        if no%700==0:print(folder,no,round(time.monotonic()-start,1),'s',flush=True)
    if listed!={p.name for p in folder.glob('*.npz')}:raise ValueError(f'{folder} inventaire incomplet')
    stats['tiles']=len(reference)
    stats['buildings']=n
    stats['no_walls']=int((walls==0).sum())
    stats['no_roofs']=int((roofs==0).sum())
    stats['orientation_outside']=int(facing[:,0].sum())
    stats['orientation_inside']=int(facing[:,1].sum())
    stats['orientation_conflict']=int(((facing[:,1]>0)&(facing[:,1]>facing[:,0])).sum())
    if primary:
        ground=sh.area(geo)
        stats['roof_projected_m2']=round(float(projected.sum()),3)
        stats['footprint_m2']=round(float(ground.sum()),3)
        unusual=(np.abs(ground-projected)>np.maximum(ground*.05,3))|(walls==0)|(roofs==0)|(facing[:,1]>facing[:,0])|(df.z_max<=df.z_min)
        for k in np.flatnonzero(unusual):
            anomalies.append(dict(building_id=int(ids[k]),gml_id=df.gml_id.iloc[k],tile=df.tile.iloc[k],
                                  roof_m2=round(float(projected[k]),2),footprint_m2=round(float(ground[k]),2),
                                  outward=int(facing[k,0]),inward=int(facing[k,1]),
                                  height_m=round(float(df.z_max.iloc[k]-df.z_min.iloc[k]),3)))
        atomic_json(CACHE/'ecarts-geometrie.json',anomalies)
        if changed:atomic_json(CACHE/'orientations-corrigees.json',changed)
    if ((walls==0)&(roofs==0)).any():raise ValueError('Objet sans aucune face')
    print(stats,flush=True)
    return stats

def audit_reprises():
    patch=OUT/'reprises'
    mask=json.loads((patch/'remplacement.json').read_bytes())
    frame=pyogrio.read_dataframe(patch/'reprises.gpkg',layer='reprises')
    result=audit_set(patch/'meshes',frame,mask['tiles'])
    if sorted(frame.building_id.tolist())!=mask['add_building_ids']:raise ValueError('Incohérence ID de reprises')
    if sorted(set(frame.old_id.tolist()))!=mask['remove_building_ids']:raise ValueError('Incohérence masque de reprises')
    return result

def audit(repair=False):
    report={}
    old=pyogrio.read_dataframe(CACHE/'empreintes.gpkg',layer='batiments',columns=['building_id','gml_id','tile','z_min','z_max'])
    # Mise à jour des compteurs globaux depuis les fiches par dalle, y compris les reprises ciblées.
    index=json.loads((CACHE/'index-metropole.json').read_bytes())
    summary=Counter()
    for entry in index['tiles']:
        meta=json.loads((CACHE/'dalles'/(entry['tile']+'.json')).read_bytes())
        summary.update(meta['stats'])
    index['stats']=summary
    atomic_json(CACHE/'index-metropole.json',index)
    report['metropole']=audit_set(CACHE/'meshes',old,index['tiles'],True,repair)
    index['stats']['npz_bytes']=report['metropole']['npz_bytes']
    atomic_json(CACHE/'index-metropole.json',index)
    report['attribution_couleurs']=dict((k,v) for k,v in summary.items() if 'rgb' in k)
    additions=pyogrio.read_dataframe(DEST,layer='ajouts',columns=['building_id'])
    idx=json.loads((OUT/'index.json').read_bytes())
    report['ajouts']=audit_set(OUT/'meshes',additions,idx['tiles'])
    current=pyogrio.read_dataframe(DEST,layer='operation_to_lyon',columns=['building_id'])
    root=OUT/'to-lyon'
    mask=json.loads((root/'remplacement.json').read_bytes())
    tour=[dict(tile=mask['tile'],meshes=sorted(p.name for p in (root/'meshes').glob('*.npz')))]
    report['operation_to_lyon']=audit_set(root/'meshes',current,tour)
    oldgeo=old.geometry.to_numpy()
    tree=sh.STRtree(oldgeo)
    newgeo=additions.geometry.to_numpy()
    a,b=tree.query(newgeo,predicate='intersects')
    areas=sh.area(sh.intersection(newgeo[a],oldgeo[b]))
    report['ajouts']['max_overlap_2018_m2']=float(areas.max(initial=0))
    report['ajouts']['total_overlap_2018_m2']=float(areas.sum())
    a,b=tree.query(current.geometry.to_numpy(),predicate='intersects')
    areas=sh.area(sh.intersection(current.geometry.to_numpy()[a],oldgeo[b]))
    ids=sorted(set(old.building_id.to_numpy()[b[areas>.05]].tolist()))
    report['operation_to_lyon']['old_intersections']=ids
    if ids!=sorted(mask['remove_building_ids']):raise ValueError(f'Masque To-Lyon incompatible {ids}')
    if set(old.building_id)&(set(current.building_id)|set(additions.building_id)):raise ValueError('Croisement d’identifiants')
    report['reprises']=audit_reprises()
    atomic_json(CACHE/'audit.json',report)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corriger',action='store_true',help='Réorienter les murs retournés à la semelle et les triangles descendants de toit')
    audit(parser.parse_args().corriger)

