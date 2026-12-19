"""Publier une carte locale de contrôle du bâti, sans dépendance réseau."""
import os,base64,gzip,json
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['NUMEXPR_NUM_THREADS']='1'
from pathlib import Path
import numpy as np
import pyogrio
import shapely as sh
from citydata import CACHE,DATA,ROOT,atomic_bytes
from comparer import DEST,OUT

CENTER=np.array((843000.,6519000.))
def rings(poly):
    loops=[]
    for part in sh.get_parts(poly):
        if part.geom_type!='Polygon':continue
        for ring in [part.exterior,*part.interiors]:
            a=np.asarray(ring.coords)[:-1,:2]
            if len(a)>2:loops.append(np.rint((a-CENTER)*10).astype(np.int32).ravel().tolist())
    return loops

def build():
    mask=json.loads((OUT/'to-lyon'/'remplacement.json').read_bytes())['remove_building_ids']
    patch=json.loads((OUT/'reprises'/'remplacement.json').read_bytes())['remove_building_ids']
    old=pyogrio.read_dataframe(CACHE/'empreintes.gpkg',layer='batiments',
              columns=['building_id','gml_id','address','z_min','z_max','insee','levels','year','area_m2'])
    additions=pyogrio.read_dataframe(DEST,layer='ajouts',columns=['building_id','cleabs','usage_1','level_ign','confirmation','z_min','height','area_m2'])
    records=[]
    def append(geo,kind,bid,ref,label,year,levels,base,top,area):
        pts=rings(geo)
        if not pts:raise ValueError(ref)
        records.append([kind,int(bid),ref,str(label or '')[:128],int(year),int(levels),round(float(base),2),round(float(top),2),round(float(area),1),pts])
    old.geometry=sh.simplify(old.geometry.to_numpy(),.09,preserve_topology=True)
    for item in old.itertuples():
        kind=1 if item.insee in ('69382','69383','69387') and item.gml_id not in ('69383BV80','69383DE8') else 0
        if item.building_id in mask:kind=4
        if item.building_id in patch:kind=6
        append(item.geometry,kind,item.building_id,item.gml_id,item.address,item.year,item.levels,item.z_min,item.z_max,item.area_m2)
    for item in additions.itertuples():
        append(item.geometry,2,item.building_id,item.cleabs,item.usage_1,item.confirmation,item.level_ign,item.z_min,item.z_min+item.height,item.area_m2)
    for obj in json.loads((OUT/'to-lyon'/'empreintes.geojson').read_bytes())['features']:
        p=obj['properties']
        geo=sh.geometry.shape(obj['geometry'])
        append(geo,3,p['building_id'],p['cleabs'],p['name'],2023,44 if p['name']=='To-Lyon' else 0,p['z_min'],p['z_max'],geo.area)
    for obj in json.loads((OUT/'reprises'/'empreintes.geojson').read_bytes())['features']:
        p=obj['properties']
        geo=sh.geometry.shape(obj['geometry'])
        append(geo,5,p['building_id'],p['cleabs'],p['address'],p['confirmation'],p['levels'],p['z_min'],p['z_max'],geo.area)
    water=[]
    path=ROOT/'Donnees'/'eaux'/'bdtopo.geojson.gz'
    if path.exists():
        layer=json.loads(gzip.decompress(path.read_bytes()))
        features=layer['features'] if isinstance(layer,dict) else layer
        for f in features:
            g=sh.geometry.shape(f['geometry'])
            if g.area>500:water.append(rings(g.simplify(1.0)))
    lines=[rings(sh.geometry.shape(f['geometry']).simplify(2.5)) for f in json.loads((DATA/'index.json').read_bytes())['features']]
    payload=json.dumps(dict(rows=records,water=water,lines=lines),ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    source=Path(__file__).with_name('plan.html').read_text('utf-8-sig')
    body=base64.b64encode(gzip.compress(payload,compresslevel=3,mtime=0)).decode('ascii')
    html=source.replace('__BATI__',body)
    out=CACHE/'Plan-Lyon.html'
    atomic_bytes(out,html.encode('utf-8'))
    print(out,len(records),len(water),len(html),flush=True)

if __name__=='__main__':build()

