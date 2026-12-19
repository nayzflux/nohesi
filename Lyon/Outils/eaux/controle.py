"""Vérification des fichiers publiés, maillage, niveaux, raccords et masques de terrain."""
from collections import defaultdict,Counter
from mesurer import np,sh,OUT,DATA,PILOT,ROOT,read,sha,save,regions,BORDER
from complements import protected,bounds
from niveaux import sources,Modele,FLOW_IDS,pilot
from construire import MESH,MASK,GRID
from reperes import PROBES,SHARED,CAL,RAW
import re, json, gzip

def check(ok,reason):
    if not ok:raise ValueError(reason)

def metric(delta):
    d=np.asarray(delta)
    if not len(d):return dict(n=0)
    return dict(n=len(d),biais_m=float(np.median(d)),
                abs_p50_p95_p99_m=np.percentile(np.abs(d),[50,95,99]).round(4).tolist(),
                sup_50_cm=int((np.abs(d)>.5).sum()))

def pointcloud():
    refs={}
    for key,label in (PROBES|SHARED).items():
        src=CAL/(key+'.npz')
        if not src.exists():continue
        with np.load(src)as data:
            # Sous-échantillonnage spatial indépendant de la densité des tirs. Chaque maille
            # de 3 m garde le retour intermédiaire, en évitant les surpondérations locales.
            xy,z=data['xy'],data['z']
        if not len(z):continue
        _,group=np.unique((xy/3.).astype('int32'),axis=0,return_inverse=True)
        order=np.lexsort((z,group))
        _,i,n=np.unique(group[order],return_index=True,return_counts=True)
        select=order[i+n//2]
        refs[key]=(label,xy[select],z[select],len(z))
    return refs

def compare():
    refs=pointcloud()
    result={}
    obs=[]
    test=[]
    for row,g,xy,z,rge in sources():
        if row['gid'] not in FLOW_IDS or row['piece']!=0:continue
        model=Modele(row,xy,z,rge)
        errs=[]
        model_z=model.height(xy[::7])
        k=np.isfinite(z[::7])
        test.extend((model_z[k]-z[::7][k]).tolist())
        result[row['id']]=metric(model_z[k]-z[::7][k])
        for key,(label,pt,h,count) in refs.items():
            near=(pt[:,0]>g.bounds[0])&(pt[:,1]>g.bounds[1])&(pt[:,0]<g.bounds[2])&(pt[:,1]<g.bounds[3])
            if not near.any():continue
            zone=sh.box(*pt.min(axis=0),*pt.max(axis=0)).buffer(10.)
            part=g.intersection(zone).buffer(-3.)
            if part.is_empty:continue
            sh.prepare(part)
            valid=sh.contains_xy(part,*pt.T)
            if not valid.any():continue
            value=model.height(pt[valid])
            obs.append(dict(dalle=key,lieu=label,classe_9_brute_dalle=count,
                            bief=row['id'],mediane_classe9=float(np.median(h[valid])),
                            mediane_modele=float(np.median(value)),ecart=metric(value-h[valid])))
    return dict(sondes_mnt_par_bief=result,sondes_mnt_total=metric(test),lidar_classe9=obs)

def terrain_check(file,tri):
    src=read(file)
    feat=src['features']
    poly=np.asarray([sh.geometry.shape(f['geometry'])for f in feat])
    if not sh.is_valid(poly).all():raise ValueError(f'Géométrie de masque non valide {file.name}')
    h=np.array([f['properties']['h']for f in feat])
    tree=sh.STRtree(poly)
    pt=tri.mean(axis=1)
    ip,ih=tree.query(sh.points(pt[:,:2]),predicate='intersects')
    diff=pt[ip,2]-h[ih]
    missing=len(pt)-len(np.unique(ip))
    return (len(feat),float(sh.area(poly).sum()),float(diff.min()) if len(diff) else 999.,
            int((diff<.19).sum()),missing)

def triangles():
    idx=read(OUT/'index.json')
    check(sha(PILOT/'meshes'/'water_decor.npz')==idx['source_pilote_sha256'],'Version pilote incompatible')
    expected=set(f['nom']for f in idx['maillages'])
    check(expected==set(p.name for p in MESH.glob('*.npz')),'Dossier de maillage désynchronisé')
    check(set(idx['fichiers_masques'])==set(p.name for p in MASK.glob('*.geojson')),'Masques en trop ou manquants')
    domain=bounds()
    protect=protected()
    sh.prepare(protect)
    seams=defaultdict(list)
    cover=[]
    slopes=[]
    masked=[]
    tiles=defaultdict(list)
    total=0.
    maxlevel=0
    pilot_axes=[]
    minimum=1.e6
    stats=[]
    for file in sorted(expected):
        key,kind,_=file.rsplit('_',2)
        x,y=[int(v[1:]) for v in key.split('_')]
        path=MESH/file
        with np.load(path,allow_pickle=False) as data:
            v,f,c,uv=(data[k]for k in ('vertices','faces','color','uv'))
            check(str(data['role'])=='decor' and str(data['material'])==kind,file)
        check(v.dtype=='float64' and f.dtype=='int32' and c.dtype=='uint8' and uv.dtype=='float32',file)
        check(c.shape==v.shape and uv.shape==(len(v),2) and v.shape[1]==3 and f.shape[1]==3,file)
        check(np.isfinite(v).all() and np.isfinite(uv).all() and 100<v[:,2].min()<=v[:,2].max()<800,file)
        check(np.min(f)==0 and len(np.unique(f))==len(v) and np.max(f)==len(v)-1,file)
        check(np.min(v[:,:2]-[x,y])>=-1.e-6 and np.max(v[:,:2]-[x,y])<=GRID+1.e-6,file)
        t=v[f]
        normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        check((normal[:,2]>0).all(),f'Faces inversées ou dégénérées dans {file}')
        area=normal[:,2]*.5
        minimum=min(minimum,float(area.min()))
        total+=float(area.sum())
        slope=np.linalg.norm(normal[:,:2],axis=1)/normal[:,2]
        slopes.append(np.c_[t.mean(axis=1),slope,area])
        tiles[key].append(t)
        if sh.intersects(protect,sh.box(x,y,x+GRID,y+GRID)):
            p=sh.polygons(t[:,:,:2])
            cross=sh.intersects(protect,p)
            cover.append(float(sh.area(sh.intersection(protect,p[cross])).sum()))
            distance=pilot()[1].query(v[:,:2],workers=1)[0]
            m=(distance<=5.2)&((v[:,1]==6518000.)|(v[:,1]==6520100.))
            if m.any():
                d=pilot()[0]
                pilot_axes.extend((v[m,2]-d['origin']-(v[m,1]-6519000.)*d['slope']).tolist())
        # Toutes les limites de dalle sont des coordonnées entières en Lambert-93.
        for axis in (0,1):
            on=np.isclose(v[:,axis]%GRID,0.,atol=1.e-6,rtol=0.)
            for p,tex in zip(v[on],uv[on]):
                seams[axis,kind,round(p[0],5),round(p[1],5)].append((key,p[2],tex))
        stats.append(dict(nom=file,aire=float(area.sum()),pente_max=float(np.max(slope)),sha256=sha(path)))
    for tile,parts in tiles.items():
        masked.append(terrain_check(MASK/(tile+'.geojson'),np.concatenate(parts)))
    delta=[];duv=[];unmatched=[]
    for (axis,kind,x,y),vals in seams.items():
        if len(set(v[0]for v in vals))<2:
            unmatched.append((x,y));continue
        delta.append(np.ptp([r[1] for r in vals]))
        duv.append(np.max(np.ptp([r[2] for r in vals],axis=0)))
    regular=[tuple(map(float,p))for p in unmatched if domain.contains(sh.Point(*p))]
    pilot_contacts=[p for p in regular if sh.distance(sh.Point(*p),protect.boundary)<.0001]
    regular=[p for p in regular if p not in pilot_contacts]
    arr=np.concatenate(slopes)
    masked=np.asarray(masked)
    high=arr[arr[:,3]>.05]
    weights=np.argsort(arr[:,3])
    cumulative=np.cumsum(arr[weights,4])
    centiles=np.interp(np.array([.50,.90,.95,.99,.999])*cumulative[-1],cumulative,arr[weights,3])
    report=dict(fichiers=len(expected),par_matiere=dict(Counter(k.split('_')[2]for k in sorted(expected))),
        aire_m2=total,triangle_min_m2=minimum,points_de_jointure=len(delta),
        jointure_z_max_m=float(max(delta)),jointure_uv_max_m=float(max(duv)),
        sommets_sans_vis_a_vis_interieur=len(regular),points_isoles=regular[:50],
        points_sur_limite_de_dalle_repris_par_pilote=len(pilot_contacts),
        raccord_pilote_n=len(pilot_axes),raccord_pilote_max_m=float(np.max(np.abs(pilot_axes))),
        recouvrement_pilote_m2=sum(cover),masque_polygones=int(masked[:,0].sum()),masque_aire_m2=float(masked[:,1].sum()),
        marge_centre_min_m=float(masked[:,2].min()),centres_a_moins_19cm=int(masked[:,3].sum()),
        centres_hors_masque=int(masked[:,4].sum()),pente_ponderee_50_90_95_99_999=centiles.tolist(),
        aire_pente_sup_5pct_m2=float(high[:,4].sum()),pente_max=float(arr[:,3].max()),
        extremes_xyz_pente_aire=arr[np.argsort(-arr[:,3])[:10]].tolist())
    save(OUT/'fichiers.json',stats)
    return report

def administrative():
    city=read(BORDER)
    municipalities=[sh.geometry.shape(f['geometry'])for f in city['features']]
    polys=[]
    for path in sorted(MASK.glob('*.geojson')):
        polys.extend(sh.geometry.shape(f['geometry'])for f in read(path)['features'])
    polys.append(protected())
    tree=sh.STRtree(polys)
    rows=[]
    for f,m in zip(city['features'],municipalities):
        areas=sh.area(sh.intersection(m,[polys[i] for i in tree.query(m)]))
        rows.append(dict(insee=f['properties']['insee'],nom=f['properties']['nom'],eau_m2=round(float(areas.sum()),2)))
    save(OUT/'communes.json',rows)
    # Les retenues sans confirmation et les bassins intermittents ne sont pas remplis.
    reserves=[]
    rejected={v['id']:v for v in read(OUT/'complements_ecartes.json')}
    for row,g in zip(rows,municipalities):
        if row['eau_m2']>0:continue
        sh.prepare(g)
        for item in read(DATA/'bdtopo.geojson.gz')['features']:
            prop=item['properties']
            polygon=sh.force_2d(sh.geometry.shape(item['geometry']))
            if not sh.intersects(g,polygon):continue
            reason='intermittent' if prop.get('persistance')!='Permanent' else 'surface non confirmée par CoSIA'
            tag=dict(commune=row['nom'],id=prop['cleabs'],nature=prop['nature'],
                     couverture_cosia=rejected.get(prop['cleabs'],{}).get('cosia'),motif=reason)
            reserves.append(dict(type='Feature',properties=tag,geometry=sh.geometry.mapping(polygon)))
    save(OUT/'a_confirmer.geojson',dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),
                                     features=reserves))
    return dict(communes_etudiees=len(rows),communes_avec_surface=sum(r['eau_m2']>0 for r in rows),
                eau_sur_territoire_m2=round(sum(r['eau_m2']for r in rows),2),
                sans_eau_identifiee=[r['nom'] for r in rows if r['eau_m2']==0])

