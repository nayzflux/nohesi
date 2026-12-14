"""Offline: python -B scripts/geo/mesh_recess_test.py"""
import unittest
from mesh_recess import Edges, support, depth_points, depth_offset, mesh_only, matched_slope, reconcile, conflicts
import cv2
import numpy as np


def wall(facing=1, **kw):
    return dict(dict(origin=(0., 0.), direction=(1., 0.), facing=facing, width=12.,
                     base=170., street=170., top=180.), **kw)


def match(w, *edges):
    vertices = np.asarray(edges, dtype=float).reshape(-1, 3)
    index = Edges(vertices, np.arange(0, len(vertices)+1, 2))
    return support(w['width'], index.candidates([w])[0])


def depth(mm):
    return cv2.imencode('.png', np.asarray(mm, dtype=np.uint16))[1].tobytes()


class RecessTests(unittest.TestCase):
    def test_inward_and_outward(self):
        for sign in (1, -1):
            segment = [(0, -.4, 170), (12, -.4, 170)]
            for edge in (segment, segment[::-1]):
                fit = match(wall(sign), edge)
                self.assertAlmostEqual(fit[0], sign * .4)
                value, q = reconcile(fit, None)
                self.assertEqual(value, sign * .4)
                self.assertGreater(q, 180)
                self.assertLessEqual(q, 255)
        # dx=0,dz=1, outward points toward -X.
        fit = match(wall(direction=(0, 1)), [(1, 0, 0), (1, 12, 0)])
        self.assertAlmostEqual(fit[0], 1)
        self.assertIsNone(reconcile(fit, None))
        self.assertEqual(reconcile(fit, 1.05)[0], 1)

    def test_door_and_no_connector(self):
        left = [(0, -.3, 0), (5, -.3, 0)]
        right = [(7, -.3, 999.99), (12, -.3, 999.99)]
        value, fraction, spread, known = match(wall(), left, right)
        self.assertAlmostEqual(value, .3)
        self.assertAlmostEqual(fraction, 10/12, delta=.02)
        self.assertEqual(known, 0)
        self.assertIsNone(match(wall(), left, left, left))

    def test_reject_opposite_level_orientation_and_ambiguity(self):
        full = [(0, -.3, 170), (12, -.3, 170)]
        self.assertIsNone(match(wall(), [(0, -.3, 174), (12, -.3, 174)]))
        self.assertIsNone(match(wall(), [(0, .7, 170), (12, -.2, 170)]))
        self.assertIsNone(match(wall(), [(0, 2.5, 170), (12, 2.5, 170)]))
        self.assertIsNone(match(wall(), full, [(1, .6, 170), (11, .6, 170)]))
        self.assertIsNone(match(wall(), [(0, .1, 170), (6, .1, 170)], [(6, .7, 170), (12, .7, 170)]))

    def test_midpoint_of_long_edge(self):
        fit = match(wall(), [(-800, -.1, 170), (12, -.1, 170)])
        self.assertAlmostEqual(fit[0], .1)

    def test_depth_convention_and_old_origin(self):
        mm = np.full((120, 144), 32768 - 350)
        png = depth(mm)
        for f in (1, -1):
            observed = depth_offset(depth_points(png, wall(f, origin=(0, .6)), wall(f)), wall(f))
            self.assertAlmostEqual(observed, .35 - f*.6)
        mm[:, 28:] = 0
        self.assertIsNone(depth_offset(depth_points(depth(mm), wall(), wall()), wall()))

    def test_mesh_only_needs_two_matching_storeys_and_consistent_survey(self):
        mm = np.full((120, 144), 32768 - 350)
        def measure(mm, intervals=()):
            return mesh_only(depth_points(depth(mm), wall(), wall()), wall(), intervals)
        self.assertEqual(measure(mm), (.35, 180))
        self.assertIsNone(measure(mm, [(0, 3, -.3, -.3)]))
        self.assertEqual(measure(mm, [(0, 3, .25, .26)]), (.35, 180))
        with_base = mm.copy()
        with_base[76:] = 32768 + 140
        self.assertIsNone(measure(with_base))
        mm[76:, :82] = 0  # solid upper facade, insufficient ground width
        self.assertIsNone(measure(mm))
        mm[:75, 96:] = 0
        mm[76:, :82] = 32768 - 350
        mm[76:, :48] = 0  # both levels individually 64+%, common coverage ~33%
        self.assertIsNone(measure(mm))

    def test_slope_independent_agreement(self):
        u = (np.arange(144) + .5)/12
        line = .55 - .02*(u-6)
        mm = np.broadcast_to(np.rint(32768 - 1000*line), (120, 144)).copy()
        points = depth_points(depth(mm), wall(), wall())
        measured, slope = matched_slope(points, wall(), [(0, 12, .67, .43, False)])
        self.assertAlmostEqual(measured[0], .55)
        self.assertAlmostEqual(slope, -.02)
        self.assertIsNone(matched_slope(points, wall(), [(0, 12, .43, .67, False)]))
        self.assertIsNone(matched_slope(points, wall(), [(0, 12, .98, .12, False)]))
        self.assertIsNone(matched_slope(points, wall(), [(0, 9, .67, .49, False)]))
        self.assertIsNone(matched_slope(points, wall(), [
            (0, 4, .67, .59, False), (4, 8, .2, .2, False), (8, 12, .51, .43, False)]))

    def test_disagreement_and_conflicting_assignments(self):
        fit = (.1, 1., .01, 1.)
        self.assertIsNone(reconcile(fit, -.18))
        self.assertGreater(reconcile(fit, .1)[1], reconcile(fit, None)[1])
        def assignment(offset, lo, hi, confirmed=False):
            return (offset, 200), confirmed, [(4, lo, hi)]
        first = assignment(.1, -4, 0)
        adjacent = assignment(.09, 0, 4)
        other = assignment(.15, -3, 0)
        self.assertEqual(conflicts({'a':first, 'b':adjacent}), set())
        self.assertEqual(conflicts({'a':first, 'b':other}), {'a', 'b'})
        self.assertEqual(conflicts({'a':first, 'b':assignment(.15, -3, 0, True)}), {'a'})


if __name__ == '__main__':
    unittest.main()
