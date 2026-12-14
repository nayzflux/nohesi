"""Small synthetic checks, no disk cache or WFS required."""
from collections import Counter
import unittest

from overhang_edges import eaves
from overhang_fit import validate, match, Patch, np
from overhang_balconies import find, crests, cv


class OverhangTests(unittest.TestCase):
    def test_only_shared_eave_not_ridge(self):
        vs = np.array([[0,205,0],[6,205,0],[6,207,4],[0,207,4],[0,199,0],[6,199,0]],'d')
        f = [('R',[[0,1,2,3]]),('W',[[1,0,4,5]])]
        result = np.array(list(eaves(vs,f)))
        self.assertEqual(len(result),1)
        p,axis,n = np.array([0,0]),np.array([1,0]),np.array([0,-1])
        a,b,slope,*_ = match(result,[0],p,axis,n,6,205)
        self.assertEqual((a,b,slope),(0,6,.5))
        self.assertIsNone(match(result,[0],p,axis,-n,6,205))
        self.assertIsNone(match(result,[0],p,axis,n,6,207))
        self.assertIsNone(match(result,[0],p+.2*n,axis,n,6,205))

    def test_absence_is_not_ground(self):
        patch = Patch(np.array([[0,0],[6,0]]),.25,pad=2)
        data = np.zeros(patch.shape,'uint16')
        data[:9] = 20500
        def verify(outside):
            return validate(patch,data,lambda pts:np.full(len(pts),outside),np.array([0,0]),
                            np.array([1,0]),np.array([0,1]),0,6,205,0)
        self.assertIsNone(verify(0))
        self.assertIsNone(verify(205))
        audit = verify(196)
        self.assertTrue(audit['both']==audit['reserved']>0)
        data[10:]=20500
        self.assertIsNone(verify(196))

    def test_private_decks_require_visible_shoulders_and_measured_doors(self):
        mm = np.full((216,96),32768,'uint16')
        for r in [75,117]:
            mm[r:r+5,36:60]+=650
        profiles = list(crests(cv.imencode('.png',mm)[1],0,1,18))
        self.assertEqual(len(profiles),2)
        windows = [(x,y+.2,1.20,1.9,0) for x,y,w,d in profiles]
        def detect(bays,prior=[]):
            return find(profiles,bays,prior,8,0,18,Counter())
        self.assertEqual(len(detect(windows)),2)
        self.assertFalse(detect(windows[:1]))
        self.assertFalse(detect(windows,[windows[0][:3]]))
        self.assertFalse(detect([(*q[:4],128) for q in windows]))
        mm[:,0:36] = 0
        self.assertFalse(list(crests(cv.imencode('.png',mm)[1],0,1,18)))


if __name__=='__main__':
    unittest.main()
