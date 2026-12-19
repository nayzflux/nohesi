"""Compléments IGN réservés aux eaux permanentes confirmées par CoSIA 2023."""
from mesurer import (DATA,OUT,ROOT,RGE,DEM,BORDER,PILOT,regions,read,sha,fetch,save,points,sample_grid,
                     sh,ogr,np,rasterio)
from pathlib import Path
import gzip

COSIA=ROOT/'Donnees'/'terrain'/'cosia'
TERRAIN=ROOT/'Cache'/'terrain'/'index.json'
SUPPLEMENT=OUT/'complements.json'
SEEDS_IGN=OUT/'echantillons_ign.npz'

def bounds():
    terrain=read(TERRAIN)
    if not terrain['complete'] or terrain['communes']!=58:raise ValueError('Emprise régionale incomplète')
    return sh.union_all([sh.box(*tile['bbox'])for tile in terrain['tiles']])

def only_polygon(g):
    if g.geom_type=='Polygon':return [g] if not g.is_empty else []
    if g.geom_type in ('MultiPolygon','GeometryCollection'):return [p for child in g.geoms for p in only_polygon(child)]
    return []

def protected():
    data=np.load(PILOT/'meshes'/'water_decor.npz')
    geom=sh.coverage_union_all(sh.polygons(data['vertices'][data['faces'],:2]))
    if not geom.is_valid or geom.is_empty:raise ValueError('Surface pilote incohérente')
    return geom

def supplement():
    fetch('bdtopo',False)
    terrain=bounds()
    city=sh.union_all(sh.get_parts(sh.from_geojson(gzip.decompress(BORDER.read_bytes()))))
    fpc=sh.union_all([poly for _,poly in regions()])
    sh.prepare(fpc);sh.prepare(city)
    candidates=[]
    for f in read(DATA/'bdtopo.geojson.gz')['features']:
        p=f['properties']
        if (p['persistance']!='Permanent' or p['etat_de_l_objet']!='En service'
            or p['position_par_rapport_au_sol']!='0'):continue
        g=sh.force_2d(sh.geometry.shape(f['geometry']))
        for part in only_polygon(sh.make_valid(g)):
            if part.area<15 or not sh.intersects(city,part) or sh.dwithin(fpc,part,3.):continue
            for poly in only_polygon(part.intersection(terrain)):
                if poly.area>15:candidates.append((p,poly))
    print(len(candidates),'polygones permanents complémentaires à contrôler',flush=True)
    # Une composante d'eau CoSIA par carroyage IGN. Aucune écriture dans les GPKG partagés.
    records=[]
    for src in sorted(COSIA.glob('*.gpkg')):
        info,_,wkb,values=ogr.read(src,columns=['numero','classe'],where='numero=6')
        if info['crs']!='EPSG:2154' or any(n!='Surface eau' for n in values[1]):
            raise ValueError(f'Classe CoSIA inconnue {src.name}')
        records.extend(sh.from_wkb(wkb))
    if not records:raise ValueError('Couverture CoSIA complémentaire absente')
    records=np.array(records)
    index=sh.STRtree(records)
    samples=[];rows=[];excluded=[]
    for p,g in candidates:
        nearby=records[index.query(g)]
        overlap=sum(sh.area(sh.intersection(nearby,g))) if len(nearby) else 0.
        fraction=overlap/g.area
        if fraction<.4:
            excluded.append(dict(id=p['cleabs'],aire=g.area,cosia=float(fraction)))
            continue
        simple=g.simplify(.05,preserve_topology=True)
        xy=points(simple)
        samples.append(xy)
        rid=p['cleabs']
        piece=sum(1 for r in rows if r['gid']==rid)
        typ="cours d'eau" if p['nature'].startswith('Ecoulement') else "plan d'eau"
        rows.append(dict(gid=rid,piece=piece,id=f'{rid}-{piece}',type=typ,detail=p['nature'],aire=g.area,
                         points=sh.get_num_coordinates(g).item(),cosia=float(fraction),
                         aire_reduite=simple.area,wkb=sh.to_wkb(simple,hex=True)))
    save(SUPPLEMENT,rows)
    save(OUT/'complements_ecartes.json',excluded)
    offsets=np.cumsum([0]+[len(x) for x in samples])
    xy=np.concatenate(samples)
    with rasterio.Env(GDAL_CACHEMAX=90_000_000),rasterio.open(DEM)as ds,rasterio.open(RGE)as coarse:
        z=sample_grid(ds,xy,True)
        z_rge=sample_grid(coarse,xy,False)
    tmp=SEEDS_IGN.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,offsets=offsets,xy=xy,z=z,z_rge=z_rge)
    tmp.replace(SEEDS_IGN)
    print(len(rows),'surfaces IGN validées,',round(sum(v['aire'] for v in rows)),'m²,',len(xy),'échantillons')

if __name__=='__main__':supplement()