def main():
    report=triangles()
    print('Maillages',{k:v for k,v in report.items()if k not in ('points_isoles','extremes_xyz_pente_aire')},flush=True)
    stats=dict(maillages=report,emprise=administrative(),sondes=compare())
    save(OUT/'controle.json',stats)
    print('Communes',stats['emprise'],flush=True)
    print('Sondes MNT',stats['sondes']['sondes_mnt_total'],flush=True)
    print('Classe 9',[(v['lieu'],v['bief'],v['mediane_classe9'],round(v['mediane_modele'],3),
                       v['ecart']['abs_p50_p95_p99_m'])for v in stats['sondes']['lidar_classe9']],flush=True)
    check(report['recouvrement_pilote_m2']<.01 and report['raccord_pilote_max_m']<.001,'Raccord pilote')
    check(report['jointure_z_max_m']<.001 and report['jointure_uv_max_m']<.005,'Jointures')
    check(report['sommets_sans_vis_a_vis_interieur']==0,'Bords de dalle mal raccordés')
    check(report['centres_hors_masque']==0,'Masques incomplets')
    check(report['marge_centre_min_m']>.19,'Baisse du terrain insuffisante')
    check(abs(report['masque_aire_m2']-report['aire_m2'])<.01,'Différence de surface')
    check(stats['emprise']['communes_etudiees']==58,'Limites communales')
    check({s['dalle']for s in stats['sondes']['lidar_classe9']}>=set(PROBES),
          'Vérifications LiDAR incomplètes. Exécuter reperes.py')
    print('Contrôles réussis.',flush=True)

if __name__=='__main__':main()
