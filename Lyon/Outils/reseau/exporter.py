"""Exporte le graphe orienté de la Métropole dans le contrat de consommation du moteur."""
from collections import Counter
import json,os,math
from hashlib import sha256
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from collecte import C,save
from geometrie import axe,proprietes
from rapprocher import appariements,noms_ign
from profils import niveaux,ORIGINES

def sens_bus(p):
    direction=p['reserve_aux_bus']
    if not direction:return None
    if direction=='Double sens':return 'both'
    forward=(direction=='Sens direct') != (p['sens_de_circulation']=='Sens inverse')
    return 'forward' if forward else 'backward'

def dimensions(p,city):
    # La largeur utile est celle du ruban de circulation, voies de bus comprises.
    # Les traversées à chaussées séparées ne doivent pas recevoir la largeur des deux sens cumulés.
    n=p['nombre_de_voies'] or 0
    kind=p['nature']
    one=p['sens_de_circulation']!='Double sens'
    if city and city['direction_ok'] and city['lanes'] and city['lanes']<=8:
        n=city['lanes']
    if city and (city['direction_ok'] or (city['name_match'] and not one and city['dist']<1.6)):
        for field in ('width_driven','width_total'):
            w=city[field]
            if not w or w<2.25 or w>35.:continue
            if n and not 2.0*n<=w<=max(6.,5.*n):continue
            if not n and w>14.:continue
            if field=='width_total' and w>9.0 and (one or not n):continue
            return float(w),n or None,'pvo_circulee' if field=='width_driven' else 'pvo_chaussee'
    w=p['largeur_de_chaussee']
    if w and 2.25<=w<=36. and (not n or 1.8*n<=w<=max(6.,4.8*n)):return float(w),n or None,'ign'
    # Les valeurs hors plage (p.ex. 85 m pour un tronçon courant) ne servent pas à construire la route.
    if kind=='Chemin':return 3.,n or None,'estime_classe'
    if kind=='Route empierrée':return 3.5,n or None,'estime_classe'
    if not n:
        n_est=1 if one or kind in ('Rond-point','Bretelle') else 2
    else:n_est=n
    standard=3.5 if kind=='Type autoroutier' else (3.25 if kind=='Bretelle' else 3.1)
    return round(n_est*standard,2),n or None,'estime_voies' if n else 'estime_classe'

def nom(p,city):
    for k in ('nom_voie_ban_gauche','nom_voie_ban_droite'):
        if p[k]:return p[k]
    if city and city['nom'] and (city['name_match'] or city['dist']<2. and city['direction_ok']):return city['nom']
    return next(iter(noms_ign(p)),'')
def reseau(a,props):
    bounds,m=a['bounds'],a['m']
    u,v=m[bounds[:-1]],m[bounds[1:]-1]
    both=np.asarray([p['sens_de_circulation']=='Double sens' for p in props])
    head=np.r_[u,v[both]]
    tail=np.r_[v,u[both]]
    n=len(a['nodes'])
    links=csr_matrix((np.ones(len(head),'i4'),(head,tail)),shape=(n,n))
    stats=dict(nodes=n,arcs=len(head),distinct_arcs=int(links.nnz),loops=int((u==v).sum()))
    result=[]
    ds=np.add.reduceat(a['ds'],bounds[:-1])
    for key in ('weak','strong'):
        nc,labels=connected_components(links,directed=True,connection=key)
        label=int(np.argmax(np.bincount(labels)))
        reachable=labels==label
        in_network=reachable[u]&reachable[v]
        result.append(in_network)
        stats[key]=dict(components=int(nc),main_nodes=int(reachable.sum()),main_roads=int(in_network.sum()),
                        main_km=round(float(ds[in_network].sum()/1000),4),percent_length=round(float(ds[in_network].sum()/ds.sum()*100.),3))
    return stats,*result

