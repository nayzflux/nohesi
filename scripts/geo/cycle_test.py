"""Directional and grade guards for the cycle compiler, no download needed."""
import unittest
from cycle_survey import geo, lanes, match, municipal, np, tags
from lyon_profiles import metric


class CycleTests(unittest.TestCase):
    def setUp(self):
        self.p = dict(types=['lane'], reverse=False, both=False, two=False)

    def test_reverse_digitization_swaps_sides(self):
        p = tags({'cycleway:right':'lane','cycleway:left':'separate'})
        self.assertEqual(lanes(self.p,False,p,False),[None,'lane'])
        self.assertEqual(lanes(self.p,False,p,True),['lane',None])

    def test_protected_track_does_not_invent_a_vehicle_lane(self):
        p = tags({'cycleway:both':'track'})
        self.assertEqual(lanes(self.p,True,p,False),[None,None])
        self.assertEqual(lanes(dict(self.p,types=['track']),True,None,False),[None,None])

    def test_contraflow_and_access(self):
        p = dict(self.p,types=['shared'],reverse=True)
        self.assertEqual(lanes(p,True,None,False),['shared',None])
        self.assertEqual(lanes(p,False,None,False),[None,None])
        for h in [{'oneway:bicycle':'yes'},{'bicycle':'no'},{'bicycle':'dismount'}]:
            self.assertEqual(lanes(p,True,tags(h),False),[None,None])

    def test_unilateral_unknown_side_skipped(self):
        self.assertEqual(lanes(self.p,False,None,False),[None,None])
        self.assertEqual(lanes(dict(self.p,both=True),False,None,False),['lane','lane'])
        self.assertEqual(lanes(dict(self.p,two=True),True,None,False),[None,None])

    def test_tangent_overlap_and_levels(self):
        roads = np.array([geo.LineString([(0,0),(20,0)])])
        targets = np.array([geo.LineString(s) for s in
                            [[(0,0),(4,0)],[(10,5),(10,-5)],[(0,0),(20,0)],[(20,1),(0,1)]]])
        attrs = [dict(name='foo',bridge=k==2) for k in range(4)]
        found = match(roads,['foo'],targets,attrs,6,2,lambda i,p:not p['bridge'])
        self.assertEqual(found[0][1:],(3,True))

    def test_status_and_projection(self):
        features = []
        for i,status in enumerate(['Validé','En projet ou en cours de validation']):
            prop = dict(gid=i,validite=status,typeamenagement='Piste Cyclable',typeamenagement2=None,
                        nom='test',positionnement='Unilatérale bidirectionnelle',localisation='Sur chaussée',
                        reglementation='Vélo obligatoire')
            line = dict(type='MultiLineString',coordinates=[[metric(0,0),metric(20,0)]])
            features.append(dict(properties=prop,geometry=line))
        lines,records = municipal(dict(features=features))
        self.assertEqual([r['gid'] for r in records],[0])
        self.assertTrue(records[0]['two'])
        self.assertEqual(records[0]['types'],['track'])
        np.testing.assert_allclose(lines[0].coords,[[0,0],[20,0]],atol=.002)


if __name__ == '__main__':
    unittest.main()
