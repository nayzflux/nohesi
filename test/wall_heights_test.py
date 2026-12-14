import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from wall_heights import RETURN, fit, np, supports_link, join_faces, covered_banks


def returns():
    # A battered limestone face misclassified as medium vegetation. It
    # follows a 10% grade and has a thick, continuous cap at 4.1 m.
    points = []
    for u in range(10,250,10):
        base = 205+(u+.5)/256*.5
        for y in np.arange(.45,3.98,.16):
            points.append((u,round(5*y),round((base+y)*100),128+4))
        for v in range(3,38,3):
            points.append((u,v,round((base+4.1)*100),128+4))
    return np.array(points,dtype=RETURN)


class Masonry(unittest.TestCase):
    def test_solid_despite_las_vegetation_class(self):
        strong,_,cap = fit(returns(),np.array([205.,205.5]),5)
        self.assertTrue(strong)
        np.testing.assert_allclose(cap,[209.1,209.6],atol=.06)

    def test_partial_canopy_on_recorded_masonry_needs_independent_returns(self):
        samples = returns()
        samples['kind'][np.arange(len(samples))%3!=0] = 4
        foot = np.array([205.,205.5])
        self.assertIsNone(fit(samples,foot,5))
        strong,_,cap = fit(samples,foot,5,canopy=True)
        self.assertTrue(strong)
        np.testing.assert_allclose(cap,[209.1,209.6],atol=.06)
        samples['kind'] = 4
        self.assertIsNone(fit(samples,foot,5,canopy=True))

    def test_trunk_roof_hedge_and_overhang_are_not_walls(self):
        samples = returns()
        for label in ('trunk','roof','hedge','overhang','gate'):
            raw = samples.copy()
            if label == 'trunk':
                raw['u'] = 122
            if label == 'roof':
                raw['kind'] = 128+6
            if label == 'hedge':
                raw['v'] = np.random.default_rng(42).integers(-70,71,len(raw))
            if label == 'overhang':
                raw = raw[raw['z']>20900]
            if label == 'gate':
                raw = raw[(raw['u']<24)|(raw['u']>228)]
            self.assertIsNone(fit(raw,np.array([205.,205.5]),5),label)
            self.assertIsNone(fit(raw,np.array([205.,205.5]),5,canopy=True),label)

    def test_never_interpolate_across_missing_geometry_or_without_plane_returns(self):
        raw = returns()
        self.assertTrue(supports_link(raw,np.array([209.1,209.6])))
        self.assertFalse(supports_link(raw[raw['z']>20900],np.array([209.1,209.6])))
        lines = np.array([[[-4.,0.],[0.,0.]],[[0.,0.],[5.,0.]],[[5.,0.],[10.,0.]]])
        caps = {0:np.array([208.7,209.1]),2:np.array([209.6,210.1])}
        strips = {i:raw for i in range(3)}
        def links(excluded=()):
            return join_faces(lines,caps,{0,2},strips,excluded)[1]
        self.assertEqual(links(),1)
        self.assertEqual(links({1}),0)
        lines[2,0,0] += .4
        self.assertEqual(links(),0)

    def test_occluded_bank_keeps_its_opening_and_needs_two_anchors(self):
        samples = returns()
        samples['kind'] = 4
        samples = samples[samples['z']>20900]
        lines = np.array([[[-4.,0.],[0.,0.]],[[0.,0.],[5.,0.]],[[6.,0.],[10.,0.]]])
        initial = lines.copy()
        caps = {0:np.array([208.7,209.1]),2:np.array([209.6,210.1])}
        rows = np.zeros((3,11))
        rows[1,[1,2,6,10]] = [1,1,206.5,207.]
        def measure():
            return covered_banks(lines,rows,np.arange(3),caps,{1:samples},set())
        np.testing.assert_allclose(measure()[1],[209.1,209.6],atol=.12)
        np.testing.assert_array_equal(initial,lines)
        samples['kind'] = 6
        self.assertFalse(measure())
        samples['kind'] = 4
        del caps[2]
        self.assertFalse(measure())


if __name__ == '__main__':
    unittest.main()
