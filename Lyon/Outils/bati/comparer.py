"""Croiser les emprises CityGML, BD TOPO et PCI. Aucun effacement implicite de 2018."""
from collections import Counter
import gzip, json, os, re, time
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['NUMEXPR_NUM_THREADS']='1'
import geopandas as gp
import numpy as np
import pandas as pd
import pyogrio
from pyproj import Transformer
import shapely as sh
from citydata import ROOT,CACHE,DATA,atomic_json
from cadastre import PATH as PCI
from ign import IGN

OUT=CACHE/'actualisations'
DEST=OUT/'comparaison.gpkg'
TEMP=OUT/'comparaison.tmp.gpkg'
TO_LYON={'BATIMENT0000002275866178':1275866178,'BATIMENT0000002480415906':1480415906,
         'BATIMENT0000002480415915':1480415915,'BATIMENT0000002480415916':1480415916}

def write(frame,layer,append=False):
    if frame.empty:return
    pyogrio.write_dataframe(frame,TEMP,driver='GPKG',layer=layer,append=append,promote_to_multi=True,
                            layer_options={'SPATIAL_INDEX':'YES'})

def normalize(geo):
    geo=sh.force_2d(geo)
    bad=~sh.is_valid(geo)
    if bad.any():geo[bad]=sh.buffer(geo[bad],0)
    return geo

def cadastre(need):
    # Le PCI départemental est sérialisé à raison d'une entité GeoJSON par ligne.
    # Retenir seulement les parties proches d'une absence potentielle du LOD2.
    t=Transformer.from_crs(4326,2154,always_xy=True)
    tree=sh.STRtree(need)
    geos=[]
    dates=[]
    def consume(lines):
        geo=sh.from_geojson(lines)
        geo=normalize(sh.transform(geo,t.transform,interleaved=False))
        keep=tree.query(geo,predicate='intersects')[0]
        if len(keep):
            idx=np.unique(keep)
            geos.append(geo[idx])
            dates.extend(int((json.loads(lines[i])['properties'].get('created') or '0000')[:4]) for i in idx)
    batch=[]
    with gzip.open(PCI,'rb') as f:
        for line in f:
            if b'"type":"Feature"' not in line or b'"properties":{"type":"01"' not in line:continue
            batch.append(line.strip().rstrip(b','))
            if len(batch)>=8000:
                consume(batch)
                batch=[]
    if batch:consume(batch)
    if not geos:return np.zeros(len(need)),np.zeros(len(need),np.int32)
    footprints=np.concatenate(geos)
    a,b=tree.query(footprints,predicate='intersects')
    overlap=sh.area(sh.intersection(need[b],footprints[a],grid_size=.005))
    cover=np.minimum(1,np.bincount(b,weights=overlap,minlength=len(need))/np.maximum(.001,sh.area(need)))
    year=np.zeros(len(need),np.int32)
    big=overlap>np.minimum(10,sh.area(need[b])*.2)
    np.maximum.at(year,b[big],np.asarray(dates,np.int32)[a[big]])
    return np.round(cover,4),year

def roads(geo):
    base=ROOT/'Cache'/'reseau'
    d=json.loads(gzip.decompress((base/'troncons.json.gz').read_bytes()))
    with np.load(base/'axe.npz',allow_pickle=False) as data:
        xy,bounds=data['xy'],data['bounds']
    if len(bounds)!=len(d)+1 or bounds[-1]!=len(xy):raise ValueError('Index de voirie incompatible')
    lines=sh.linestrings(xy,indices=np.repeat(np.arange(len(d)),np.diff(bounds)))
    active=np.array([v['position_par_rapport_au_sol']=='0' and v['etat_de_l_objet']=='En service' and not v['fictif'] for v in d])
    widths=np.array([max(float(v.get('largeur_de_chaussee') or 3.8)*.5,1.4) for v in d])[active]
    lines=lines[active]
    a,b=sh.STRtree(lines).query(geo,predicate='dwithin',distance=float(widths.max()+.5))
    delta=sh.distance(geo[a],lines[b])-widths[b]
    margin=np.full(len(geo),99.0)
    np.minimum.at(margin,a,delta)
    return np.round(margin,2)

