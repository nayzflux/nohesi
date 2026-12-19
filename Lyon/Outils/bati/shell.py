"""Surfaces extérieures du CityGML LOD2 de la Métropole, coordonnées ENH."""
import html, mmap, re, sys, zlib
from collections import Counter
import numpy as np
from pyproj import Transformer
import shapely as sh
from shapely.geometry import Polygon
from citydata import CACHE
sys.path.insert(0,str(CACHE/'deps'))
import mapbox_earcut as earcut

T=Transformer.from_crs(3946,2154,always_xy=True)
BLD=re.compile(rb'<bldg:Building gml:id="([^"]+)">')
ATTR=re.compile(rb'<gen:stringAttribute name="(\w+)">\s*<gen:value>([^<]+)')
SURFACE=re.compile(rb'<bldg:(Wall|Roof|Ground)Surface\b[^>]*>(.*?)</bldg:\1Surface>',re.S)
POLYGON=re.compile(rb'<gml:Polygon [^>]+>(.*?)</gml:Polygon>',re.S)
RINGS=re.compile(rb'<gml:posList>([^<]+)</gml:posList>')
ROYAL=np.array([[206,189,159],[226,201,170],[223,188,153],[219,208,184],[203,175,144],
                [213,184,158],[232,218,191],[196,174,144],[219,194,163],[227,209,187]],np.uint8)
MODERN=np.array([[187,183,173],[206,202,190],[220,214,199],[199,186,165],[203,196,186],
                [210,208,201],[202,189,179],[213,200,182],[192,190,186]],np.uint8)
TERRA=np.array([[159,98,73],[146,91,70],[172,110,89],[162,108,76],[155,96,70]],np.uint8)
FLAT=np.array([[143,138,130],[123,125,124],[160,156,147],[145,143,142],[116,113,110]],np.uint8)

def integer(attrs,*fields,minimum=1,maximum=100):
    vals=[int(attrs[k]) for k in fields if k in attrs and attrs[k].isdigit()]
    return max((n for n in vals if minimum<=n<=maximum),default=0)

def blocks(path):
    with path.open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        # L'export RhinoCity de Meyzieu n'encode pas le CRS. Son enveloppe CC46
        # correspond à l'emprise WFS 69282, contrôlée indépendamment au bilan.
        meyzieu=(path.name=='MEYZIEU_BATI_2018.gml' and b'<gml:lowerCorner>1853756.625000 5174614.000000' in data[:4096] and b'</CityModel>' in data[-256:])
        if not meyzieu and (b'EPSG:3946' not in data[:4096] or b'</core:CityModel>' not in data[-256:]):
            raise ValueError(f'CityGML incomplet ou projection inconnue {path}')
        last=data.find(b'<bldg:Building ')
        if last<0: raise ValueError(f'Aucun bâtiment {path}')
        count=0
        for match in BLD.finditer(data,last):
            end=data.find(b'</bldg:Building>',match.end())
            if end<match.end(): raise ValueError('Fin de bâtiment introuvable')
            count+=1
            yield count,match[1].decode('utf8'),data[match.end():end]
        if count!=data[last:].count(b'</bldg:Building>'):
            raise ValueError('Format CityGML inattendu ou éléments non décodés')

