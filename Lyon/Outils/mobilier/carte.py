"""Produit une carte de contrôle hors ligne en Lambert-93. Aucun fond web."""
import json
from pathlib import Path
import numpy as np
import shapely as sh
from sources import R,T,C,save
O=np.array([842000.,6519000.])
V=R/'Cache'/'voirie'
bounds=sh.box(842590.,6518940.,843275.,6519340.)
def read(path):return json.loads(Path(path).read_bytes())
def shape_xy(points):return np.round(np.array(points)[:,:2]-O,3).tolist()
def layer(path):
    polygons=[]
    for f in read(path)['features']:
        obj=sh.geometry.shape(f['geometry'])
        obj=sh.simplify(sh.intersection(obj,bounds),.042)
        for poly in sh.get_parts(obj):
            if poly.is_empty or poly.geom_type!='Polygon':continue
            polygons.append([shape_xy(ring.coords)for ring in [poly.exterior,*poly.interiors]])
    return polygons
def pavement(path):
    with np.load(path,allow_pickle=False) as data:
        faces=sh.polygons(data['vertices'][data['faces']][:,:,:2])
    selected=sh.intersects(faces,bounds)&(sh.area(faces)>.0001)
    p=sh.union_all(faces[selected],grid_size=.003)
    p=sh.simplify(sh.intersection(p,bounds),.025)
    return [[shape_xy(ring.coords)for ring in [poly.exterior,*poly.interiors]]
            for poly in sh.get_parts(p)if poly.geom_type=='Polygon' and poly.area>.003]
def make():
    records=read(C/'implantation.json')['items']
    lamps=read(C/'phases.json')
    lines={p['id']:p for p in lamps['supports']}
    entries=[]
    for k,item in records.items():
        name=item['type']
        group='securite' if name in ['feu','feu vélo','luminaire mixte']else(
              'signes' if name in ['signal','direction','caméra de circulation','affichage urbain']else(
              'lumiere'if name in ['luminaire','couronne','mât de rive']else(
              'cycles'if name in ['borne vélo','arceau','vélo privé','vélo partagé','totem de station']else(
              'lieux'if name in ['manège','caisse de manège','abribus']else 'rue'))))
        x,y=np.round([item['E']-O[0],item['N']-O[1]],4)
        entries.append(dict(key=k,group=group,lamp=lines.get(k),x=x,y=y,**item))
    paths={'eau':R/'Donnees'/'voirie'/'fpcplandeau.geojson','pont':R/'Cache'/'pont'/'masque.geojson'}
    for key in ['chaussees','trottoirs','ouvertures']:paths[key]=V/(key+'.geojson')
    strips={k:layer(path)for k,path in paths.items()if path.exists()}
    bridge=R/'Cache'/'pont'/'meshes'
    paint={'peinture':V/'meshes'/'marquages.npz','ocre':V/'meshes'/'piste-ocre.npz',
           'tablier':bridge/'guillotiere_asphalt_road.npz','peinture_pont':bridge/'guillotiere_paint_decal.npz'}
    strips.update({k:pavement(path)for k,path in paint.items()if path.exists()})
    route=shape_xy(read(V/'route.json')) if (V/'route.json').exists()else []
    data=dict(features=entries,shapes=strips,route=route,phases=lamps['groups'])
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    html=(T/'carte.html').read_text('utf-8-sig').replace('__DONNEES__',payload)
    save(C/'implantation.html',html.encode('utf-8'))
    print(C/'implantation.html',len(entries),'repères',len(html),'caractères')
if __name__=='__main__':make()
