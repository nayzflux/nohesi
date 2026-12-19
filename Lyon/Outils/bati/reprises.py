"""Candidats indépendants de remplacement des volumes 2018 quasi nuls ou enterrés."""
from collections import Counter
import os,zlib
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['NUMEXPR_NUM_THREADS']='1'
import geopandas as gp
import numpy as np
import pyogrio
import rasterio
import shapely as sh
from citydata import CACHE,atomic_json
from comparer import DEST,OUT,cadastre,roads
from prepare import save_features,feature,save_npz
from export import ROOF,roof_rgb
from enveloppe import Builder
from shell import MODERN,FLAT

HERE=OUT/'reprises'

def scan():
    old=pyogrio.read_dataframe(CACHE/'empreintes.gpkg',layer='batiments',where='height_m <= .3')
    byid={r.building_id:r for r in old.itertuples()}
    candidates=[]
    for r in byid.values():
        hits=pyogrio.read_dataframe(DEST,layer='ign_actuel',bbox=r.geometry.bounds)
        for q in hits.itertuples():
            if q.etat!='En service' or q.nature_z not in ('Corrélation','Photogrammétrie') or q.precision_z>1.5:continue
            if q.z_min<130 or q.height<=1.2:continue
            if q.geometry.intersection(r.geometry).area<.5:continue
            affected=pyogrio.read_dataframe(CACHE/'empreintes.gpkg',layer='batiments',bbox=q.geometry.bounds)
            if any(w.building_id!=r.building_id and w.geometry.intersection(q.geometry).area>.005 for w in affected.itertuples()):continue
            candidates.append((r,q))
    full=np.array([b.geometry for r,b in candidates])
    cover,year=cadastre(full)
    margin=roads(full)
    records=[]
    with np.load(CACHE/'saint-priest.npz',allow_pickle=False) as d:x,y,z=d['xyz'].T
    for i,(r,q) in enumerate(candidates):
        if margin[i]<.25:continue
        reason=None
        count=0
        base=q.z_min
        top=base+q.height
        if r.gml_id=='69290CX45':
            inside=sh.contains_xy(q.geometry,x,y)
            sample=z[inside]
            # Seulement les retours classés bâtiment, avec densité et hauteur suffisantes.
            if len(sample)>=max(100,25*q.area_m2) and np.median(sample)>base+2:
                reason='lidar_2023'
                count=len(sample)
                top=float(np.median(sample))
        elif q.area_m2>=30 and q.height>=2.5:
            if q.confirmation>=2019:reason='photogrammetrie_recente'
            elif cover[i]>=.80 and q.creation>=2019:reason='correlation_et_pci'
        if not reason:continue
        center=q.geometry.centroid
        tile=f'E{int(center.x//250)*250}_N{int(center.y//250)*250}'
        records.append(dict(building_id=q.building_id,cleabs=q.cleabs,tile=tile,old_id=r.building_id,
            old_ref=r.gml_id,z_min=base,z_max=round(top,3),area_m2=q.area_m2,levels=max(q.level_ign,0),
            address=r.address,proof=reason,points_lidar=count,pci_cover=float(cover[i]),pci_year=int(year[i]),
            margin_m=float(margin[i]),confirmation=q.confirmation,geometry=q.geometry))
    frame=gp.GeoDataFrame(records,geometry='geometry',crs=2154)
    if not frame.building_id.is_unique:raise ValueError('Objet sélectionné deux fois')
    # Vérifier les intersections avec la couche d'ajouts existante et les autres reprises.
    extra=pyogrio.read_dataframe(DEST,layer='ajouts',columns=['building_id'])
    other=np.concatenate([frame.geometry.to_numpy(),extra.geometry.to_numpy()])
    left,right=sh.STRtree(other).query(frame.geometry.to_numpy(),predicate='intersects')
    mask=left<right
    overlap=sh.area(sh.intersection(frame.geometry.to_numpy()[left[mask]],other[right[mask]]))
    if overlap.max(initial=0)>.01:raise ValueError(f'Conflit entre objets de reprise {overlap.max()}')
    return frame

def build():
    HERE.mkdir(exist_ok=True,parents=True)
    (HERE/'meshes').mkdir(exist_ok=True)
    frame=scan()
    pyogrio.write_dataframe(frame,HERE/'reprises.gpkg',layer='reprises',promote_to_multi=True,driver='GPKG')
    features=[]
    tiles=[]
    stats=Counter()
    with rasterio.open(ROOF) as ortho:
        for tile,gr in frame.groupby('tile'):
            b=Builder()
            recent=[]
            for row in gr.itertuples():
                b.begin(row.building_id,row.levels)
                seed=zlib.crc32(row.cleabs.encode('ascii'))
                wall=MODERN[seed%len(MODERN)]
                roof=FLAT[(seed>>8)%len(FLAT)]
                b.extrusion(row.geometry,row.z_min,row.z_max,'concrete',wall,('roof',roof))
                if row.pci_year>2023 or row.confirmation>2023:recent.append(row.building_id)
                attrs={k:v for k,v in row._asdict().items() if k not in ('geometry','Index')}
                features.append(feature(attrs,row.geometry))
            paths=[]
            for mat,obj in b.arrays():
                if mat=='roof':
                    ref=obj['color'].copy()
                    roof_rgb(obj,ortho,Counter())
                    keep=np.unique(obj['faces'][np.isin(obj['building_id'],recent)])
                    obj['color'][keep]=ref[keep]
                    obj['color_source'][keep]=0
                path=HERE/'meshes'/(tile+'_'+mat+'.npz')
                save_npz(path,obj,compress=True)
                paths.append(path.name)
                stats['triangles']+=len(obj['faces'])
            tiles.append(dict(tile=tile,meshes=paths))
    save_features(HERE/'empreintes.geojson',features)
    meta=dict(remove_building_ids=sorted(set(frame.old_id.tolist())),
              add_building_ids=sorted(frame.building_id.tolist()),
              tiles=tiles,triangles=stats['triangles'],proof=dict(Counter(frame.proof)),
              description='Couche optionnelle LOD1 pour emprises 2018 de moins de 30 cm de hauteur apparente. Activer les retraits avec les ajouts.')
    atomic_json(HERE/'remplacement.json',meta)
    print(meta,flush=True)

if __name__=='__main__':build()

