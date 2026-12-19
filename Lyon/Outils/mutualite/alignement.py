"""Ajustement des verticales de murs aux traces PCRS. Pas de modification des données source."""
from structure import *
import copy
from valider import ecarts

def ajuste(data,walls):
    trace=read_pcrs()
    # Les extrémités d'une même verticale sont traitées comme un seul point.
    contraintes={}
    for tag,w in walls.items():
        d,r,n=observe(w,trace)
        if r>.15 or n<25:raise ValueError((tag,r,n))
        for point,delta in zip([w['left'],w['right']],d):
            key=tuple(np.round(point,4))
            contraintes.setdefault(key,[]).append((w['normal'],delta))
    vecteurs={}
    for point,cs in contraintes.items():
        A=np.array([p[0] for p in cs]);b=np.array([p[1] for p in cs])
        v=np.linalg.lstsq(A,b,rcond=.20)[0]
        if np.linalg.norm(v)>1.5:raise ValueError((point,v))
        vecteurs[point]=v
    out=dict(data)
    for id_ in BATIMENTS:
        b=out[id_]=copy.deepcopy(data[id_])
        table={}
        for tag,w in walls.items():
            if w['id']!=id_:continue
            u,v=[vecteurs[tuple(np.round(p,4))] for p in (w['left'],w['right'])]
            for piece in w['pieces']:
                for k in piece['vertices'][:,:2]:
                    fraction=np.clip((k-w['left'])@w['u']/w['length'],0.,1.)
                    table[tuple(np.round(k,4))]=u+fraction*(v-u)
            # La cage d'escalier supérieure a un retrait de quelques décimètres.
            # Conserver ce retrait par rapport au nouveau plan de Montebello.
            if tag=='montebello':
                for k in np.array(b['Wall'][85][0])[:,:2]:
                    fraction=np.clip((k-w['left'])@w['u']/w['length'],0.,1.)
                    table[tuple(np.round(k,4))]=u+fraction*(v-u)
        for cat in ['Roof','Ground','Wall']:
            for rings in b[cat]:
                for ring in rings:
                    for p in ring:
                        q=table.get(tuple(np.round(p[:2],4)))
                        if q is not None:p[:2]=np.round(np.asarray(p[:2])+q,4).tolist()
        emprise=footprint(b)
        prev=footprint(data[id_])
        if not emprise.is_valid or abs(emprise.area/prev.area-1.)>.135:raise ValueError((id_,emprise.area,prev.area))
        roofs=footprint(dict(Ground=[],Roof=b['Roof']))
        if roofs.symmetric_difference(emprise).area>.01:raise ValueError((id_,roofs.symmetric_difference(emprise).area))
    adjusted=wallset(out,FACES)
    # Contrôler le sens des normales et la conservation des mêmes pans/travées.
    for tag,w in adjusted.items():
        if w['normal']@walls[tag]['normal']<.98:raise ValueError(tag)
        if abs(w['length']/walls[tag]['length']-1.)>.185:raise ValueError((tag,w['length']))
    return out,adjusted

if __name__=='__main__':
    data=index();walls=wallset(data,FACES)
    out,updated=ajuste(data,walls)
    for tag,w in updated.items():print(tag,round(walls[tag]['length'],3),round(w['length'],3))
    for k in BATIMENTS:
        for j in BATIMENTS:
            if k>j:print('inter',k,j,round(footprint(out[k]).intersection(footprint(out[j])).area,3))
    for g in (walls,updated):
        measures=ecarts(g)
        print('PCRS',measures['mediane_m'],measures['p95_m'])
