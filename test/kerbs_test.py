"""Synthetic cross sections. No network, LiDAR or production map needed."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from lyon_kerbs import np, measure, profile, stacked


def sections():
    r = np.zeros((2,26))
    r[:,0] = [0,10]
    r[:,3] = [10,20]
    r[:,[2,5]] = 170
    r[:,6:8] = 3
    r[:,15] = 10
    r[:,18:22] = 2
    r[:,25] = 2
    return r


def lines(*values):
    pts = np.array([[x,z,h] for z,h in values for x in (21,-1)],float)
    return pts, np.arange(0,len(pts),2)


class TestKerbs(unittest.TestCase):
    def test_reverse_digitization_and_facades(self):
        r = sections()
        d, src = measure(r, np.zeros(2,bool),
                         [lines((-2.7,170),(2.7,170)),lines((-4.6,170),(5.2,170))])
        change, paired, outer = profile(r,np.arange(2),d)
        self.assertTrue(paired.all() and outer.all())
        self.assertEqual(change.tolist(),[[-30,-10,50]])
        self.assertTrue((src[:,:,1]==4).all())

    def test_no_invented_width_from_one_side_or_one_section(self):
        r = sections()
        d,_ = measure(r, np.zeros(2,bool),[lines((-2.8,170),(2.8,170))])
        d[0,0] = np.nan
        self.assertFalse(profile(r,np.arange(2),d)[0].any())
        d[0,0,0,0] = -.2
        self.assertFalse(profile(r,np.arange(2),d)[0].any())

    def test_conflicting_deck_or_unknown_z(self):
        r = sections()
        over = r.copy()
        over[:,[2,5]] += 5
        mixed = stacked(np.vstack([r,over]),np.arange(2))
        self.assertTrue(mixed.all())
        d,_ = measure(r,mixed,[lines((-2.8,0),(2.8,175))])
        self.assertTrue(np.isnan(d).all())
        d,_ = measure(r,np.zeros(2,bool),[lines((-2.8,0),(2.8,175))])
        self.assertTrue(np.isfinite(d[:,0,0]).all())
        self.assertTrue(np.isnan(d[:,1,0]).all())

    def test_no_stitch_between_intersecting_routes(self):
        r = sections()
        r[1,12] = 1
        d,_ = measure(r,np.zeros(2,bool),[lines((-2.7,170),(2.7,170))])
        self.assertFalse(profile(r,np.arange(2),d)[0].any())


if __name__ == '__main__':
    unittest.main()
