"""Métrés par commune et essais d’itinéraires orientés entre les 58 communes."""
import csv,io,json
from collections import Counter
import numpy as np
import shapely as sh
from collecte import C,D,atomic,save,communes,domaine
from geometrie import axe,proprietes,liste_lignes
from navigation import Routes

def csv_local(file,rows):
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=rows[0].keys(),delimiter=';',lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    atomic(C/file,out.getvalue().encode('utf-8-sig'))

def interieur(geom,lines):
    # Le découpage est réservé à la mesure. L'export conserve l'intégralité des voies.
    sh.prepare(geom)
    inside=sh.covers(geom,lines)
    lengths=sh.length(lines)
    if not inside.all():lengths[~inside]=sh.length(sh.intersection(lines[~inside],geom))
    return lengths
def exemples(routes):
    origin=routes.choisir([842500.,6519260.])
    east=routes.choisir([843340.,6518980.])
    result={}
    for key,start,end in [('bellecour-gambetta',origin,east),('gambetta-bellecour',east,origin)]:
        path=routes.itineraire(start,end)
        if not any(r['bridge'] and 'Guillotière' in r['name'] for r in path['steps']):raise ValueError('Pont de la Guillotière')
        if not any(r['name']=='Rue de la Barre' for r in path['steps']):raise ValueError('Rue de la Barre')
        save(C/('trajet-'+key+'.json'),path)
        result[key]=dict(distance_m=path['distance_m'],roads=len(path['steps']),points=len(path['points']),
                         direction_conflicts=sum(r['direction_conflict'] for r in path['steps']))
    return result

def couverture():
    routes=Routes()
    attrs=proprietes()
    a=axe()
    lines=liste_lignes(a,True)
    roads=sh.STRtree(lines)
    nodes=sh.points(routes.xyz[:,:2])
    cands=sh.STRtree(nodes)
    domain=sh.make_valid(domaine())
    w=interieur(domain,lines)
    is_ext=np.array([p.get('liaison_hors_metropole',False) for p in attrs])
    # Les axes WFS ont retrouvé leur grille de 10 cm après reprojection.
    # Leur emprise peut recouper la limite de quelques centimètres à un angle rasant.
    if np.max(w[is_ext],initial=0.)>.10:raise ValueError('Un raccord externe entre dans le périmètre')
    paved=np.array([p['nature'] not in ('Chemin','Route empierrée') for p in attrs])
    print('Linéaire découpé',round(w.sum()*.001,3),'km dont axes revêtus',round(w[paved].sum()*.001,3),'km',flush=True)
    stats=[]
    for f in sorted(communes(),key=lambda x:x['properties']['nom']):
        props=f['properties']
        geo=sh.make_valid(sh.geometry.shape(f['geometry']))
        sh.prepare(geo)
        ids=roads.query(geo,predicate='intersects')
        count=cands.query(geo,predicate='covers')
        legal=count[routes.central[count]]
        if not len(legal):raise ValueError('Commune sans accès au graphe revêtu '+props['nom'])
        point=geo.centroid
        if not geo.covers(point):point=geo.representative_point()
        center=np.array([point.x,point.y])
        idx=int(legal[np.argmin(np.linalg.norm(routes.xyz[legal,:2]-center,axis=1))])
        m=interieur(geo,lines[ids])
        stats.append(dict(commune=props['nom'],insee=props['insee'],km=round(float(m.sum()/1000),3),
                          km_hors_chemins=round(float(m[paved[ids]].sum()/1000),3),axes=int((m>0).sum()),
                          noeuds=len(count),noeuds_accessibles_aller_retour=len(legal),noeud_test=idx,
                          est_m=float(routes.xyz[idx,0]),nord_m=float(routes.xyz[idx,1]),altitude_m=float(routes.xyz[idx,2])))
    if len(stats)!=58:raise RuntimeError('Inventaire communal incomplet')
    ids=np.array([x['noeud_test'] for x in stats])
    if len(np.unique(ids))!=len(stats):raise ValueError('Nœud de test partagé')
    ds=routes.matrice(ids)
    valid=np.isfinite(ds)&(ds>0)
    if int(valid.sum())!=len(stats)*(len(stats)-1):raise ValueError('Toutes les paires doivent être accessibles')
    csv_local('communes.csv',stats)
    out=[dict(depart=stats[i]['commune'],arrivee=stats[j]['commune'],distance_m=round(float(ds[i,j]),2))
         for i,j in zip(*np.where(valid))]
    csv_local('liaisons-communes.csv',out)
    pairs=[]
    for a0,b0 in [('Lyon','Givors'),('Quincieux','Givors'),('Lyon','Villeurbanne'),('Lyon','Saint-Priest')]:
        start,end=[next(x['noeud_test'] for x in stats if x['commune']==n) for n in (a0,b0)]
        path=routes.itineraire(start,end)
        pairs.append(dict(start=a0,end=b0,distance_m=path['distance_m'],axes=len(path['steps']),
                          external=sum(x['external'] for x in path['steps']),direction_conflicts=sum(x['direction_conflict'] for x in path['steps'])))
    stats=dict(communes=len(stats),routes_between_municipalities=int(valid.sum()),minimum_municipal_arcs=min(x['axes'] for x in stats),
               rounding_overlap_m=round(float(w[is_ext].sum()),4),network_nodes_default=int(routes.central.sum()),clipped_km=round(float(w.sum()/1000),3),
               clipped_paved_km=round(float(w[paved].sum()/1000),3),peripheral_extensions_km=round(float(sh.length(lines[is_ext]).sum()/1000),3),
               examples=pairs,pilot=exemples(routes))
    save(C/'couverture.json',stats)
    print(stats,flush=True)
if __name__=='__main__':couverture()
