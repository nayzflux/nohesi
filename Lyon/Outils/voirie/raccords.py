"""Coupes aux limites des raccords entre voiries détaillée et environnante."""
from altitudes import *
def publier_coupes(terrain):
    a=terrain.route
    lignes=sh.line_merge(a.boundary.intersection(sh.union_all(contour_domaine()).boundary.buffer(.015)))
    coupes=[]
    with rasterio.open(ROOT/'Cache/releves/sol_naturel.tif') as ds:
        for i in [0,-1]:
            x0,y=TUNNEL_OUEST[i];x1,_=TUNNEL_EST[i]
            p=sh.get_coordinates(LineString([(x0,y),(x1,y)]).segmentize(.5))
            v=np.clip(p[:,0],x0+2,x1-2)
            z=np.array([a[0] for a in ds.sample(np.c_[v,p[:,1]]+O)])
            coupes.append(('tremie',np.c_[p,z]))
    # Numérotation historique conservée pour toutes les coutures antérieures
    # aux quatre nouvelles sorties. L'ordre des lignes de GEOS n'est pas garanti.
    cibles=np.array([(-648,323),(-564,329),(-512,310),(-458,290),(-451,216),
          (-385,192),(-367,22),(-339,0),(-332,246),(-214,300),(-204,166),
          (-188,300),(-182,300),(-13,90),(-7,-44),(77,210),(74,16),(94,107),
          (106,178),(210,-69),(218,-73),(242,57),(249,56),(272,-75),(292,-85),
          (296,-11),(421,-144),(427,-72),(484,-98),(501,-181),(559,-208),
          (564,-135),(637,-169),(643,-247),(648,-222),(648,-192)])
    pts=[Point(p) for p in cibles]
    branche=[g for _,g in traversants()]
    rayon=sh.union_all(branche).buffer(.10)
    retenues=[l for l in components(lignes) if l.length>=1. and not rayon.covers(l)]
    for pt in pts:
        l=min(retenues,key=pt.distance)
        if pt.distance(l)>3.:raise RuntimeError('Couture non retrouvée '+str(pt))
        retenues.remove(l)
        if l.length<1.:continue
        p=sh.get_coordinates(l.simplify(.02).segmentize(.50))
        z=terrain.road(p)
        k='pont' if l.distance(PONT_POLY.boundary)<.1 else 'sol'
        if k=='sol' and voie_tram().distance(l)<.1:k='tram'
        coupes.append((k,np.c_[p,z]))
    if retenues:raise ValueError('Nouvelles coutures non identifiées')
    bord=sh.line_merge(a.boundary.intersection(a.union(terrain.trottoir).boundary))
    for geo in branche:
        coupe=max(components(bord.intersection(geo.buffer(.12))),key=lambda l:l.length)
        p=sh.get_coordinates(coupe.simplify(.02).segmentize(.5))
        coupes.append(('sol',np.c_[p,terrain.road(p)]))
    j={'type':'FeatureCollection','crs':{'type':'name','properties':{'name':'urn:ogc:def:crs:EPSG::2154'}},'features':[]}
    for i,(k,p) in enumerate(coupes):
        prop={'niveau':k,'id':i,'largeur_m':round(LineString(p[:,:2]).length,3)}
        if i==7:prop['usage']='pieton'
        if i>=38:prop['pvo']=traversants()[i-38][0]
        j['features'].append({'type':'Feature','properties':prop,'geometry':{'type':'LineString','coordinates':(p+[*O,0]).round(4).tolist()}})
    save(CACHE/'raccords.geojson',json.dumps(j,separators=(',',':')).encode())
    print('Coupes',len(coupes))
if __name__=='__main__':publier_coupes(Altitudes(wc('chaussees'),wc('trottoirs')))

