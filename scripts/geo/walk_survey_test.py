"""Synthetic, offline checks. Run python -B scripts/geo/walk_survey_test.py."""
import unittest
import numpy as np
from walk_survey import Walk, fit, paving, profile, safe_widths, stair_fit, stitch, handrail
from walk_survey_lidar import Stair
from shapely import LineString


def walk(z, start=0, way=1):
    s = np.arange(0., 12.1, 2.)
    p = np.column_stack((start+s, np.full_like(s, z)))
    return Walk(0, 0, way, ['footway', 0], {}, [], LineString(p), p, s,
                1.75, np.full(len(p), 1.75), True)


class WalkSurveyTests(unittest.TestCase):
    def test_require_mapped_surface_and_ground_path(self):
        tags = dict(highway='footway', surface='unhewn_cobblestone', bicycle='yes')
        self.assertEqual(paving(tags), 'cobble')
        self.assertEqual(handrail(dict(handrail='left')), -1)
        for field in [dict(highway='steps'), dict(highway='service'), dict(bridge='yes'),
                      dict(tunnel='yes'), dict(layer='-1'), dict(footway='crossing'),
                      dict(area='yes'), dict(surface='unknown')]:
            self.assertIsNone(paving({**tags, **field}))

    def test_adjacent_ribbons_share_their_kerb_only(self):
        edges = np.array([[[-1., z, h], [14., z, h+2]] for z, h in
                          [(-3., 220.), (0., 220.), (1.2, 220.14)]])
        road, side = walk(-1.7), walk(.7)
        for item, width in [(road, 3.), (side, 1.2)]:
            fit(item, edges)
            self.assertAlmostEqual(item.widths[3], width)
            np.testing.assert_array_equal(item.points[[0,-1]], item.axis.coords[::6])
        self.assertAlmostEqual(road.points[3,1]+road.widths[3]/2,
                               side.points[3,1]-side.widths[3]/2)

    def test_single_or_transverse_edge_cannot_expand_a_path(self):
        item = walk(0)
        fit(item, np.array([[[0., -2., 0.], [12., -2., 0.]], [[4., -3., 0.], [4., 3., 0.]]]))
        self.assertEqual(item.measured, 0)
        self.assertTrue(np.all(item.widths == 1.75))

    def test_short_elbow_keeps_end_caps_but_limits_miter(self):
        p = np.array([[0., 0.], [1., 0.], [1., 2.]])
        width = safe_widths(p, np.full(3, 3.2))
        self.assertEqual(list(width[[0, -1]]), [3.2, 3.2])
        self.assertTrue(1.5 < width[1] < 2.)

    def test_split_widths_are_shared_only_within_the_same_osm_way(self):
        items = [walk(0), walk(0, start=12), walk(0, start=12, way=44)]
        for item, width in zip(items, [3., 2.4, 1.1]):
            item.measured = 6
            item.widths[:] = width
        stitch(items)
        self.assertEqual([items[0].widths[-1], items[1].widths[0], items[2].widths[0]], [2.4, 2.4, 1.1])

    def test_ground_profile_requires_support_and_refuses_a_second_level(self):
        p = walk(0).points
        y = 201+p[:, 0]*.15
        samples = [np.tile([x, 0., h, 2.], (12,1)) for (x, _), h in zip(p, y)]
        np.testing.assert_allclose(profile(p, y, samples, None), y)
        self.assertIsNone(profile(p, y+5, samples, None))
        self.assertIsNone(profile(p, y, [None]*len(p), None))

    def test_stair_treads_win_over_repeated_flat_returns_below_a_landing(self):
        rank = np.r_[0, np.arange(1,17), 16]
        pts = np.column_stack((np.linspace(0, 4.5, len(rank)), np.zeros(len(rank))))
        observed = 204 + rank*.175
        data = Stair(0, [], pts, rank, np.minimum(observed, 205.5))
        cloud = []
        for (x, z), y in zip(pts, observed):
            step = np.tile([x,z,y,1], (20,1))
            floor = np.tile([x,z,203.5,2], (7,1))
            cloud.append(np.vstack([step, floor]) if y > 205.9 else step)
        self.assertEqual(stair_fit(data, cloud), [20400, 20680])
        self.assertIsNone(stair_fit(data, [None]*len(rank)))
        for sample in cloud:
            sample[:, 2] = 206.
        self.assertIsNone(stair_fit(data, cloud))


if __name__ == '__main__':
    unittest.main()