def decode(block,stats):
    kinds=[]
    rings=[]
    ends=[]
    raw=[]
    counts=Counter()
    for match in SURFACE.finditer(block):
        kind=match[1]
        for poly in POLYGON.finditer(match[2]):
            lists=RINGS.findall(poly[1])
            if not lists: raise ValueError('Polygone sans anneau')
            raw.extend(lists)
            # Une ligne de coordonnées par anneau, avec fermeture explicite.
            lens=[(s.count(b' ')+1)//3 for s in lists]
            ends.append(np.cumsum(np.asarray(lens,dtype=np.uint32)-1,dtype=np.uint32))
            rings.extend(lens)
            kinds.append(kind)
            counts[kind]+=1
    if len(raw)!=block.count(b'<gml:posList>'):
        raise ValueError('Anneaux absents ou surface étrangère au schéma')
    if not raw:return None
    xyz=np.fromstring(b' '.join(raw).decode('ascii'),sep=' ').reshape(-1,3)
    if len(xyz)!=sum(rings):
        raise ValueError('Format des triplets non reconnu')
    mask=np.ones(len(xyz),dtype=bool)
    close=np.cumsum(rings)-1
    closure_error=np.max(np.abs(xyz[close]-xyz[close-np.array(rings)+1]),axis=1)
    if closure_error.max()>.002: raise ValueError('Anneau ouvert au-delà de 2 mm')
    stats['closure_0_1_to_2mm']+=int((closure_error>.0001).sum())
    mask[close]=False
    xyz=xyz[mask]
    if not np.isfinite(xyz).all():raise ValueError('Coordonnées non finies')
    xyz[:,0],xyz[:,1]=T.transform(xyz[:,0],xyz[:,1])
    offsets=np.cumsum([0]+[int(e[-1]) for e in ends])
    stats['rings']+=len(raw)
    stats['holes']+=len(raw)-len(kinds)
    for k,n in counts.items(): stats[k.decode()+'_polygons']+=n
    return xyz,np.asarray(kinds,dtype='S6'),ends,offsets

def poly_only(g):
    if g.is_empty: return None
    if g.geom_type in ('Polygon','MultiPolygon'): return g
    parts=[]
    for part in sh.get_parts(g):
        if part.geom_type=='Polygon': parts.append(part)
        elif part.geom_type=='MultiPolygon': parts.extend(part.geoms)
    return sh.union_all(parts) if parts else None

def footprint(xyz,kinds,ends,offsets,stats):
    for kind in (b'Ground',b'Roof'):
        parts=[]
        for i in np.flatnonzero(kinds==kind):
            a=xyz[offsets[i]:offsets[i+1],:2]
            rings=np.split(a,ends[i][:-1]) if len(ends[i])>1 else (a,)
            if len(rings[0])<3:continue
            part=Polygon(rings[0],[r for r in rings[1:] if len(r)>=3])
            if not part.is_valid:
                stats['footprint_repair']+=1
                part=poly_only(sh.make_valid(part))
            if part is not None and not part.is_empty and part.area>1e-8:parts.append(part)
        if parts:
            shape=parts[0] if len(parts)==1 else sh.union_all(parts,grid_size=.00001)
            shape=poly_only(sh.set_precision(shape,.0001))
            if shape is not None and not shape.is_empty:
                if kind==b'Roof':stats['footprint_roof_fallback']+=1
                return shape,kind.decode()
    return None,None

def area2(uv,f):
    p=uv[f]
    return (p[:,1,0]-p[:,0,0])*(p[:,2,1]-p[:,0,1])-(p[:,2,0]-p[:,0,0])*(p[:,1,1]-p[:,0,1])

def try_cdt(uv,e):
    # Repli GEOS seulement lorsque le découpage rapide diffère de l'aire attendue.
    rings=np.split(uv,e[:-1]) if len(e)>1 else [uv]
    if len(rings[0])<3:return None
    poly=Polygon(rings[0],[p for p in rings[1:] if len(p)>=3])
    if not poly.is_valid:poly=poly_only(sh.make_valid(poly))
    if poly is None or poly.is_empty:return None
    vertices={tuple(p):i for i,p in enumerate(uv)}
    tris=[]
    for triangle in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
        points=list(triangle.exterior.coords)[:3]
        if any(p not in vertices for p in points):return None
        f=[vertices[p] for p in points]
        if not triangle.exterior.is_ccw:f.reverse()
        tris.append(f)
    if not tris:return None
    return np.asarray(tris,dtype=np.int32)

def geometry(xyz,kinds,ends,offsets,stats):
    # Repère local métrique par facette, calcul vectorisé de la normale extérieure de Newell.
    steps=np.diff(offsets)
    if np.any(steps<3):
        raise ValueError('Anneau de moins de trois sommets')
    idx=np.repeat(np.arange(len(steps),dtype=np.int32),steps)
    next_index=np.arange(len(xyz))+1
    edge_ends=np.concatenate([e+int(s) for s,e in zip(offsets,ends)]).astype(np.int64)
    next_index[edge_ends-1]=np.r_[0,edge_ends[:-1]]
    delta=xyz-xyz[offsets[:-1]][idx]
    cp=np.cross(delta,delta[next_index])
    ring_cp=np.add.reduceat(cp,np.r_[0,edge_ends[:-1]])
    ring0=np.cumsum([0]+[len(e) for e in ends[:-1]])
    vec=ring_cp[ring0]
    length=np.linalg.norm(vec,axis=1)
    n=vec/np.maximum(length,1e-15)[:,None]
    roof=kinds==b'Roof'
    wall=kinds==b'Wall'
    reverse=roof&(n[:,2]<0)
    stats['roof_flips']+=int(reverse.sum())
    n[reverse]*=-1
    h=np.linalg.norm(n[:,:2],axis=1)
    right=np.column_stack((-n[:,1],n[:,0],np.zeros(len(h))))/np.maximum(h,1e-15)[:,None]
    # Les toits plats utilisent les axes Lambert, sans orientation instable liée au bruit.
    right[h<1e-7]=(1,0,0)
    up=np.cross(n,right)
    up[wall]=(0,0,1)
    uv=np.column_stack((np.einsum('ij,ij->i',delta,right[idx]),np.einsum('ij,ij->i',delta,up[idx])))
    uv-=np.minimum.reduceat(uv,offsets[:-1])[idx]
    # Pour les trous, retrancher systématiquement leur aire quel que soit le sens du GML.
    cross=uv[:,0]*uv[next_index,1]-uv[:,1]*uv[next_index,0]
    area_ring=np.abs(np.add.reduceat(cross,np.r_[0,edge_ends[:-1]]))
    expected=2*area_ring[ring0]-np.add.reduceat(area_ring,ring0)
    triangles=[]
    for i,(start,end) in enumerate(zip(offsets[:-1],offsets[1:])):
        if not (roof[i] or wall[i]):continue
        if length[i]<1e-8 or abs(expected[i])<1e-8:
            stats['degenerate_polygons']+=1
            continue
        if end-start==3:
            f=np.array([[0,1,2]],dtype=np.int32)
        else:
            f=earcut.triangulate_float64(uv[start:end],ends[i]).reshape(-1,3)
        if len(f):triangles.append(f+int(start))
        else:stats['empty_polygons']+=1
    if not triangles:return None
    tri=np.concatenate(triangles).astype(np.int32)
    source=idx[tri[:,0]]
    areas=area2(uv,tri)
    got=np.bincount(source,weights=np.abs(areas),minlength=len(steps))
    bad=(np.abs(got-expected)>np.maximum(.0005,expected*.00005))&(roof|wall)
    if bad.any():
        fixes={}
        for i in np.flatnonzero(bad):
            a,b=offsets[i:i+2]
            f=try_cdt(uv[a:b],ends[i])
            if f is not None:
                fixes[i]=f+a
                stats['cdt_repair']+=1
            else:
                stats['triangulation_mismatch']+=1
                stats['triangulation_error_m2']+=float(abs(got[i]-expected[i]))*.5
        if fixes:
            tri=np.concatenate([tri[~np.isin(source,list(fixes))],*fixes.values()]).astype(np.int32)
            source=idx[tri[:,0]]
            areas=area2(uv,tri)
    neg=areas<0
    tri[neg]=tri[neg,::-1]
    good=np.abs(areas)>1e-8
    stats['degenerate_triangles']+=int(np.sum(~good))
    tri=tri[good]
    source=source[good]
    return tri,source,uv.astype(np.float32),n,idx

def building(uid,rank,gml_id,block,stats):
    bid=(int(uid)-69000)*1000000+rank
    attrs={k.decode():html.unescape(v.decode('utf8')) for k,v in ATTR.findall(block[:block.find(b'<bldg:lod2Solid>')])}
    stats['objects']+=1
    decoded=decode(block,stats)
    if not decoded:return None,'empty'
    xyz,kinds,ends,off=decoded
    fp,kind=footprint(xyz,kinds,ends,off,stats)
    if fp is None:return None,'no_footprint'
    geo=geometry(xyz,kinds,ends,off,stats)
    if geo is None:return None,'no_surface'
    tri,src,uv,n,idx=geo
    centroid=fp.centroid
    x=int(centroid.x//250)*250
    y=int(centroid.y//250)*250
    tile=f'E{x}_N{y}'
    z=xyz[:,2]
    base=z[kinds[idx]==b'Ground']
    roof=z[kinds[idx]==b'Roof']
    if not len(base):base=z
    if not len(roof):roof=z
    year=0
    years=[int(attrs[k]) for k in ('APPDATMIN','MAISDATMIN','COMIDATMIN') if k in attrs and attrs[k].isdigit() and 900<=int(attrs[k])<=2018]
    if years:year=min(years)
    levels=integer(attrs,'NIVAPP','NIVMAIS')
    shash=zlib.crc32(gml_id.encode('utf8'))
    historic=year<1948 if year else (np.max(z)-np.min(z)<31 and fp.area<1800 and int(uid) in (69381,69382,69384,69385,69386))
    wallmat='stone' if historic else 'concrete'
    wall_palette=ROYAL if historic else MODERN
    wall_color=wall_palette[shash%len(wall_palette)]
    props=dict(building_id=bid, gml_id=gml_id, insee=uid, tile=tile, address=attrs.get('ADRESSE',''),
               year=year, levels=levels, z_min=round(float(base.min()),3), z_base=round(float(np.median(base)),3),
               z_max=round(float(z.max()),3), z_eave=round(float(roof.min()),3),
               area_m2=round(float(fp.area),3), footprint_source=kind, wall_material=wallmat)
    if z.min()<110 or z.max()>820 or np.ptp(z)>305:
        stats['suspicious_elevation']+=1
    if not (815000<=x<=870000 and 6480000<=y<=6550000):
        raise ValueError(f'Secteur hors emprise métropolitaine {uid} {gml_id} {x} {y}')
    parts={}
    for category,material in ((b'Roof','roof'),(b'Wall',wallmat)):
        selection=kinds==category
        mask=selection[src]
        if not mask.any():
            stats['buildings_missing_'+material]+=1
            continue
        # Dès la sortie, retirer les points de la semelle et les sommets non référencés.
        vertex,remap=np.unique(tri[mask].ravel(),return_inverse=True)
        remap=remap.astype(np.int32).reshape(-1,3)
        surface_id=(np.cumsum(selection,dtype=np.int32)-1)[src[mask]]
        colors=np.empty((len(vertex),3),dtype=np.uint8)
        if category==b'Roof':
            flat=n[idx[vertex],2]>.99
            colors[flat]=FLAT[(shash>>8)%len(FLAT)]
            colors[~flat]=TERRA[(shash>>8)%len(TERRA)]
        else:
            colors[:]=wall_color
        parts[material]=dict(vertices=xyz[vertex],faces=remap,color=colors,uv=uv[vertex],
                             building_id=np.full(len(remap),bid,np.int32),surface_id=surface_id)
        stats[material+'_triangles']+=len(remap)
        stats[material+'_vertices']+=len(vertex)
    if not parts:return None,'empty_mesh'
    stats['buildings']+=1
    return (props,fp,parts),'ok'

