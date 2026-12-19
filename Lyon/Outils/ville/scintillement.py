"""Mesure la dispersion lumineuse d'une suite de vues UE du même point fixe, sans retoucher les images."""
from pathlib import Path
import cv2 as cv
import numpy as np
import sys,json,re,collections
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[2]
def comparer(dossier,nom):
    groupes=collections.defaultdict(list)
    for p in sorted(dossier.glob(nom+'-*.png')):
        suffixe=p.stem[len(nom)+1:]
        if not re.search(r'\d+$',suffixe):continue
        groupes[re.sub(r'\d+$','',suffixe)].append(p)
    result={}
    for k,fichiers in groupes.items():
        if len(fichiers)<3:continue
        images=np.array([cv.imread(str(p),cv.IMREAD_GRAYSCALE) for p in fichiers],dtype='f4')
        # Ignorer la stabilisation de l'exposition et du filtre temporel.
        if len(images)>4:images=images[1:]
        h,w=images.shape[1:]
        ecart=np.ptp(images,axis=0)
        sigma=np.std(images,axis=0)
        def indice(region):
            a=sigma[region];b=ecart[region]
            return dict(ecart_moyen=round(float(a.mean()),3),p99=round(float(np.percentile(a,99)),2),
                    ecart_16=int((b>=16).sum()),ecart_32=int((b>=32).sum()),pixels=int(a.size))
        # Le reflet spéculaire de l'eau est animé. Mesurer la berge dans la vue Quai.
        lignes=int(510*h/900) if k.startswith('Quai') else h
        stats=indice(np.s_[:lignes,:])
        points=np.nonzero(ecart[:lignes]>=24)
        zones=collections.Counter(zip((points[1]//64).tolist(),(points[0]//64).tolist()))
        stats['zones']=[(x*64,y*64,n) for (x,y),n in zones.most_common(7)]
        if k.startswith('Pont'):
            for tag,(x,y,xx,yy) in {'gardecorps':(1100,300,1600,452),'auto':(600,452,1000,796),'arbres':(0,170,594,290),'asphalte':(345,355,600,744),'facade':(844,174,1340,290)}.items():
                stats[tag]=indice(np.s_[int(y*h/900):int(yy*h/900),int(x*w/1600):int(xx*w/1600)])
        print(nom,k,'σ moy.',stats['ecart_moyen'],'p99',stats['p99'],'δ≥16',stats['ecart_16'],'δ≥32',stats['ecart_32'],'zones',stats['zones'][:3])
        result[k]=stats
    dest=root/'Cache/ville'/('scintillement-'+nom+'.json')
    dest.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':
    import argparse
    options=argparse.ArgumentParser(description=__doc__)
    options.add_argument("series",nargs="+",help="Préfixes des captures à mesurer")
    options.add_argument("--labo",action="store_true",help="Utiliser les vues du laboratoire de conduite")
    args=options.parse_args()
    chemin=(root/'Cache/Essais-Conduite' if args.labo else root)/'Jeu/Saved/Lyon'
    for k in args.series:
        if not re.fullmatch(r'[A-Za-z0-9_-]+',k):options.error("Nom de série incorrect")
        if not any(chemin.glob(k+'-*.png')):options.error("Aucune vue trouvée pour "+k)
        comparer(chemin,k)
