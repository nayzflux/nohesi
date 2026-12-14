"""Rebuild additional public landmarks from individual Métropole CityGML models.

Run before landmark_scan.py. IDs 1000+ are distinct from the original catalogue
because the two-digit local object numbers repeat across arrondissements.
"""
import argparse
import base64
import math
import json
import re
import zlib

from facade_common import local, CITYGML, ROOT
import numpy as np
import shapely as sh
from landmark_scan import footprint, WORK
from landmark_address import groups

SITES = {1003: ('2EME', '03_BASILIQUE_AINAY'),
         1018: ('6EME', '18_GARE_BROTTEAUX'),
         1061: ('7EME', '61_HALLE_TONY_GARNIER'),
         1030: ('2EME', '30_HOTEL_DES_POSTES'),
         1068: ('7EME', '68_UNIVERSITE_LYON2'),
         1017: ('7EME', '17_GARAGE_CITROEN'),
         1310: ('2EME', '310_UNIVERSITE_CATHOLIQUE_LYON2'),
         1054: ('2EME','54_EGLISE_STEBLANDINE'),
         1304: ('4EME','304_EGLISE_STE_ELISABETH_LYON4'),
         1305: ('7EME','305_EGLISE_ST_ANTOINE'),
         1029: ('8EME','29_INSTITUT_LUMIERE'),
         1298: ('8EME','298_EGLISE_NOTRE_DAME_DE_ST_ALBAN_LYON8'),
         1307: ('9EME','307_CHAPELLE_NOTRE_DAME_LYON9'),
         1236: ('8EME','236_MOSQUEE_LYON_8'),
         1278: ('5EME','278_LYCEE_STJUST'),
         1041: ('8EME','41_MANUFACTURE_TABACS'),
         1036: ('7EME','36_MAIRIE_7'),
         1088: ('7EME','88_PALAIS_SPORTS'),
         1047: ('2EME','47_PATINOIRE'),
         1008: ('3EME','08_BOURSE_TRAVAIL')}


def triangulate(rings):
    # A CityGML polygon can have holes and interior angles above 180°.
    # Work in the dominant plane, then reuse the original 3D vertices.
    points=np.vstack(rings)
    if len(points)<3:return
    axis=np.linalg.svd(points-points.mean(0),full_matrices=False)[2][:2].T
    local=[(r-points[0])@axis for r in rings]
    shape=sh.Polygon(local[0],local[1:])
    if shape.area<.0005:return
    if not shape.is_valid:
        shape=shape.buffer(0)
    tri=sh.constrained_delaunay_triangles(shape)
    for part in sh.get_parts(tri):
        coords=np.asarray(part.exterior.coords)[:3]
        original=np.vstack(local)
        ids=np.argmin(np.sum((coords[:,None]-original)**2,axis=2),axis=1)
        corners=points[ids].copy()
        inserted=np.linalg.norm(original[ids]-coords,axis=1)>.0005
        corners[inserted]=points[0]+coords[inserted]@axis.T
        if sh.is_ccw(sh.LinearRing(coords))!=sh.is_ccw(sh.LinearRing(local[0])):
            corners=corners[::-1]
        yield corners


