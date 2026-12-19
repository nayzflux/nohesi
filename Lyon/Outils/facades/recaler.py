"""Recalage planimétrique des bords de façade sur les relevés PCRS.

Le plan de la maquette de 2018 suit souvent l'égout ou le brisis de toiture.
Ici, estimation robuste d'un décalage signed sur chaque front, raccord aux angles
et propagation à tous les sommets homologues du même bâtiment. Altimétrie inchangée.
"""
import json,copy
import numpy as np
import shapely as sh
from shapely.geometry import shape, LineString
from scipy.spatial import cKDTree
from batie import index,footprint,ROOT,CACHE,planes
from reperes import wallset
from façades_data import FACES,SECONDAIRES
from dataclasses import replace
DEFAULT=ROOT/'Donnees/voirie/facadepcrs.geojson'
SPECIAL={'g01a','g01b','g04r','g06r'}
# Décrochements de brisis de toiture, abouts de façades mitoyennes. Les cotes
# opposées peuvent se rejoindre au sol. On préserve alors un joint de 25 mm.
JOINTS=[('b10',0,'b12',1),('b12',0,'b14',1),('b14',0,'b16',1),('b16',0,'b18',1),
        ('b18q',0,'q02',1),('g07',1,'g09',0),('g09',1,'g11',0),('g11',1,'g13',0)]

def read_pcrs(path=DEFAULT):
    geo=json.loads(path.read_bytes());segments=[]
    for f in geo['features']:
        if not f.get('geometry'):continue
        for line in sh.get_parts(shape(f['geometry'])):
            if line.geom_type=='LineString' and line.length>.01:segments.append(line)
    return sh.STRtree(segments)

def observe(w,tree):
    """Régression robuste des écarts signés au plus proche trait. La pente est bornée."""
    s=np.linspace(.05,.95,77)
    points=w['left']+s[:,None]*(w['right']-w['left'])
    pts=sh.points(points)
    ids,dist=tree.query_nearest(pts,all_matches=False,return_distance=True)
    near=tree.geometries.take(ids[1])
    fit=sh.line_interpolate_point(near,sh.line_locate_point(near,pts[ids[0]]))
    d=sh.get_coordinates(fit)-points[ids[0]]
    u=d@w['u']; n=d@w['normal'];s=s[ids[0]]
    good=(np.abs(u)<.20)&(np.abs(n)<1.70)
    if np.sum(good)<12:raise ValueError((w['tag'],'Couverture PCRS insuffisante'))
    x=s[good];y=n[good]
    a,b=np.triu_indices(len(y),1)
    keep=np.abs(x[b]-x[a])>=.21
    slope=np.median((y[b[keep]]-y[a[keep]])/(x[b[keep]]-x[a[keep]])) if keep.any() else 0.
    slope=np.clip(slope,-.044*w['length'],.044*w['length'])
    intercept=np.median(y-slope*x)
    residual=np.abs(y-(slope*x+intercept))
    return np.array([intercept,intercept+slope]),float(np.median(residual)),int(good.sum())

def corners(walls,coeff,data):
    # Même sommet dans toutes les surfaces, même vecteur de déplacement.
    constraints={};coords={}
    for tag,w in walls.items():
        if tag in SPECIAL:continue
        for k,pos in enumerate((w['left'],w['right'])):
            key=tuple(np.round(pos,4));coords[key]=pos
            constraints.setdefault(key,[]).append((tag,w['normal'],coeff[tag][k]))
    disp={}
    for key,cs in constraints.items():
        A=np.stack([r[1] for r in cs]);b=np.array([r[2] for r in cs])
        # Une intersection franche donne un angle unique à deux contraintes.
        if len(cs)>1 and np.linalg.svd(A,compute_uv=False)[1]>.22:
            direction=np.linalg.lstsq(A,b,rcond=None)[0]
        else:
            direction=np.mean(A*b[:,None],axis=0)
            if len(cs)==1:
                # Déplacement le long d'un mur mitoyen ou latéral quand il existe.
                w=walls[cs[0][0]]
                xy=coords[key];n=w['normal'];dirs=[]
                for p in planes(data[w['id']]):
                    if p['length']<.18 or abs(n@p['u'])<.79:continue
                    dist=min(np.linalg.norm(xy-p['left']),np.linalg.norm(xy-p['right']))
                    if dist<.003:dirs.append((p['length'],p['u']))
                if dirs:
                    along=max(dirs,key=lambda pair:pair[0])[1]
                    direction=b[0]*along/(n@along)
        if np.linalg.norm(direction)>1.85:raise ValueError((key,direction))
        disp[key]=direction
    def endpoint(tag,i):
        return tuple(np.round(walls[tag]['right' if i else 'left'],4))
    for ta,ia,tb,ib in JOINTS:
        a=endpoint(ta,ia);b=endpoint(tb,ib)
        x0=np.asarray(a);x1=np.asarray(b)
        ray=(x1-x0)/np.linalg.norm(x1-x0)
        q0=x0+disp[a];q1=x1+disp[b]
        along=max(.025, (q1-q0)@ray)
        mid=(q0+q1)/2.
        disp[a]=mid-ray*(along*.5)-x0;disp[b]=mid+ray*(along*.5)-x1
    return disp

