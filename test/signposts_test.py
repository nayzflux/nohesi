"""Pure-math checks. Run with python test/signposts_test.py from repo root."""
import math
import sys
import unittest

sys.path.insert(0,'scripts/geo')
from signposts import fit
from signposts_panoramax import observations


def sight(x,z,sign=(4,-12)):
    dx,dz=sign[0]-x,sign[1]-z
    angle=math.degrees(math.atan2(dx,-dz))
    size=math.degrees(.75/math.hypot(dx,dz))
    return ['AB4',2025,x,z,angle,size,size,0,.99,.81,4]


class SignFit(unittest.TestCase):
    def test_intersection(self):
        hits=list(fit([sight(-3,1),sight(7,2),sight(2,-2)]))
        self.assertEqual(len(hits),1)
        code,x,z,_,n,err=hits[0][:6]
        self.assertEqual((code,x,z,n,err),('AB4',4,-12,3,0))

    def test_no_single_or_parallel_observation(self):
        a,b=sight(1,1),sight(8,2)
        self.assertEqual(list(fit([a,b,a,b])),[])
        self.assertEqual(list(fit([sight(4,z) for z in range(-2,8)])),[])
        low=sight(-3,1)
        low[8]=.61
        self.assertEqual(list(fit([a,b,low])),[])

    def test_pixel_angles_and_metadata(self):
        props={'view:azimuth':350,'datetime':'2025-01-01',
               'pers:interior_orientation':{'field_of_view':360,'sensor_array_dimensions':[3600,1800]},
               'annotations':[{'semantics':[{'key':'osm|traffic_sign','value':'FR:B1'}],
                               'shape':{'type':'Polygon','coordinates':[[[1980,880],[2020,920]]]}}]}
        row={'properties':props,'geometry':{'coordinates':[4.83365,45.7578]}}
        self.assertEqual(list(observations(row))[0][:8],['B1',2025,0,0,10,4,4,0])
        props['pers:interior_orientation']['field_of_view']=90
        self.assertEqual(list(observations(row)),[])


if __name__=='__main__':
    unittest.main()
