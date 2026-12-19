"""Comparaison d'une livraison WFS avec les repères identifiés visuellement.

La proposition est écrite dans Cache. Les clés locales de la scène, par
exemple ES12, restent attachées à leur GID si le fournisseur trie autrement.
"""
import math,json
from survey import acquisitions,T,O,D,C
from sources import LAYERS,dump
def prepare():
    keys=['dateleve','nbarceaux','idnaturereseau','idnatureaffleurant','identifiant','nom_abri']
    data={name:json.loads((D/(name+'.meta.json')).read_bytes())for name in LAYERS}
    raw={k:[name,gid,float(x+O[0]),float(y+O[1]),{a:p[a]for a in keys if p.get(a) is not None}]
        for k,(name,gid,x,y,p) in acquisitions().items()}
    old=json.loads((T/'reperes.json').read_bytes())['reperes']
    mapgid={(r[0],r[1]):key for key,r in old.items()}
    revised={}
    seen=set(old)
    for k,item in raw.items():
        name,gid=item[:2]
        key=mapgid.get((name,gid))
        if key is None:
            i=1
            while k[:2]+str(i)in seen:i+=1
            key=k[:2]+str(i)
        if key in revised:raise ValueError('GID en double '+key)
        revised[key]=item;seen.add(key)
    diff=dict(retired=sorted(set(old)-set(revised)),added=sorted(set(revised)-set(old)),moved={},properties=[])
    for key in sorted(set(old)&set(revised)):
        before,after=old[key],revised[key]
        displacement=math.dist(before[2:4],after[2:4])
        if displacement>.02:diff['moved'][key]=round(displacement,3)
        if before[4:]!=after[4:]:diff['properties'].append(key)
    provenance=['layer','source','source_url','license','acquired','last_update','sha256','count']
    snapshot=dict(crs='EPSG:2154',cle=['couche','gid','E','N','attributs'],
        sources={k:{a:p[a]for a in provenance}for k,p in data.items()},reperes=revised)
    return snapshot,diff
if __name__=='__main__':
    data,diff=prepare()
    dump(C/'reperes_proposes.json',data)
    dump(C/'reperes_changements.json',diff)
    print({k:len(v)for k,v in diff.items()})
