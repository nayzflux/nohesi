"""Documenter les contours extérieurs et l'usage des mesures, sans ajouter de surface de jeu."""
from mesurer import np,sh,DATA,OUT,BORDER,read,save
from complements import bounds,only_polygon
from niveaux import sources,Modele
from scipy.spatial import cKDTree
import gzip

def audit():
    terrain=bounds()
    city=sh.union_all(sh.get_parts(sh.from_geojson(gzip.decompress(BORDER.read_bytes()))))
    sh.prepare(terrain)
    rows=[]
    horizontal={}
    edges=[]
    for row,g,xy,z,rge in sources():
        if row['type']=='piscine' or row['aire']<1:continue
        code=row['id']
        if code in ('163-0','169-0'):horizontal[code]=g.bounds
        for outside in only_polygon(g.difference(terrain)):
            if outside.area<.01:continue
            props=dict(id=code,source=row['source'],etat='hors terrain',aire_m2=round(outside.area,3))
            edges.append(dict(type='Feature',geometry=sh.geometry.mapping(outside),properties=props))
        bad=~np.isfinite(z)
        if not np.any(bad):continue
        pts=xy[bad]
        pts=pts[sh.contains_xy(terrain,*pts.T)]
        if len(pts)==0:continue
        model=Modele(row,xy,z,rge)
        distance=cKDTree(model.xy).query(pts,workers=1)[0]
        rows.append(dict(id=code,source=model.summary['source_z'],sondes_sans_mnt=len(pts),
                         distance_max_aux_sondes_du_modele_m=round(float(distance.max()),3)))
    gap=sh.box(horizontal['169-0'][2],6524000,horizontal['163-0'][0],6528000)
    ident='SURF_EAU0000000013196903'
    feature,=[f for f in read(DATA/'bdtopo.geojson.gz')['features']if f['properties']['cleabs']==ident]
    canal=sh.make_valid(sh.force_2d(sh.geometry.shape(feature['geometry']))).intersection(gap)
    if canal.area<=0 or canal.intersects(city):raise ValueError('Emprise IGN à réexaminer')
    miribel=dict(est=[gap.bounds[0],gap.bounds[2]],aire_m2=canal.area,distance_communes_m=canal.distance(city),
                 sur_terrain_m2=canal.intersection(terrain).area)
    for name,pieces in (('hors terrain',canal.difference(terrain)),('hors commune, à niveler',canal.intersection(terrain))):
        for part in only_polygon(pieces):
            props=dict(id=ident,source='IGN',etat=name,nom='Canal de Miribel',aire_m2=round(part.area,3))
            edges.append(dict(type='Feature',geometry=sh.geometry.mapping(part),properties=props))
    save(OUT/'limites.geojson',dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),
                                  features=edges))
    summary=dict(terrain_m2=terrain.area,territoire_hors_terrain_m2=city.difference(terrain).area,
                 miribel_hors_communes=miribel,fpc_hors_terrain_m2=round(sum(p['properties']['aire_m2']
                        for p in edges if p['properties']['source']=='FPC'),2),sondes_incompletes=rows)
    save(OUT/'limites.json',summary)
    print({k:v for k,v in summary.items()if k!='sondes_incompletes'})
    print('Composantes concernées par des sondes manquantes',len(rows),
          'et distance maximale aux mesures',max(r['distance_max_aux_sondes_du_modele_m']for r in rows))

if __name__=='__main__':audit()
