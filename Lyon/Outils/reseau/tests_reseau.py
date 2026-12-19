"""Tests unitaires, contrôles du graphe publié et de sa navigation."""
import unittest,json
import numpy as np
from scipy.sparse.csgraph import dijkstra
from collecte import C
from geometrie import densifier,noeuds,inclusion
from exporter import dimensions,sens_bus
from profils import enveloppe,laplacien_ouvrage
from manoeuvres import graphe
from navigation import Routes

class Geometrie(unittest.TestCase):
    def test_passage_etage(self):
        # Le croisement au milieu reste disjoint, le vrai carrefour partage un identifiant unique.
        data=[({},np.array([[0,0,10.],[20,0,12.]])),({},np.array([[10,-10,17.],[10,10,19.]])),
              ({},np.array([[20,0,12.],[20,5,12.]]))]
        xyz,b,o=densifier(data)
        nodes,m=noeuds(xyz[:,:2],b)
        self.assertEqual(len(nodes),5)
        self.assertEqual(m[b[1]-1],m[b[2]])
        self.assertEqual(len(set(m[b[0]:b[1]])&set(m[b[1]:b[2]])),0)
        self.assertEqual(int(o.sum()),6)
    def test_ordre_identifiants(self):
        xy=np.array([[4,5],[6,7],[1,1],[4,5]])
        nodes,m=noeuds(xy,np.array([0,2,4]),1)
        np.testing.assert_array_equal(nodes[:2],xy[:2])
        self.assertEqual(m[0],m[3])
    def test_interpolation_ouvrage(self):
        m=np.array([0,1,1,3,2,2,4])
        ds=np.array([5,0,10,30,0,5,0],float)
        z=np.array([149.,150.,350.,422.,375.,158.,159.])
        levels=np.array([0,0,-1,-1,-1,0,0])
        r=laplacien_ouvrage(m,ds,z,np.ones(7),levels,np.full(7,np.nan))
        np.testing.assert_allclose(r,[150,152,158],atol=1e-8)
    def test_pente(self):
        u=np.array([0,1,2,1])
        v=np.array([1,2,3,4])
        bounds=np.ones(4)*.5
        z=enveloppe(np.array([167.,167.,175.,167.,168.]),u,v,bounds)
        self.assertLessEqual(np.max(abs(z[u]-z[v])),.500001)
    def test_droits(self):
        p=dict(etat_de_l_objet='En service',nature='Route à 1 chaussée',sens_de_circulation='Double sens',acces_vehicule_leger='Libre')
        self.assertEqual(inclusion(p),'inclus')
        for restriction in ('Physiquement impossible','Restreint aux ayants droit'):
            self.assertNotEqual(inclusion({**p,'acces_vehicule_leger':restriction}),'inclus')
        self.assertNotEqual(inclusion({**p,'etat_de_l_objet':'En projet'}),'inclus')
    def test_largeurs(self):
        p=dict(nature='Route à 1 chaussée',nombre_de_voies=2,largeur_de_chaussee=85,sens_de_circulation='Sens inverse',reserve_aux_bus='Sens direct')
        width,n,source=dimensions(p,None)
        self.assertLess(width,10.)
        self.assertEqual(source,'estime_voies')
        self.assertEqual(sens_bus(p),'backward')
        self.assertEqual(dimensions(p,dict(direction_ok=True,lanes=2,width_driven=5.8,width_total=8.1))[0],5.8)

class Direction(unittest.TestCase):
    def test_interdiction_et_bretelle_parallele(self):
        # Deux arcs 0->1, le plus court ne donne pas accès à la sortie 2.
        u=np.array([0,0,1,1,3])
        v=np.array([1,1,2,3,2])
        lengths=np.array([3.,8.,5.,8.,12.])
        flags=np.zeros((len(u),7),bool);flags[:,0]=True
        G,_,_,_=graphe(u,v,lengths,flags,4,[dict(before=1,after=3)])
        dist=dijkstra(G,indices=0)
        self.assertEqual(dist[4+2],13.)
        self.assertFalse(np.isfinite(dijkstra(G,indices=2)[4]))
    def test_demi_tour(self):
        u=np.array([0,1,2])
        v=np.array([1,2,3])
        flags=np.zeros((3,7),bool)
        G,codes,_,_=graphe(u,v,np.ones(3),flags,4,[])
        ix={int(code):8+i for i,code in enumerate(codes)}
        self.assertNotIn(ix[-1],G.getrow(ix[1]).indices)
        self.assertIn(ix[-3],G.getrow(ix[3]).indices)
    def test_filtre(self):
        u=np.array([0,1,2])
        v=np.array([1,2,3])
        flags=np.zeros((3,7),bool)
        flags[1,2]=True
        G,_,_,_=graphe(u,v,np.ones(3),flags,4,[])
        self.assertFalse(np.isfinite(dijkstra(G,indices=0)[7]))
        G,_,_,_=graphe(u,v,np.ones(3),flags,4,[],prive=True)
        self.assertEqual(dijkstra(G,indices=0)[7],3.)

class Livraison(unittest.TestCase):
    def test_aller_retour(self):
        r=Routes()
        a=r.choisir([842500.,6519260.])
        b=r.choisir([843340.,6518980.])
        for i,j in ((a,b),(b,a)):
            path=r.itineraire(i,j)
            self.assertGreater(path['distance_m'],800.)
            self.assertLess(path['distance_m'],4000.)
            self.assertEqual(path['points'][0],r.xyz[i].tolist())
            self.assertEqual(path['points'][-1],r.xyz[j].tolist())
            self.assertTrue(any(x['bridge'] and 'Guillotière' in x['name'] for x in path['steps']))
        self.assertEqual(r.itineraire(a,a)['distance_m'],0.)
    def test_interdictions_publiees(self):
        r=Routes()
        idx={int(code):2*r.n+i for i,code in enumerate(r.codes)}
        count=0
        for before,after in r.bans:
            if before in idx and after in idx:
                count+=1
                self.assertNotIn(idx[after],r.net.getrow(idx[before]).indices)
        self.assertGreater(count,300)
    def test_territoire(self):
        stats=json.loads((C/'couverture.json').read_bytes())
        self.assertEqual(stats['routes_between_municipalities'],3306)
        self.assertGreater(stats['clipped_km'],5000.)
        cross=json.loads((C/'statistiques-croisements.json').read_bytes())
        self.assertEqual(cross['inverted'],0)
        self.assertEqual(cross['below_250cm'],0)
if __name__=='__main__':unittest.main(verbosity=2)

