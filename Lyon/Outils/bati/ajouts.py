"""Volumes extérieurs LOD1 des absences géométriques les mieux corroborées."""
from collections import Counter
import os,zlib
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['NUMEXPR_NUM_THREADS']='1'
import numpy as np
import pyogrio
import rasterio
import shapely as sh
from citydata import atomic_json
from comparer import DEST,OUT
from enveloppe import Builder
from export import ROOF,roof_rgb
from prepare import save_features,feature,save_npz
from shell import MODERN,FLAT

def build():
    rows=pyogrio.read_dataframe(DEST,layer='ajouts')
    if not rows.building_id.is_unique:raise ValueError('Identifiants dupliqués')
    points=rows.geometry.centroid
    rows['tile']=[f'E{int(x//250)*250}_N{int(y//250)*250}' for x,y in zip(points.x,points.y)]
    mesh=OUT/'meshes'
    footprint=OUT/'empreintes'
    for folder in (mesh,footprint):folder.mkdir(parents=True,exist_ok=True)
    stats=Counter()
    records=[]
    with rasterio.open(ROOF) as ortho:
        for tile,df in rows.groupby('tile',sort=True):
            b=Builder()
            objects=[]
            recent=[]
            for row in df.itertuples():
                levels=row.level_ign if 1<=row.level_ign<=55 and 2.2<=row.height/row.level_ign<=5.2 else 0
                state=zlib.crc32(row.cleabs.encode('ascii'))
                wall=MODERN[state%len(MODERN)]
                roof=FLAT[(state>>8)%len(FLAT)]
                z0=row.z_min
                z1=round(z0+row.height,3)
                # Ces objets sont des volumes de contrôle au contour mesuré. Les versants
                # de toit ne sont pas inventés en l'absence de lignes de faîtage.
                b.begin(row.building_id,levels)
                shape=sh.set_precision(row.geometry,.001)
                b.extrusion(shape,z0,z1,'concrete',wall,('roof',roof))
                if max(row.pci_creation,row.confirmation,row.apparent,row.creation)>2023:
                    recent.append(row.building_id)
                props=dict(building_id=row.building_id,cleabs=row.cleabs,tile=tile,z_min=z0,z_max=z1,
                           levels=levels,area_m2=row.area_m2,usage=row.usage_1,precision_z=row.precision_z,
                           precision_xy=row.precision_xy,confirmation_year=row.confirmation,
                           pci_created=row.pci_creation,source=row.selection,lod='LOD1')
                objects.append(feature(props,shape))
            save_features(footprint/(tile+'.geojson'),objects)
            stats['buildings']+=len(df)
            stats['recent_without_ortho']+=len(recent)
            files=[]
            low=np.full(3,np.inf)
            high=-low
            for mat,part in b.arrays():
                if mat=='roof':
                    raw=part['color'].copy()
                    roof_rgb(part,ortho,Counter())
                    mask=np.isin(part['building_id'],recent)
                    unconfirmed=np.unique(part['faces'][mask])
                    part['color'][unconfirmed]=raw[unconfirmed]
                    part['color_source'][unconfirmed]=0
                    stats['roof_rgb_vertices']+=int((part['color_source']==1).sum())
                    stats['roof_origin_count']+=int(len(part['vertices']))
                if set(part['building_id'].tolist())!=set(df.building_id):raise ValueError('Maillage incomplet '+tile)
                file=mesh/(tile+'_'+mat+'.npz')
                save_npz(file,part,compress=True)
                files.append(file.name)
                stats['triangles']+=len(part['faces'])
                stats['vertices']+=len(part['vertices'])
                stats['bytes']+=file.stat().st_size
                low=np.minimum(low,part['vertices'].min(axis=0))
                high=np.maximum(high,part['vertices'].max(axis=0))
            records.append(dict(tile=tile,bounds_min=low.tolist(),bounds_max=high.tolist(),meshes=files))
    stats['tiles']=len(records)
    atomic_json(OUT/'index.json',dict(crs='EPSG:2154',unit='m',stats=stats,tiles=records,
                warnings='Compléments approximatifs LOD1 sans toit mesuré. Géométrie CityGML originale inchangée.'))
    print(dict(stats),flush=True)

if __name__=='__main__':build()

