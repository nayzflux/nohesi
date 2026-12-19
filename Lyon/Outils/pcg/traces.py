"""Confronter le journal d'une exécution UE avec les semis prédits par la référence CPU."""
import sys
sys.dont_write_bytecode=True
from verifier import *
import re

PATTERN=re.compile(r'LYON_PCG \| (herbes|massifs) (-?\d+),(-?\d+) a (-?\d+),(-?\d+) = (\d+) points')

@lru_cache(maxsize=24)
def lire_paquet(x,y):
    path=COOKED/f'V_{x}_{y}.bgv'
    if not valid(path):return None
    ax,ay,rec=decode(path.read_bytes())
    if (ax,ay)!=(x,y):raise ValueError('Origine incongrue '+path.name)
    ix=rec['i']%WIDTH;iy=rec['i']//WIDTH
    return rec,ix,iy

@lru_cache(maxsize=1024)
def predire(branche,x0,y0,x1,y1):
    genres=Counter()
    for ax in range((x0//WIDTH)*WIDTH,x1,WIDTH):
        for ay in range((y0//WIDTH)*WIDTH,y1,WIDTH):
            paquet=lire_paquet(ax,ay)
            if paquet is None:continue
            rec,ix,iy=paquet
            sel=(ix>=x0-ax)&(ix<x1-ax)&(iy>=y0-ay)&(iy<y1-ay)
            sel &= np.equal((rec['flags']&32)!=0,branche=='massifs')
            for i in np.flatnonzero(sel):
                row=rec[i]
                for genre,p in grainer(row,int(ix[i])+ax,int(iy[i])+ay):
                    if p is not None:genres[genre]+=1
    return [genres[i] for i in range(4)]

def lire_log(path):
    raw=Path(path).read_bytes()
    if raw[:2] in (b'\xff\xfe',b'\xfe\xff'):return raw.decode('utf-16',errors='replace')
    return raw.decode('utf-8-sig',errors='replace')

def run():
    cli=argparse.ArgumentParser()
    cli.add_argument('journal',nargs='+',type=Path)
    args=cli.parse_args()
    faits=Counter();comptes=Counter();erreurs=[]
    for path in args.journal:
        for m in PATTERN.finditer(lire_log(path)):
            branche=m[1]
            x,y,a,b,n=map(int,m.groups()[1:])
            faits[(branche,x,y,a,b,n)]+=1
    if not faits:raise RuntimeError('Aucune trace -LyonPCGTrace dans le ou les journaux fournis')
    for (branche,x,y,a,b,n),repet in faits.items():
        largeur=32 if branche=='herbes' else 64
        if a-x!=largeur or b-y!=largeur:
            erreurs.append(dict(branche=branche,x=x,y=y,x1=a,y1=b,cause='taille de grille'))
            continue
        modeles=predire(branche,x,y,a,b)
        comptes['branches_'+branche]+=1
        comptes['points_rapportes']+=n
        comptes['repetitions']+=repet-1
        comptes['cellules_peuplees']+=int(n>0)
        if sum(modeles)!=n:
            erreurs.append(dict(branche=branche,x=x,y=y,x1=a,y1=b,ue=n,reference=modeles))
    rapport=dict(**comptes,actives=len(faits),journaux=[str(p) for p in args.journal],erreurs=erreurs)
    print(json.dumps({**rapport,'erreurs':erreurs[:3]},indent=2))
    save(DEST/'traces.json',rapport)
    if erreurs:raise RuntimeError('Divergences à examiner entre le graphe et les données de référence')
    if not comptes['cellules_peuplees']:raise RuntimeError('Seules des zones nues sont visibles dans cette exécution')
if __name__=='__main__':run()