def visible_year(o,key):
    text=str(o.get(key) or '')[:4]
    return int(text) if text.isdigit() else 0

def scan_pages():
    areas=[sh.geometry.shape(p['geometry']) for p in json.loads((DATA/'index.json').read_bytes())['features']]
    zone=sh.union_all(areas,grid_size=.02)
    sh.prepare(zone)
    old=pyogrio.read_dataframe(CACHE/'empreintes.gpkg',layer='batiments',
                               columns=['building_id','gml_id','z_min','z_max','address'])
    oldgeo=old.geometry.to_numpy()
    tree=sh.STRtree(oldgeo)
    oldareas=sh.area(oldgeo)
    oldsum=np.zeros(len(old))
    oldids=old.building_id.to_numpy()
    seen=set()
    used_ids={}
    selected=[]
    modern=[]
    classes=Counter()
    recipes=json.loads((IGN/'index.json').read_bytes())
    first=True
    count=0
    start=time.monotonic()
    for no,rec in enumerate(recipes,1):
        content=json.loads(gzip.decompress((IGN/rec['file']).read_bytes()))
        features=[]
        for f in content['features']:
            key=f['properties']['cleabs']
            if key in seen:continue
            seen.add(key)
            features.append(f)
        if not features:continue
        geometry=sh.from_geojson([json.dumps(p['geometry'],separators=(',',':')) for p in features])
        geom=normalize(geometry)
        mask=sh.intersects(zone,sh.point_on_surface(geom))&(sh.area(geom)>.1)
        if not mask.any():continue
        features=[features[i] for i in np.flatnonzero(mask)]
        geom=geom[mask]
        area=sh.area(geom)
        # Intersections exactes, avec une précision d'un demi-centimètre pour neutraliser les artefacts.
        i,j=tree.query(geom,predicate='intersects')
        overlap=sh.area(sh.intersection(geom[i],oldgeo[j],grid_size=.005))
        np.add.at(oldsum,j,overlap)
        matched=np.bincount(i,weights=overlap,minlength=len(geom))
        best=np.zeros(len(geom),np.int64)
        if len(i):
            order=np.argsort(overlap)
            best[i[order]]=oldids[j[order]]
        best[matched<.01]=0
        ratio=np.clip(matched/area,0,1)
        rows=[]
        for k,f in enumerate(features):
            p=f['properties']
            key=p['cleabs']
            bid=1000000000+int(re.search(r'\d+$',key)[0])%1000000000
            if bid in used_ids:raise ValueError(f'Collision d’identifiant {key} {used_ids[bid]}')
            used_ids[bid]=key
            height=float(p.get('hauteur') or 0)
            zmin=float(p.get('altitude_minimale_sol') or 0)
            quality=float(p.get('precision_altimetrique') or 9999)
            planar=float(p.get('precision_planimetrique') or 9999)
            year=visible_year(p,'date_de_confirmation')
            appear=visible_year(p,'date_d_apparition')
            created=visible_year(p,'date_creation')
            if key in TO_LYON:status='to_lyon'
            elif p.get('etat_de_l_objet')!='En service':status='hors_service'
            elif ratio[k]>.80:status='couvert'
            elif matched[k]>.02:status='partiel'
            elif p.get('construction_legere') or area[k]<30:status='petit_ou_leger'
            elif not (2.5<=height<=125 and 130<zmin<740 and quality<=2.5 and planar<=3.5):status='mesures_insuffisantes'
            else:status='a_verifier'
            record=dict(building_id=bid,cleabs=key,nature=p.get('nature') or '',usage_1=p.get('usage_1') or '',
                        etat=p.get('etat_de_l_objet') or '',nature_z=p.get('methode_d_acquisition_altimetrique') or '',
                        nature_xy=p.get('methode_d_acquisition_planimetrique') or '',level_ign=int(p.get('nombre_d_etages') or 0),
                        z_min=zmin,z_gutter=float(p.get('altitude_minimale_toit') or 0),
                        z_roof=float(p.get('altitude_maximale_toit') or 0),height=height,
                        precision_z=quality,precision_xy=planar,apparent=appear,confirmation=year,creation=created,
                        area_m2=round(float(area[k]),3),overlap_2018_m2=round(float(matched[k]),4),
                        cover_2018=round(float(ratio[k]),5),matched_2018=int(best[k]),status=status)
            rows.append(record)
            classes[status]+=1
        frame=gp.GeoDataFrame(rows,geometry=geom,crs=2154)
        write(frame,'ign_actuel',append=not first)
        first=False
        selected.append(frame.loc[frame.status=='a_verifier'].copy())
        if (frame.status=='to_lyon').any():modern.append(frame.loc[frame.status=='to_lyon'].copy())
        count+=len(frame)
        if no%12==0:print(no,len(recipes),count,classes['a_verifier'],round(time.monotonic()-start,1),'s',flush=True)
    old['cover_ign']=np.minimum(1,oldsum/np.maximum(oldareas,.01))
    missing=old[(old.cover_ign<.05)&(oldareas>=30)].copy()
    write(missing,'absences_ign_a_verifier')
    if not modern:raise ValueError('Secteur de To-Lyon absent')
    operation=gp.GeoDataFrame(pd.concat(modern,ignore_index=True),crs=2154)
    if set(operation.cleabs)!=set(TO_LYON):raise ValueError('Emprises complémentaires de To-Lyon incomplètes')
    write(operation,'operation_to_lyon')
    return gp.GeoDataFrame(pd.concat(selected,ignore_index=True),crs=2154),dict(
        ign_deduplicated_in_metropole=count,ignored_or_outside=len(seen)-count,classes=dict(classes),old_unconfirmed=len(missing))