def mesh(path,building=None):
    data=path.read_bytes()
    if building:
        # Some churches exist only in the BATI archive. Keep the whole
        # record, including garden annexes whose OSM counterparts are replaced.
        token=b'<bldg:Building gml:id="'+building.encode('ascii')+b'"'
        if data.count(token)!=1:raise ValueError(f'CityGML identifier {building} missing or duplicated')
        start=data.index(token)
        data=data[start:data.index(b'</bldg:Building>',start)]
    polys = re.findall(rb'<gml:Polygon\b[^>]*>(.*?)</gml:Polygon>',data,re.S)
    points = []
    for polygon in polys:
        rings=[]
        for ring in re.findall(rb'<gml:posList[^>]*>(.*?)</gml:posList>',polygon,re.S):
            r=np.fromstring(ring,sep=' ').reshape(-1,3)
            if np.allclose(r[0],r[-1],rtol=0,atol=.001):
                r=r[:-1]
            if len(r)>=3:rings.append(r)
        if not rings:continue
        r=rings[0]
        if len(r)>4 or len(rings)>1:
            points.extend(triangulate(rings))
            continue
        if len(r) == 4:
            # Shortest valid diagonal for planar or slightly folded rectangles.
            a,b,c,d = r
            u = np.cross(b-a,c-a)
            v = np.cross(c-a,d-a)
            if u@v < 0 or ((a-c)@(a-c) > (d-b)@(d-b) and
                           np.cross(c-b,d-b)@np.cross(d-b,a-b) > 0):
                r = np.roll(r,1,axis=0)
            points.append(r[[0,2,3]])
        if len(r) >= 3:
            points.append(r[:3])
    a = np.vstack(points)
    x,z = local(a[:,0],a[:,1])
    vertices,idx = np.unique(np.rint(np.stack([x,a[:,2],z],axis=1)*10).astype(int),
                             axis=0,return_inverse=True)
    faces = idx.reshape(-1,3)
    x0,x1,x2 = vertices[faces].transpose(1,0,2)
    keep = np.any(np.cross(x1-x0,x2-x0),axis=1)
    faces = faces[keep]
    distinct = np.unique(np.sort(faces,axis=1),axis=0,return_index=True)[1]
    faces = faces[np.sort(distinct)]
    print(path.name,len(faces),vertices.min(0)/10,vertices.max(0)/10)
    return vertices.ravel().tolist(),faces.ravel().tolist()


def spatial_index(filename):
    js=(ROOT/'src/map'/filename).read_text(encoding="utf-8")
    return json.loads(js.split('export default ')[1].strip().rstrip(';'))


def tile(index,key):
    return json.loads(zlib.decompress(base64.b64decode(index[str(key)]))) if str(key) in index else []


def nearby(area,margin):
    a,b,c,d=area.bounds
    for i in range(math.floor((a-margin)/240),math.floor((c+margin)/240)+1):
        for j in range(math.floor((b-margin)/240),math.floor((d+margin)/240)+1):
            yield i*1000+j


