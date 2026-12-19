"""Index local orienté et parcours de simulation du graphe routier de la Métropole."""
import argparse,json,re
import numpy as np
from manoeuvres import graphe
from scipy.sparse.csgraph import connected_components,dijkstra
from scipy.spatial import cKDTree
from collecte import C,save
from geometrie import write_npz

def charger_ligne(line):
    return json.loads(line.rstrip(b',\n\r'))
def segments(file):
    # Le format JSON reste standard. Les sauts de ligne entre tronçons donnent aussi un index de lecture directe.
    if file.readline().strip()!=b'{"roads":[':raise ValueError('Générer le fichier avec exporter.py')
    while True:
        where=file.tell()
        line=file.readline()
        if line.startswith(b']'):break
        if not line:raise ValueError('Fichier tronqué')
        yield where,charger_ligne(line)
def digest():
    with (C/'reseau.json').open('rb') as src:
        from hashlib import file_digest
        return file_digest(src,'sha256').hexdigest()
def indexer():
    at=[]
    xyz={}
    start=[]
    end=[]
    length=[]
    flags=[]
    with (C/'reseau.json').open('rb') as f:
        for pos,r in segments(f):
            at.append(pos)
            x,y=r['from'],r['to']
            pts=np.array(r['points'])
            if len(pts)<2 or not np.isfinite(pts).all():raise RuntimeError('Géométrie vide')
            d=np.linalg.norm(np.diff(pts,axis=0),axis=1)
            if np.any(d<=.01):raise RuntimeError('Segment dégénéré')
            length.append(float(d.sum()))
            for i,h in ((x,r['points'][0]),(y,r['points'][-1])):
                if xyz.setdefault(i,h)!=h:raise RuntimeError('Rupture du nœud '+str(i))
            start.append(x)
            end.append(y)
            flags.append((r['oneway'],r['toll'],bool(r['private']),r['kind'] in ('Chemin','Route empierrée'),
                          bool(r.get('closure')),bool(r.get('ztl')),bool(r.get('direction_conflict'))))
    coords=np.array([xyz[i] for i in range(len(xyz))])
    write_npz('routeur',at=np.array(at,'i8'),xyz=coords,start=np.array(start,'i4'),end=np.array(end,'i4'),
              length=np.array(length),flags=np.array(flags,'?'),digest=digest())
    print('Index',len(at),'axes et',len(coords),'nœuds sans rupture de profil',flush=True)

class Routes:
    def __init__(self,**options):
        with np.load(C/'routeur.npz',allow_pickle=False) as data:
            if digest()!=str(data['digest']):raise RuntimeError('Régénérer l’index de navigation')
            self.xyz=data['xyz']
            self.length=data['length']
            self.at=data['at']
            turns=json.loads((C/'manoeuvres.json').read_bytes())['turns']
            self.bans={(t['before'],t['after']) for t in turns}
            self.n=len(self.xyz)
            self.net,self.codes,u,v=graphe(data['start'],data['end'],self.length,data['flags'],self.n,turns,**options)
        _,label=connected_components(self.net,connection='strong')
        states=label[2*self.n:]==np.argmax(np.bincount(label[2*self.n:]))
        self.central=(np.bincount(u[states],minlength=self.n)>0)&(np.bincount(v[states],minlength=self.n)>0)
        self.ids=np.flatnonzero(self.central)
        self.tree=cKDTree(self.xyz[self.ids,:2])
    def choisir(self,position,max_m=250.):
        d,k=self.tree.query(position)
        if d>max_m:raise ValueError(f'Le nœud accessible aller-retour le plus proche est à {d:.1f} m.')
        return int(self.ids[k])
    def matrice(self,ids):
        dist=dijkstra(self.net,indices=ids,directed=True)[:,self.n+ids]
        np.fill_diagonal(dist,0.)
        return dist
    def itineraire(self,start,end):
        d,pred=dijkstra(self.net,indices=start,directed=True,return_predecessors=True)
        finish=self.n+int(end)
        if start!=end and not np.isfinite(d[finish]):raise ValueError('Aucune liaison dans les sens autorisés du graphe sélectionné')
        ids=[]
        node=int(pred[finish]) if start!=end else start
        while node!=start:
            if len(ids)>len(self.codes):raise RuntimeError('Prédécesseurs cycliques')
            if node<2*self.n:raise ValueError('Nœud sans prédécesseur')
            code=int(self.codes[node-2*self.n])
            if ids and (code,ids[-1]) in self.bans:raise RuntimeError('Manœuvre interdite')
            ids.append(code)
            node=int(pred[node])
        if start==end:ids=[]
        route=[]
        steps=[]
        with (C/'reseau.json').open('rb') as f:
            for code in reversed(ids):
                i=abs(code)-1
                f.seek(int(self.at[i]))
                r=charger_ligne(f.readline())
                if code<0 and r['oneway']:raise ValueError('Sens interdit')
                points=r['points'] if code>0 else r['points'][::-1]
                if route:
                    if points[0]!=route[-1]:raise ValueError('Interruption du trajet')
                    route.extend(points[1:])
                else:route=points.copy()
                steps.append(dict(id=r['id'],name=r['name'],reverse=bool(code<0),distance_m=round(float(self.length[i]),3),
                                  speed_kmh=r.get('speed_kmh'),toll=r['toll'],tunnel=r['tunnel'],bridge=r['bridge'],
                                  direction_conflict=r.get('direction_conflict',False),external=r.get('external',False)))
        if start==end:route=[self.xyz[start].tolist()]
        return dict(start_node=int(start),end_node=int(end),crs='EPSG:2154',vertical='NGF-IGN69',distance_m=round(float(d[finish]),3) if start!=end else 0.,
                    steps=steps,points=route,usage='Simulation uniquement. Non-communications IGN non exhaustives. Restrictions temporaires incomplètes.')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index',action='store_true')
    parser.add_argument('--depart',nargs=2,type=float,metavar=('EST','NORD'))
    parser.add_argument('--arrivee',nargs=2,type=float,metavar=('EST','NORD'))
    parser.add_argument('--rayon',type=float,default=250.)
    parser.add_argument('--sortie',default='simulation')
    for flag in ('non-revetu','prive','sans-peage','sans-ztl','sans-desaccord'):
        parser.add_argument('--'+flag,action='store_true')
    args=parser.parse_args()
    if args.index:indexer()
    if args.depart is None and args.arrivee is None:
        if not args.index:parser.print_help()
        return
    if args.depart is None or args.arrivee is None:parser.error('Préciser le départ et l’arrivée')
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,60}',args.sortie):parser.error('Nom de sortie invalide')
    routes=Routes(non_revetu=args.non_revetu,prive=args.prive,sans_peage=args.sans_peage,sans_ztl=args.sans_ztl,
                 sans_desaccord=args.sans_desaccord)
    itinerary=routes.itineraire(routes.choisir(args.depart,args.rayon),routes.choisir(args.arrivee,args.rayon))
    path=C/('trajet-'+args.sortie+'.json')
    save(path,itinerary)
    print(path,itinerary['distance_m'],'m,',len(itinerary['steps']),'tronçons')
if __name__=='__main__':main()

