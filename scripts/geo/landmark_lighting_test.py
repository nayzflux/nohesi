"""Run with python -B scripts/geo/landmark_lighting_test.py. Offline."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import base64
import struct
import zlib
from landmark_model import np,levels,remember,encode,style_surface
from landmark_lighting_check import compare


class TestLightMask(unittest.TestCase):
    def wall(self):
        shape=(52,36)
        wall=SimpleNamespace(paint=np.full(shape,10,'u1'),step=.12,
                             origin=np.array([0,5,0]),rot=np.eye(3),ground=0.,
                             mask=np.ones(shape,bool),bands=np.ones(shape),
                             use=np.ones(shape,bool),finish='chalk')
        wall.position=lambda p,z:np.r_[p*wall.step,z]+wall.origin
        return wall

    def test_mask(self):
        w=self.wall()
        w.mask[:,19:]=False
        remember(w,np.full_like(w.paint,2))
        w.paint[:10]=4
        before=w.paint.copy()
        encode(w)
        np.testing.assert_array_equal(w.paint&63,before)
        self.assertFalse((w.paint[:10]>=64).any())
        self.assertFalse((w.paint[:,19:]>=64).any())
        self.assertTrue((w.paint[10:,:19]>>6==2).all())

    def test_arch(self):
        # Compare actual atlas fill against the final net shape of a
        # transom, double jambs, stone borders and curved arch.
        w=self.wall()
        with patch('landmark_model.levels',return_value=2):
            style_surface(w,44,[(8,7,17,31,1,.15)])
        before=w.paint.copy()
        encode(w)
        np.testing.assert_array_equal(w.paint&63,before)
        self.assertTrue((w.paint>=64).any())
        np.testing.assert_array_equal(w.paint>=64,before==6)
        self.assertFalse((w.paint[:29,16]>=64).any())

    def test_panel(self):
        w=self.wall()
        w.finish='glass'
        style_surface(w,69,[])
        before=w.paint.copy()
        encode(w)
        self.assertTrue((w.paint>=64).any())
        self.assertTrue(np.isin(before[w.paint>=64],[26,27]).all())
        self.assertFalse((w.paint[before==25]>=64).any())

    def test_occupancy(self):
        i,j=np.indices((40,200))
        energy=levels(i,j,700)
        self.assertGreater((energy>0).mean(),.2)
        self.assertLess((energy>0).mean(),.6)
        np.testing.assert_array_equal(energy,levels(i+.98,j+.997,700))

    def test_change_detection(self):
        def packet(ink,shell=2):
            data=struct.pack('<HHHHB',1,1,1,1,shell)+bytes([ink])
            return base64.b64encode(zlib.compress(data))
        with self.assertRaisesRegex(ValueError,'geometry or UVs changed'):
            compare(42,packet(6),packet(6,3))
        with self.assertRaisesRegex(ValueError,'colours changed'):
            compare(42,packet(6),packet(7))
        with self.assertRaisesRegex(ValueError,'unexpected emissive'):
            compare(42,packet(11),packet(75))


if __name__=='__main__':unittest.main()
