"""Fit synthetic 25 cm surveys without reading LAS rasters."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from volumes import Patch, STEP, analyse, analyse_parts, geo, np, polygon


class TestVolumes(unittest.TestCase):
    rings = [[0, 0, 400, 0, 400, 300, 0, 300]]

    def setUp(self):
        patch = Patch(np.array(self.rings[0]).reshape(-1, 2)/10, STEP, pad=1)
        row, col = np.indices(patch.shape)
        self.x, self.z = col*STEP+patch.x, row*STEP+patch.z
        self.values = np.full(patch.shape, 17700, dtype='<u2')

    def test_setbacks_and_wings_are_nested(self):
        self.values[(self.x > 10) & (self.z > 3)] = 18400
        self.values[(self.x > 16) & (self.z > 13) & (self.x < 32)] = 19300
        self.values[::3, ::2] = 0
        result, stats = analyse(self.rings, 12, 165, self.values)
        self.assertEqual(result[0], 1770)
        self.assertEqual([top for top, _ in result[2]], [1840, 1930])
        parent = polygon(self.rings)
        for _, shapes in result[2]:
            self.assertEqual(len(shapes), 1)
            part = polygon(shapes[0])
            self.assertTrue(parent.contains(part))
            parent = part
        self.assertLess(stats['after'], stats['before']*.3)

    def test_continuous_rim_required(self):
        near = np.minimum.reduce([self.x, self.z, 40-self.x, 30-self.z])
        edge = (near >= 0) & (near <= .25)
        self.values[edge & (self.x < 1)] += 50
        self.assertIsNone(analyse(self.rings, 12, 165, self.values))
        self.values[edge] = 17750
        record, _ = analyse(self.rings, 12, 165, self.values)
        self.assertEqual(record[1][0], 5)
        self.assertTrue(polygon(self.rings).contains(polygon([record[1][1]])))

    def test_reject_ordinary_ridges_and_equipment(self):
        self.values[:] = 17700 + 24*np.minimum(self.z, 30-self.z)
        self.assertIsNone(analyse(self.rings, 12, 165, self.values))
        self.values[:] = 17700
        self.values[(self.x < 5) & (self.z < 5)] = 18400
        self.assertIsNone(analyse(self.rings, 12, 165, self.values))

    def test_courtyard_survives_tier_clipping(self):
        rings = self.rings + [[160, 100, 160, 180, 230, 180, 230, 100]]
        self.values[self.x > 8] = 18400
        record, _ = analyse(rings, 12, 165, self.values)
        raised = record[2][0][1][0]
        self.assertEqual(len(raised), 2)
        self.assertTrue(polygon(rings).contains(polygon(raised)))

    def test_interior_terrace_depends_on_actual_low_returns(self):
        self.values[self.x > 8] = 18400
        inside = (self.x > 16) & (self.x < 32) & (self.z > 8) & (self.z < 21)
        self.values[inside] = 17700
        record, _ = analyse(self.rings, 12, 165, self.values)
        self.assertEqual(len(record[2][0][1][0]), 2)
        # A patch of missing laser returns isn't evidence for a terrace.
        self.values[inside] = 0
        record, _ = analyse(self.rings, 12, 165, self.values)
        self.assertEqual(len(record[2][0][1][0]), 1)

    def test_split_wings_and_unrelated_footprint(self):
        self.values[(self.x < 10) | (self.x > 30)] = 18400
        record, _ = analyse(self.rings, 12, 165, self.values)
        a, b = record[2][0][1]
        self.assertTrue(polygon(a).disjoint(polygon(b)))
        # The same scan shifted ten storeys above the map is suspect.
        self.assertIsNone(analyse(self.rings, 12, 165, self.values + 3200))

    def test_two_histogram_peaks_do_not_guarantee_an_extra_storey(self):
        self.values[self.x > 25] = 17890
        self.assertIsNone(analyse(self.rings, 12, 165, self.values))

    def test_partition_changes_the_tower_but_preserves_the_podium(self):
        pieces = [geo.box(i,0,i+10,30) for i in range(0,40,10)]
        self.values[self.x >= 10] = 18650
        self.values[self.x >= 20] = 18658
        self.values[self.x >= 30] = 25200
        record, report = analyse_parts(self.rings, 87, 165, pieces, self.values)
        self.assertEqual(len(record[2]), 2)
        self.assertEqual(record[0], 1770)
        self.assertEqual(record[2][-1][0], 2520)
        self.assertLess(report['rawAfter'], report['extrusion']*.05)
        # If all wings have the same roof, do not manufacture a tier.
        self.values[:] = 25200
        self.assertIsNone(analyse_parts(self.rings, 87, 165, pieces, self.values))

    def test_measured_crown_needs_separate_support_for_the_mast(self):
        pieces = [geo.box(0,0,20,30), geo.box(20,0,40,30)]
        tall = self.x > 20
        self.values[tall] = 22600 + 4*(self.z[tall]-3)**2
        self.values[(self.x == 30) & (self.z == 22)] = 26800
        record, _ = analyse_parts(self.rings, 103, 165, pieces, self.values)
        cap = record[2][-1][3]
        self.assertIsNone(cap[3])
        self.assertGreater(len(cap[1]), 6)
        self.assertTrue(all(h > 10*record[2][-1][0] for _,h,_ in cap[0]))
        self.values[(self.x == 30) & (self.z == 22.25)] = 26780
        record, _ = analyse_parts(self.rings, 103, 165, pieces, self.values)
        self.assertEqual(record[2][-1][3][3][-1],2680)

    def test_tower_needs_a_discontinuity_across_actual_neighbours(self):
        self.values[:] = 17700 + 65*self.x
        self.assertIsNone(analyse(self.rings, 38, 165, self.values, broad=True))
        rng = np.random.default_rng(42)
        self.values[:] = np.where(self.x<28,17700,20300)+rng.normal(0,84,self.x.shape)
        record, report = analyse(self.rings,38,165,self.values,broad=True)
        self.assertEqual(len(record[2]),1)
        self.assertLess(report['rawAfter'],report['rawBefore']*.25)


if __name__ == '__main__':
    unittest.main()
