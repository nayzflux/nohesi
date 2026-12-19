"""Contrôle du paquet installé. Exécution entièrement hors réseau."""
import json,re,hashlib
import cv2,numpy as np,shapely as sh
from shapely.geometry import shape, LineString
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from batie import index,CACHE,ROOT,footprint
from sources import BOUNDS,DATA
from reperes import wallset
from façades_data import FACES,SECONDAIRES
from implantation import Sol
from maillage import PALETTE
from atlas import ATLAS
from releve import REPERES,catalogue,camera
from panoramas import PHOTO,LIC
from recaler import aligned,SPECIAL,read_pcrs

def checksum(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def credits():
    records=catalogue();credits=[]
    for tag,(prefix,_) in REPERES.items():
        r=camera(prefix,records)
        key=r['id']
        p=PHOTO/'hd'/(key+'.jpg')
        meta=json.loads(p.with_suffix('.jpg.source.json').read_bytes())
        assert meta['license']=='etalab-2.0' and meta['sha256']==checksum(p)
        assert meta['url']=='https://panoramax.ign.fr/api/pictures/'+key+'/hd.jpg'
        credits.append(dict(tag=tag,source='© Panoramax / '+r['producer']+' / Licence Ouverte 2.0',
            url='https://explore.panoramax.fr/?pic='+key,prise_de_vue=r['date'],mise_a_jour=r['updated'],
            licence=LIC))
    public=[]
    for path in [DATA/'maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon.json',
                 DATA/'pcrs-de-la-metropole-de-lyon-facade.json',
                 CACHE.parent/'releves/dalles-dorthophotographie-2023-de-la-metropole-de-lyon.meta.json',
                 CACHE.parent/'releves/nuage-de-points-lidar-2023-de-la-metropole-de-lyon.meta.json']:
        d=json.loads(path.read_bytes())
        assert d['license']=='lov2'
        public.append(dict(source='Métropole de Lyon / '+d['title']+' / Licence Ouverte 2.0',
                           url=d['page'],mise_a_jour=d['last_update'],licence=LIC))
    return dict(pierre=credits,geometrie_et_couvertures=public)

def ecarts(walls,tree=None):
    path=ROOT/'Donnees/voirie/facadepcrs.geojson'
    if not path.exists():return None
    if tree is None:tree=read_pcrs(path)
    ground=Sol()
    profile={};all_=list();direct=[]
    for tag,w in walls.items():
        xy=w['left']+np.linspace(.025,.975,max(10,round(w['length']/.50)))[:,None]*(w['right']-w['left'])
        pts=sh.points(xy)
        ids,dist=tree.query_nearest(pts,all_matches=False,return_distance=True)
        nearest=tree.geometries.take(ids[1])
        foot=sh.line_interpolate_point(nearest,sh.line_locate_point(nearest,pts[ids[0]]))
        z=sh.get_z(foot);observed=ground(xy[ids[0]]+.80*w['normal'])
        valid=np.isfinite(z)&(z>135)&(z<230)&(dist<.95)
        profile[tag]={'echantillons':len(xy),'ecart_xy_median_m':round(float(np.median(dist)),3),
                      'ecart_xy_p95_m':round(float(np.percentile(dist,95)),3),
                      'ecart_sol_pcrs_abs_median_m':round(float(np.median(np.abs(observed[valid]-z[valid]))),3) if valid.any() else None}
        all_.extend(dist.tolist())
        if tag not in SPECIAL:direct.extend(dist.tolist())
    return dict(distances='Distance planimétrique au trait PCRS le plus proche, sans correction de la géométrie.',
                echantillons=len(all_),mediane_m=round(float(np.median(all_)),3),
                p95_m=round(float(np.percentile(all_,95)),3),details=profile,
                alignements_principaux=dict(n=len(direct),mediane=round(float(np.median(direct)),3),
                    p95_m=round(float(np.percentile(direct,95)),3),non_concernes=sorted(SPECIAL)))

def test():
    data=index();walls=wallset(data,{**FACES,**SECONDAIRES})
    original=data; initial=walls
    data,walls=aligned(original,initial)
    fc=json.loads((CACHE/'masque.geojson').read_bytes())
    summary=json.loads((CACHE/'rapport.json').read_bytes())
    ids={w['id'] for w in walls.values()}
    assert len(ids)==len(fc['features']) and '69382AL5' not in ids
    area=0
    for f in fc['features']:
        k=f['properties']['id'];g=shape(f['geometry'])
        expected=sh.union(footprint(data[k]),footprint(original[k]),grid_size=.0001)
        assert k in ids and g.is_valid and g.symmetric_difference(expected).area<.001
        assert footprint(data[k]).symmetric_difference(footprint(dict(Ground=[],Roof=data[k]['Roof']))).area<.005
        area+=g.area
    norms=np.stack([w['normal'] for w in walls.values()])
    total=0;windows=0;triangles=0;textures={};files={};angles=[]
    count=0
    for path in sorted((CACHE/'meshes').glob('*.npz')):
        with np.load(path,allow_pickle=False) as d:
            mat=str(d['material']);role=str(d['role'])
            v=d['vertices'];f=d['faces'];c=d['color']
            assert mat in PALETTE and role in ('decor','barrier')
            assert v.dtype==np.float64 and v.shape[1]==3 and np.isfinite(v).all()
            assert f.dtype==np.int32 and f.shape[1]==3 and f.min()>=0 and f.max()<len(v)
            assert c.dtype==np.uint8 and c.shape==v.shape
            assert np.all(v.min(0)>[*BOUNDS[:2],135.]) and np.all(v.max(0)<[*BOUNDS[2:],235.])
            a,b,cxyz=v[f].transpose(1,0,2);cross=np.cross(b-a,cxyz-a)
            norm=np.linalg.norm(cross,axis=1)
            assert norm.min()>1e-7
            normals=cross/norm[:,None]
            triangles+=len(f);count+=1
            if 'uv' in d:
                uv=d['uv']
                assert uv.shape==(len(v),2) and uv.dtype==np.float32
                assert np.isfinite(uv).all() and uv.min()>=0 and uv.max()<=1
            if 'texture' in d:
                tex=str(d['texture']);assert re.fullmatch('[a-zA-Z0-9_]+',tex)
                file=CACHE/'textures'/(tex+'.jpg')
                assert cv2.imread(str(file)).shape==(ATLAS,ATLAS,3)
                assert np.all(c==255)
                textures[tex]=checksum(file)
                if mat=='roof':assert np.min(normals[:,2])>0.
            if mat=='glass':
                graph=coo_matrix((np.ones(f.size,'i1'),(f.reshape(-1),np.roll(f,1,1).reshape(-1))),shape=(len(v),len(v)))
                n,labels=connected_components(graph,directed=False)
                lo=np.ones((n,2));hi=np.zeros((n,2));np.minimum.at(lo,labels,uv);np.maximum.at(hi,labels,uv)
                assert np.max(lo)<1.e-5 and np.min(hi)>1.-1.e-5
                dmat=(normals[:,:2]@norms.T).max(1)
                a=np.degrees(np.arccos(np.clip(dmat,-1,1)))
                assert np.max(a)<1.50
                angles.extend(a)
                windows+=n
            files[path.name]=checksum(path)
    assert triangles==summary['triangles'] and windows==summary['compteurs']['vitrages']
    assert count==len(summary['meshes']) and len(textures)==2
    tree=read_pcrs()
    rapport=dict(immeubles=len(ids),aire_masque_m2=round(area,3),elevations=len(walls),
        aire_au_sol_m2=round(sum(footprint(data[k]).area for k in ids),3),
        triangles=triangles,ilots_vitrages_uv_01=windows,inclinaison_max_verres_deg=round(float(max(angles)),4),
        textures_sha256=textures,maillages_sha256=files,controle_pcrs=ecarts(walls,tree),
        avant_recalage=ecarts(initial,tree))
    doc=credits()
    for name,obj in [('validation',rapport),('credits',doc)]:
        (CACHE/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print(f"{count} NPZ valides. {len(ids)} bâtiments, {triangles} triangles, {windows} baies UV complètes.")
    if rapport['controle_pcrs']:
        d=rapport['controle_pcrs']
        print('PCRS',d['echantillons'],'échantillons, médiane',d['mediane_m'],'m, P95',d['p95_m'],'m')
if __name__=='__main__':test()