def aligned(data,walls,write=False):
    controls=read_pcrs()
    desc={}; coeff={}
    for tag,w in walls.items():
        if tag in SPECIAL:
            desc[tag]={'statut':'ressaut ou auvent hors alignement du nu principal'};continue
        corr,residual,n=observe(w,controls)
        desc[tag]=dict(statut='mesuré',dx_normale_m=np.round(corr,4).tolist(),n=n,residu_median_m=round(residual,4))
        coeff[tag]=corr
    delta=corners(walls,coeff,data)
    result=data.copy(); built={}
    for id_ in sorted({w['id'] for w in walls.values()}):
        b=copy.deepcopy(data[id_])
        members=[w for w in walls.values() if w['id']==id_ and w['tag'] not in SPECIAL]
        stencil={}
        for w in members:
            a=w['left']; b_=w['right']
            endpoints=[delta[tuple(np.round(v,4))] for v in (a,b_)]
            for piece in w['pieces']:
                for q in piece['vertices'][:,:2]:
                    t=(q-a)@w['u']/w['length']
                    stencil[tuple(q)]=(1-t)*endpoints[0]+t*endpoints[1]
        # Baies auxiliaires réellement décalées de la travée principale.
        # On conserve les ressauts modélisés et on applique la translation moyenne du front.
        for child,parent in [('g04r','g04'),('g06r','g06'),('g01a','g01'),('g01b','g01p')]:
            if walls[child]['id']!=id_:continue
            move=walls[parent]['normal']*float(np.mean(coeff[parent]))
            for q in walls[child]['vertices'][:,:2]:stencil.setdefault(tuple(q),move)
        # Tous les points d'une même verticale, y compris les arêtes de tuiles.
        for cat in ('Wall','Ground','Roof'):
            for group in b[cat]:
                for ring in group:
                    for q in ring:
                        key=tuple(q[:2])
                        d=stencil.get(key)
                        if d is not None:q[:2]=np.round(np.array(q[:2])+d,4).tolist()
        result[id_]=b
        fp=footprint(b)
        old=footprint(data[id_])
        built[id_]=dict(surface_initiale=round(old.area,3),surface_ajustee=round(fp.area,3),
                         pieces=int(sh.get_num_geometries(fp)))
        if not fp.is_valid or not .81<fp.area/old.area<1.24:raise ValueError((id_,built[id_]))
    updates=wallset(result,{**FACES,**SECONDAIRES})
    for k,w in walls.items():
        diff=updates[k]['normal']@w['normal']
        if diff<.97:raise ValueError((k,diff))
        desc[k]['longueur_m']=round(float(updates[k]['length']),3)
    if write:
        (CACHE/'recalage.json').write_text(json.dumps(dict(facades=desc,immeubles=built),indent=2,ensure_ascii=False),encoding='utf-8')
    return result,updates

def align_atlas(regions,walls,sol):
    # Les repères image sont liés aux plans d'acquisition, pas aux points du pied PCRS.
    adjusted={}
    for tag,reg in regions.items():
        height=walls[tag]['top']-float(np.median(sol.profil(walls[tag])))
        adjusted[tag]=replace(reg,x1=walls[tag]['length'],y0=height,y1=reg.y1*height/reg.y0)
    return adjusted

if __name__=='__main__':
    data=index();walls=wallset(data,{**FACES,**SECONDAIRES})
    aligned_data,updates=aligned(data,walls,True)
    from valider import ecarts
    report=ecarts(updates)
    print(report['mediane_m'],report['p95_m'])
    for k,v in report['details'].items():
        if v['ecart_xy_median_m']>.08:print(k,v)
    ids=sorted({w['id'] for w in walls.values()});outlines=[footprint(aligned_data[k]) for k in ids]
    for i,fp in enumerate(outlines):
        for j in range(i):
            q=fp.intersection(outlines[j]).area
            if q>.01:print('recouvrement',ids[j],ids[i],round(q,3))
