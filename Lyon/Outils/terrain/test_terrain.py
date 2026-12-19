"""Tests géométriques déterministes sans fournisseur, téléchargement ni moteur de rendu."""
import unittest
import numpy as np

from relief import pattern,topology,Tile
from normales import accumulate,normalize
from falaises import refine,verify,SIDE,BASE
from sources_sol import transition,inside,PILOT,bilinear
from occupation import sector

def plane(x,y):
    return 175.+.003*x+.007*y

class TerrainTest(unittest.TestCase):
    def make(self,size,step):
        xy=pattern(size,step)[0]
        z=plane(*xy.T)
        return Tile(np.column_stack([xy,z]),topology(size,step,z),size,step)

    def test_raccords_grilles(self):
        for size,step in [(250,1),(500,2),(1000,5),(500,5)]:
            with self.subTest(step=step):
                tile=self.make(size,step)
                x,y=tile.vertices[:,:2].T
                for a,b in [(x,y),(y,x)]:
                    for side in [0,size]:
                        np.testing.assert_array_equal(np.sort(b[a==side]),np.arange(size+1))
                n=normalize(accumulate(tile.vertices,tile.faces))
                target=np.array([-.003,-.007,1.])
                np.testing.assert_allclose(n,np.broadcast_to(target/np.linalg.norm(target),n.shape),atol=1e-11)

    def test_interpolation_complete(self):
        rng=np.random.default_rng(42)
        for size,step in [(250,1),(500,2),(1000,5),(500,5)]:
            with self.subTest(step=step):
                tile=self.make(size,step)
                x,y=rng.uniform(0,size,(2,10000))
                np.testing.assert_allclose(tile.at(x,y),plane(x,y),rtol=0,atol=1e-10)
                np.testing.assert_allclose(tile.at(*tile.vertices[:,:2].T),tile.vertices[:,2],rtol=0,atol=1e-10)

    def test_raccords_adaptatifs(self):
        # Cuvette et front synthétiques, sans accès à des rasters.
        class Analytic:
            def heights(self,x,y):
                z=plane(x,y)+20*((x>452)&(x<488)&(y>513)&(y<650))
                return z,np.zeros(len(z),bool),0
        src=Analytic()
        xy=pattern(SIDE,BASE)[0]
        z=src.heights(*xy.T)[0]
        for half in [False,True]:
            with self.subTest(half=half):
                v,f,offset,profile=refine(0,0,z,src,half=half)
                verify(v,f,offset)
                self.assertGreater(profile['extra_vertices'],0)
                np.testing.assert_array_equal(v[:len(xy),2],z)

    def test_ordre_uv_et_hauteur(self):
        x0,y0,x1,y1=PILOT
        np.testing.assert_array_equal(inside(np.array([x0,x0+24,x1]),y0+30),[0,24,0])
        np.testing.assert_allclose(transition(np.array([-12,0,12,24,36.])),[0,0,.5,1,1])
        raster=np.array([[0.,2.],[10.,12.]])
        np.testing.assert_allclose(bilinear(raster,np.array([0.,.5,.75]),np.array([.5,.5,.75])),[5,6,9])

    def test_decoupage_ign(self):
        self.assertEqual(sector([842750,6518750,843000,6519000]),'D069_2023_840_6520_vecto.gpkg')
        self.assertEqual(sector([839000,6519000,840000,6520000]),'D069_2023_830_6520_vecto.gpkg')
        with self.assertRaises(ValueError):
            sector([839500,6519000,840500,6520000])

    def test_pas_incompatible(self):
        for size,step in ((10,0),(7,3),(10,10)):
            with self.assertRaises(ValueError):
                pattern(size,step)

if __name__=='__main__':
    unittest.main(verbosity=2)
