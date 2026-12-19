"""Prépare le calque témoin métropolitain, totalement séparé des surfaces de jeu."""
import argparse,sys,time,json
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from repere import ue,C,D,Geodesie,readmesh,GAME
from assembler import ecrire,lire,bounds
from photo import prepare,decode

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--stage',type=int,default=4)
    parser.add_argument('--rayon',type=float,default=2900.)
    parser.add_argument('--force',action='store_true')
    opt=parser.parse_args()
    geo=Geodesie()
    plan=lire(C/('plan%d.json'%opt.stage))
    out=GAME/'photo.json'
    groups=defaultdict(list)
    if out.exists() and not opt.force:
        for i in lire(out)['lots']:groups[i['n']].append(i)
    child=Counter(q['parent'] for q in plan)
    result=[]
    failed=[]
    total=Counter()
    for item in sorted(plan,key=lambda q:(q['r'],q['d'])):
        uri=item['uri']
        if item['r']>opt.rayon or item['d']<4:continue
        src=D/uri
        if not src.is_file():continue
        if uri in groups and all((GAME/i['f']).exists() and src.stat().st_mtime_ns==i.get('version') for i in groups[uri]):
            result+=groups[uri];continue
        try:
            for i,(p,t,uv,n,img) in enumerate(decode(src.read_bytes(),geo)):
                target=GAME/'photo'/src.parent.name/(src.stem+'_'+str(i)+'.riv')
                if not prepare(p,t,uv,n,img,target):continue
                total[item['d']]+=1
                result.append({'f':target.relative_to(GAME).as_posix(),'m':'photo','r':'temoin','b':bounds(ue(p)),'v':len(p),'t':len(t),
                    'p':item['parent'],'n':uri,'d':item['d'],'c':child.get(uri,0),'version':src.stat().st_mtime_ns})
        except (AssertionError,ValueError,KeyError,IndexError) as err:
            failed.append((uri,repr(err)))
        if len(result)%250==0:print(len(result),'tuiles',dict(total),len(failed),'échecs',flush=True)
    ecrire(C/'temoin-erreurs.json',failed)
    print(len(result),'maillages',sum(q['t'] for q in result),'triangles de référence,',len(failed),'échecs',failed[:2])
    if not result:raise RuntimeError('Aucune tuile témoin valide')
    ecrire(out,{'couche':'photo','format':'RIV2','lots':result})
if __name__=='__main__':main()
