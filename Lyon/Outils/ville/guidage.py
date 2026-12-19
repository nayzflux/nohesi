"""Publie les transitions routières autorisées et leurs polylignes pour le jeu."""
import csv, json, struct, sys
import numpy as np
from scipy.sparse.csgraph import connected_components
import shapely as sh
from repere import ROOT, GAME, ue, publier

sys.modules.pop("collecte",None)
sys.path.insert(0,str(ROOT/'Outils/reseau'))
from navigation import Routes, segments

def exporter():
    base=ROOT/'Cache/reseau'
    routes=Routes()
    graph=routes.net[2*routes.n:,2*routes.n:].tocsr()
    _,labels=connected_components(graph,connection='strong')
    ok=labels==np.argmax(np.bincount(labels))
    codes=routes.codes[ok]
    turns=graph[ok][:,ok].tocsr()
    assert np.all(np.diff(turns.indptr)>0)
    # Même table de noms que le plan, dans l'ordre de la source IGN.
    data=(GAME/'plan.pln').read_bytes()
    magic,nb,ne,nt,nc=struct.unpack_from('<4sIIII',data)
    assert magic==b'PLN2'
    noms={s:i for i,s in enumerate(data[-nt:].decode().split('\n'))}
    lignes=[]
    with (base/'reseau.json').open('rb') as f:
        for _,r in segments(f):
            pts=ue(r['points'])
            xy=np.asarray(sh.simplify(sh.LineString(pts),.60,preserve_topology=False).coords)
            if len(xy)<2:xy=pts
            lignes.append((xy,noms[r['name'] or '']))
    xyz=[];pos=0;arcs=[]
    for j,c in enumerate(codes):
        pts,nom=lignes[abs(c)-1]
        xyz.append(pts if c>0 else pts[::-1])
        arcs.append((pos,len(pts),turns.indptr[j],turns.indptr[j+1],nom))
        pos+=len(pts)
    out=struct.pack('<4sIII',b'NAV1',len(arcs),pos,turns.nnz)
    out+=np.asarray(arcs,'<i4').tobytes()+np.vstack(xyz).astype('<f4').tobytes()+turns.indices.astype('<i4').tobytes()
    p=GAME/'guidage.nav';tmp=p.with_suffix('.partial');tmp.write_bytes(out);publier(tmp,p)
    with (base/'communes.csv').open(encoding='utf-8-sig') as source:
        lieux=[dict(nom=r['commune'],x=float(r['est_m'])-843000,y=6519000-float(r['nord_m'])) for r in csv.DictReader(source,delimiter=';')]
    p=GAME/'communes.json';tmp=p.with_suffix('.partial');tmp.write_text(json.dumps(lieux,ensure_ascii=False),encoding='utf-8');publier(tmp,p)
    print(len(arcs),'arcs',turns.nnz,'transitions',len(lieux),'communes',len(out),'octets')
if __name__=='__main__':exporter()