def adjudicate(df,report):
    geo=df.geometry.to_numpy()
    print('Contrôle PCI',len(df),flush=True)
    df['cover_pci'],df['pci_creation']=cadastre(geo)
    print('Contrôle axes',flush=True)
    df['street_margin_m']=roads(geo)
    direct=(df.nature_z.isin(['Photogrammétrie','Corrélation']))&(df.precision_z<=1.5)
    reported=((df.confirmation>=2019)|(df.apparent>=2019))
    cadastral=(df.cover_pci>.80)&((df.pci_creation>=2019)|(df.creation>=2019))
    confidence=((direct&reported)|(direct&cadastral))
    ok=confidence&(df.street_margin_m>=.25)&(df.overlap_2018_m2==0)
    # Deux bâtiments actuels superposés ne peuvent pas être extrudés indépendamment.
    a,b=sh.STRtree(geo).query(geo,predicate='intersects')
    idx=a<b
    a,b=a[idx],b[idx]
    significant=sh.area(sh.intersection(geo[a],geo[b],grid_size=.005))>.15
    conflict=np.zeros(len(df),bool)
    conflict[a[significant]]=True
    conflict[b[significant]]=True
    df['overlaps_peer']=conflict
    df['selection']=np.select(
        [~confidence,df.street_margin_m<.25,df.overlap_2018_m2>0,conflict,reported],
        ['indices_insuffisants','voirie_proche','contact_2018','autre_bati','releve_recent'],default='cadastre_recent')
    write(df,'comparaison_absences')
    final=df[ok&~conflict].copy()
    write(final,'ajouts')
    report['selection']=dict(Counter(df.selection))
    report['additions']=len(final)
    report['area_added_m2']=round(float(final.area_m2.sum()),1)
    report['largest']=final.nlargest(10,'area_m2').cleabs.tolist()
    report['part_dieu']=int(final.intersects(sh.box(843700,6518950,845000,6520250)).sum())
    report['confluence']=int(final.intersects(sh.box(840500,6515250,842350,6517650)).sum())
    print(report,flush=True)

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    df,report=scan_pages()
    adjudicate(df,report)
    for layer,count in [('ign_actuel',report['ign_deduplicated_in_metropole']),('ajouts',report['additions']),('operation_to_lyon',4)]:
        info=pyogrio.read_info(TEMP,layer=layer)
        if info['features']!=count or info['crs']!='EPSG:2154':raise ValueError('Couche GeoPackage incorrecte '+layer)
    TEMP.replace(DEST)
    atomic_json(OUT/'bilan.json',report)

if __name__=='__main__':main()

