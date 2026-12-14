"""Synthetic sections and optional measurements on the 2023 survey cache."""
import pickle
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/geo'))
from facade_balconies import balconies, SCALE, np
from facade_images import MESH
from facade_measure import Bay, View


class BalconyTest(unittest.TestCase):
    def setUp(self):
        self.wall = dict(width=16, base=160, top=176, street=160)
        # Raster extends half a metre to the left of the current wall.
        y,x = np.indices((16*SCALE,17*SCALE), dtype=np.float32)
        self.x, self.y = (x+.5)/SCALE-.5, 16-(y+.5)/SCALE
        plane = .04*self.x-.061*self.y+.37
        self.view = SimpleNamespace(delta=.5,along=1,altitude=16,w=x.shape[1],h=x.shape[0],
                                    depth=plane,mask=np.full_like(x,255,dtype=np.uint8))
        self.rows = [[Bay(x,8.52,1.3,2,.97) for x in (4,7,10)]]

    def project(self, depth=.67, bottom=7.8, top=8.2):
        hit = (self.x>3) & (self.x<11) & (self.y>=bottom) & (self.y<=top)
        self.view.depth[hit] += depth

    def detect(self):
        return balconies({23:(self.view,[])},23,self.wall,self.rows,1)

    def test_tilt_and_frame_conversion(self):
        self.assertEqual(self.detect(),[])
        self.project()
        (x,y,w,d,k), = self.detect()
        self.assertAlmostEqual(x,7,delta=.1)
        self.assertAlmostEqual(y,8,delta=.25)
        self.assertAlmostEqual(d,.67,delta=.04)
        self.assertAlmostEqual(w,8,delta=.4)
        self.assertEqual(k,0)

    def test_shallow_band_and_step(self):
        self.project(.22)
        self.assertEqual(self.detect(),[])
        self.project(-.22)
        self.view.depth[self.y>=7.8] += .71
        self.assertEqual(self.detect(),[])

    def test_no_interpolation_through_obstructions(self):
        self.project()
        self.view.mask[:,(self.x[0]>5.2)&(self.x[0]<8.5)] = 0
        self.assertEqual(self.detect(),[])
        self.view.mask[:] = 255
        self.view.depth[self.y<7.7] = np.nan
        self.assertEqual(self.detect(),[])

    def test_no_inferred_support_or_unregistered_legacy(self):
        self.project()
        for q in self.rows[0][1:]:
            q.code |= 128
        self.assertEqual(self.detect(),[])
        self.rows[0][1].code = 0
        views={18:(SimpleNamespace(),[]),23:(self.view,[])}
        self.assertEqual(balconies(views,18,self.wall,self.rows,1),[])
        views[18][0].registered = True
        self.assertTrue(balconies(views,18,self.wall,self.rows,1))
        self.view.along = .90
        self.assertEqual(self.detect(),[])

    def test_lower_opening_conflict(self):
        self.project()
        self.rows.insert(0,[Bay(5,5,1.6,3.55,.91)])
        self.assertEqual(self.detect(),[])

    def test_awning_and_stacked_parapets(self):
        self.project(.74,3.5,3.9)
        self.rows = [[Bay(x,.15,2.1,3.26,.9,kind=2) for x in (5,9)]]
        self.assertEqual(self.detect()[0][-1],1)
        for h in (8,11):
            self.project(.66,h-.42,h+.42)
            self.rows.append([Bay(x,h+.62,1.3,1.93,.89) for x in (5,9)])
        self.assertEqual([a[-1] for a in self.detect()],[1,2,2])

    @unittest.skipUnless((MESH/'-1.pkl').exists() and (MESH.parent/'depth'/'-1.pkl').exists(),
                         'optional Lyon 2023 photomesh not available')
    def test_measured_double_balconies(self):
        # Independent inspection of two groups of three openings. The
        # centre of this facade has individual ledges and no shared slab.
        key = ('models',4,48)
        photo = pickle.loads((MESH/'-1.pkl').read_bytes())[key]
        depth = pickle.loads((MESH.parent/'depth'/'-1.pkl').read_bytes())[key]
        wall = dict(width=36.945,base=167,top=190.6,street=167.83,
                    origin=(0,0),direction=(1,0))
        view = View(wall,wall,photo,depth)
        rows = [[Bay(x,y,1.1,2,.95) for x in (5.9,7.8,9.7,16.5,20,23.2,25.2,27.1)]
                for y in (10.3,14.1)]
        found = balconies({23:(view,[])},23,wall,rows,1)
        self.assertEqual(len(found),4)
        for (x,y,w,d,k),(a,b) in zip(sorted(found,key=lambda r:(round(r[1]),r[0])),
                                      [(8,9.5),(25,9.5),(8,13.3),(25,13.3)]):
            self.assertAlmostEqual(x,a,delta=1)
            self.assertAlmostEqual(y,b,delta=.4)
            self.assertTrue(5<w<10 and .45<d<.95 and k==0)


if __name__=='__main__':
    unittest.main()
