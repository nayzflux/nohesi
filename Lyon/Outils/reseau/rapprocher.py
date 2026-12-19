"""Rapprochement prudent des axes homogènes IGN et des sections de chaussée Grand Lyon."""
from collections import Counter
import gzip,json,re,unicodedata
import numpy as np
import shapely as sh
from collecte import C,atomic,save
from chaussees import pvo
from geometrie import axe,proprietes,liste_lignes

def norm(s):
    if not s:return ''
    return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())

def noms_ign(p):
    return [p[k] for k in ('nom_voie_ban_gauche','nom_voie_ban_droite','nom_collaboratif_gauche','nom_collaboratif_droite',
                            'cpx_toponyme_route_nommee','cpx_numero') if p[k] and p[k].strip()]

def apparier(lines,props,other,oprops):
    # Trois témoins, dont la projection du milieu. Éviter les captures sur un simple croisement.
    starts=sh.line_interpolate_point(lines,.15,normalized=True)
    mid=sh.line_interpolate_point(lines,.5,normalized=True)
    ends=sh.line_interpolate_point(lines,.85,normalized=True)
    il,jl=sh.STRtree(other).query(mid,predicate='dwithin',distance=9.)
    length=sh.length(lines)[il]
    ref=other[jl]
    t0=sh.line_locate_point(ref,starts[il])
    t1=sh.line_locate_point(ref,ends[il])
    a=sh.get_coordinates(starts[il])
    b=sh.get_coordinates(ends[il])
    c=sh.get_coordinates(sh.line_interpolate_point(ref,t0))
    d=sh.get_coordinates(sh.line_interpolate_point(ref,t1))
    first=b-a
    second=d-c
    dot=np.sum(first*second,axis=1)
    align=dot/np.maximum(np.linalg.norm(first,axis=1)*np.linalg.norm(second,axis=1),.01)
    middle=sh.distance(mid[il],ref)
    offset=np.minimum(sh.distance(starts[il],ref),sh.distance(ends[il],ref))
    support=abs(t1-t0)/np.maximum(length*.7,.05)
    possible=(align>.83)&(support>.39)&(support<1.6)&(offset<9.)&(length>2.)
    names=[{norm(s) for s in noms_ign(p)} for p in props]
    local=[{norm(p[k]) for k in ('nomvoie1','nomvoie2','denominationroutiere') if p.get(k)} for p in oprops]
    cand={}
    for k in np.flatnonzero(possible):
        i,j=int(il[k]),int(jl[k])
        matched=bool(names[i]&local[j])
        dist=middle[k]*.68+offset[k]*.32
        if not matched:
            if names[i] and local[j] and dist>2.:continue
            if middle[k]>4. or dist>3.5 or support[k]<.50 or align[k]<.925:continue
        if matched and (dist>8. or middle[k]>8.5):continue
        score=dist+3.*abs(support[k]-1.)+8.*(1.-align[k])-(2. if matched else 0.)
        direct=t1[k]>t0[k]
        direction=oprops[j]['senscirculation']
        conform=direction=='Conforme' and direct or direction=='Inverse' and not direct
        same_direction=direction=='Double' if props[i]['sens_de_circulation']=='Double sens' else conform
        if not same_direction:score+=1.75
        cand.setdefault(i,[]).append((float(score),j,bool(matched),float(dist),bool(same_direction),bool(direct)))
    closest=[]
    for i in range(len(props)):
        if i not in cand:closest.append(None);continue
        ranked=sorted(cand[i])
        score,j,matched,dist,ok,direct=ranked[0]
        if len(ranked)>1 and ranked[1][0]<score+.65 and oprops[j]['codetroncon']!=oprops[ranked[1][1]]['codetroncon']:
            closest.append(None)
            continue
        p=oprops[j]
        closest.append(dict(code=p['codetroncon'],nom=p['nomvoie1'],name_match=matched,dist=round(dist,3),direction_ok=ok,
                            aligned=direct,width_total=p['largeurchaussee'],width_driven=p['largeurcirculeechaussee'],
                            lanes=p['nombrevoies'],speed=int(p['limitationvitesse']) if p['limitationvitesse'] else None,
                            bus=p['nbvoiescouloirbus'],surface=p['revetementchaussee'],ztl=p['ztl'],zfe=p['zfe'],
                            direction=p['senscirculation'],sidewalk_l=p['largeurtrottoirgauche' if direct else 'largeurtrottoirdroit'],
                            sidewalk_r=p['largeurtrottoirdroit' if direct else 'largeurtrottoirgauche']))
    return closest

def rapprochement():
    props=proprietes()
    lines=liste_lignes(axe(),True)
    pvo_rows=list(pvo())
    other=sh.from_geojson([json.dumps(p['geometry']) for p in pvo_rows])
    matches=apparier(lines,props,other,[p['properties'] for p in pvo_rows])
    good=[x for x in matches if x]
    dist=[x['dist'] for x in good]
    stats=dict(axes=len(props),pvo=len(other),matched=len(good),known_pvo=len(set(x['code'] for x in good)),name_matches=sum(x['name_match'] for x in good),
               direction_conflicts=sum(not x['direction_ok'] for x in good),distance_mediane_m=round(float(np.median(dist)),3),
               distance_p95_m=round(float(np.percentile(dist,95)),3))
    print(stats,flush=True)
    save(C/'statistiques-pvo.json',stats)
    atomic(C/'pvo.json.gz',gzip.compress(json.dumps(matches,ensure_ascii=False,separators=(',',':')).encode(),compresslevel=3,mtime=0))

def appariements():
    return json.loads(gzip.decompress((C/'pvo.json.gz').read_bytes()))
if __name__=='__main__':rapprochement()