def register(items):
    # Match the actual bundled CityGML block, not a circle about its centre.
    # Some buildings are packaged with unrelated annexes. Keep these connected
    # components in full, even if they are only a short distance from the site.
    gml=spatial_index('models.js')
    osm=spatial_index('tiles.js')
    municipal=spatial_index('municipal.js')
    replaced,duplicates,blocks,fallback={},{},{},{}
    for ident,p,faces in items:
        v=np.asarray(p).reshape(-1,3)/10
        f=np.asarray(faces).reshape(-1,3)
        area=footprint(v,f)
        for key in nearby(area,180):
            rows=tile(osm,key)
            city=tile(gml,key)
            first=len(city)
            extension=tile(municipal,key)
            owned=set()
            if extension:
                version,first,owners,meshes=extension
                if version!=1 or first!=len(city):raise ValueError(f'Stale municipal packet {key}')
                owned.update(i for i,_ in owners)
                city.extend(meshes)
            for i,(bridge,xyz,indices) in enumerate(city):
                if bridge:continue
                q=np.asarray(xyz).reshape(-1,3)/10
                if not area.intersects(sh.box(*q.min(0)[[0,2]],*q.max(0)[[0,2]])):continue
                idx=np.asarray(indices).reshape(-1,3)
                block=footprint(q,idx)
                common=area.intersection(block).area
                if common<1.:continue
                region=area.buffer(1.)
                parts=[x for x in sh.get_parts(block) if x.area>1 and not x.intersects(region)]
                owners=[]
                if i>=first and common>area.area*.6:
                    for j in sorted(owned):
                        shell=[np.asarray(r).reshape(-1,2)/10 for r in rows[3][j][3]]
                        part=sh.Polygon(shell[0],shell[1:]).buffer(0)
                        if block.intersection(part).area<.8*part.area:continue
                        owners.append(j)
                        # The annex can share a single connected roof with
                        # the church but have a separate cadastral outline.
                        if part.intersection(area).area<.02*part.area and not parts:
                            parts.append(part.buffer(1.))
                retained=sh.union_all(parts).buffer(.2)
                outside=block.difference(retained).area
                if common<outside*.87:
                    if common>min(area.area,block.area)*.12:
                        raise ValueError(f'Partial overlap at {key}/{i}: {common} m² of {block.area}')
                    continue
                replaced.setdefault(key,[]).append(i)
                if owners:fallback.setdefault(key,[]).extend(owners)
                if parts:
                    bounds=retained
                    used=sh.contains_xy(bounds,q[:,0],q[:,2])
                    chosen=idx[np.all(used[idx],axis=1)]
                    if footprint(q,chosen).area<.9*block.intersection(bounds).area:
                        raise ValueError(f'Incomplete municipal annex {key}/{i}')
                    remap,renumber=np.unique(chosen,return_inverse=True)
                    faces.extend((renumber.ravel()+len(p)//3).tolist())
                    p.extend(np.rint(q[remap]*10).astype(int).ravel().tolist())
                    print(ident,'retained annexes',round(bounds.area,1),len(chosen))
            for i,(height,_,_,rings,*_) in enumerate(rows[3] if rows else []):
                if i in owned:continue
                shell=[np.asarray(r).reshape(-1,2)/10 for r in rings]
                block=sh.Polygon(shell[0],shell[1:]).buffer(0)
                common=area.intersection(block).area
                if common<1.:continue
                if common>block.area*.9:
                    duplicates.setdefault(key,[]).append(i)
                # A low OSM apron or stone step may wrap the base of a
                # portico. Preserve it when it extends beyond the facade.
                elif height>4 and common>block.area*.2 and common>8:
                    raise ValueError(f'Partial OSM overlap at {key}/{i}')
                else:print('Small overlap',key,i,round(common,2),round(block.area,2))
        # Register every occupied tile so the ends of long halls are solid
        # even where their centre is outside the normal search radius.
        v=np.asarray(p).reshape(-1,3)/10
        area=footprint(v,np.asarray(faces).reshape(-1,3))
        for shape in sh.get_parts(area):
            if shape.area<1:continue
            mask=sh.contains_xy(shape.buffer(.15),v[:,0],v[:,2])
            low,high=v[mask,1].min(),v[mask,1].max()
            shape=shape.simplify(.075)
            rings=[np.rint(np.asarray(r.coords)[:-1]*10).astype(int).ravel().tolist()
                   for r in [shape.exterior,*shape.interiors]]
            for key in nearby(shape,0):
                blocks.setdefault(key,[]).append([rings,round(low-.45,2),round(high,1)])
    print('Replaced city blocks',replaced,'OSM',duplicates,'fallback only',fallback)
    return dict(replacedCity=replaced,replacedOSM=duplicates,municipalFallback=fallback,landmarkBlocks=blocks)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',action='store_true',help='write to working folder for offline inspection')
    stage=parser.parse_args().stage
    items = [(i,*mesh(CITYGML/f'LYON_{area}_2018'/f'{name}.gml'))
             for i,(area,name) in SITES.items()]
    # Notre-Dame du Bon Secours, OSM way 62334855, Montchat.
    items.append((1413,*mesh(CITYGML/'LYON_3EME_2018/LYON_3EME_BATI_2018.gml','69383CS29')))
    items.extend(groups(spatial_index('models.js'),tile))
    tables=register(items)
    data = json.dumps(items,separators=(',',':')).encode()
    encoded = base64.b64encode(zlib.compress(data,9)).decode()
    source = '// Métropole de Lyon, CityGML 2018. See public/licences/lyon.txt\n'
    source += 'export default "'+encoded+'"\n'
    for name,value in tables.items():
        source+='export const '+name+'='+json.dumps(value,separators=(',',':'))+'\n'
    target=WORK if stage else ROOT/'src/map'
    target.mkdir(exist_ok=True,parents=True)
    (target/'landmark-extra.js').write_text(source,encoding='utf-8',newline='\n')


if __name__ == '__main__':
    main()