def exporter():
    a=axe()
    props,pvo=proprietes(),appariements()
    with np.load(C/'profils-finaux.npz') as data:
        z=data['z']
        src=data['src']
        delta=data['delta']
        adjusted=data['franchissement']
    if len(pvo)!=len(props) or z.shape!=a['z'].shape or not np.isfinite(z).all():raise ValueError('Entrées incompatibles')
    b=a['bounds'];m=a['m']
    levels=niveaux(props)
    stats,main,back=reseau(a,props)
    print('Graphe',stats,flush=True)
    stats.update(roots='EPSG:2154 / NGF-IGN69',roads=len(props),vertices=len(z))
    counts=Counter()
    widths=Counter()
    kinds=Counter()
    tmp=C/('reseau.'+str(os.getpid())+'.tmp')
    dst=C/'reseau.json'
    points=np.column_stack((a['xy'],z.round(4)))
    quality=np.isin(src,[4,8])|(abs(delta)>.1)|(abs(adjusted)>.1)
    overpass=np.maximum.reduceat(abs(adjusted),b[:-1])>.1
    prep=np.maximum.reduceat(quality,b[:-1])
    outlier=(np.maximum.reduceat(abs(delta),b[:-1])>.35)|(np.maximum.reduceat(abs(adjusted),b[:-1])>2.)
    with tmp.open('w',encoding='utf-8',newline='\n') as f:
        f.write('{"roads":[\n')
        for i,p in enumerate(props):
            start,end=b[i:i+2]
            city=pvo[i]
            w,n,origin=dimensions(p,city)
            name=nom(p,city)
            lv=int(levels[i])
            kinds[p['nature']]+=1
            widths[origin]+=1
            road={'id':p['cleabs'],'name':name,'kind':p['nature'],'oneway':p['sens_de_circulation']!='Double sens',
                  'width':w,'bridge':lv>0,'tunnel':lv<0,'points':points[start:end].tolist(),
                  'from':int(m[start]),'to':int(m[end-1]),'level':lv,'lanes':n,'importance':int(p['importance']),
                  'width_source':origin,'private':p['prive'],'toll':p['acces_vehicule_leger']=='A péage',
                  'estimated_z':bool(prep[i]),'main':bool(main[i]),'returnable':bool(back[i])}
            if p.get('liaison_hors_metropole'):road['external']=True
            if city:
                road['pvo']=city['code']
                if city['speed'] and city['direction_ok']:road['speed_kmh']=city['speed']
                if city['surface']:road['surface']=city['surface']
                if not city['direction_ok']:road['direction_conflict']=True
                if city['ztl']:road['ztl']=True
                if city['zfe']:road['zfe']=True
            if p['fictif']:road['fictive']=True
            if p['reserve_aux_bus']:road['bus_direction']=sens_bus(p)
            if p['periode_de_fermeture']:road['closure']=p['periode_de_fermeture']
            if p['restriction_de_hauteur']:road['height_limit_m']=p['restriction_de_hauteur']
            if p['restriction_de_largeur']:road['width_limit_m']=p['restriction_de_largeur']
            if lv==0 and p['position_par_rapport_au_sol']=='Gué ou radier':road['ford']=True
            if p['cpx_numero']:road['number']=p['cpx_numero']
            if outlier[i]:road['z_review']=True
            if overpass[i]:road['clearance_adjusted']=True
            for key in ('name','oneway','bridge','tunnel','toll','estimated_z','speed_kmh','direction_conflict','fictive',
                        'surface','ztl','zfe','external','bus_direction','closure','private','height_limit_m','width_limit_m','z_review','clearance_adjusted'):
                if road.get(key):counts[key]+=1
            if i:f.write(',\n')
            f.write(json.dumps(road,separators=(',',':'),ensure_ascii=False,allow_nan=False))
        f.write('\n],"crs":"EPSG:2154","vertical":"NGF-IGN69","units":"m","sources":"IGN BD TOPO, RGE ALTI et Métropole de Lyon · Licence Ouverte 2.0"}\n')
    with tmp.open('rb') as f:digest=sha256(f.read()).hexdigest()
    stats.update(attributes=dict(counts),widths=dict(widths),classes=dict(kinds),bytes=tmp.stat().st_size,sha256=digest)
    tmp.replace(dst)
    save(C/'statistiques.json',stats)
    print('Axes',stats['attributes'],'largeurs',stats['widths'],'octets',stats['bytes'],flush=True)
if __name__=='__main__':exporter()
