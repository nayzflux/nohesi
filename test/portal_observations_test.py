"""Synthetic 3D breaklines. No baked city or network required."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import lyon_portal_observations as survey
import numpy as np


def section(x, y, layer, route):
    row = np.zeros(26)
    row[:8] = [x, 0, y, x+5, 0, y, 3.2, 3.2]
    row[12] = route
    row[14:16] = route*1000+x, 5
    row[24] = layer
    return row


def sample(roads, rows):
    a = np.array([v[:3] for v in rows])
    d = np.array([v[3:6] for v in rows]) - a
    g = np.array([v[6:] for v in rows])
    return survey.observe(roads, (a, d, np.linalg.norm(d[:, :2], axis=1), g[:, 0], g[:, 1]))


roads = np.stack([section(x, y, layer, route)
                  for y, layer, route in [(176, 0, 1), (182, 1, 2), (171, -1, 3)]
                  for x in [0, 5, 10]])
edges = [
    [0, -3, 176.15, 15, -3, 176.15, 1, 600],
    [15, 3, 176.05, 0, 3, 176.05, 1, 601],
]


class TestBreaklines(unittest.TestCase):
    def test_stack_and_reversed_edge(self):
        rows = edges + [
            [4, -4, 182.3, 4, 4, 182.3, 3, 602],
            [6, -5, 176, 6, 5, 176, 2, 603],
            [7, -5, 176, 7, 5, 176, 3, 604],
            [12, -3, 182, 12, 3, 182, 1, 605],
        ]
        o, report = sample(roads, rows)
        self.assertEqual(list(o['route']), [1, 1, 1, 2])
        np.testing.assert_allclose(o['measured'], [176.1]*3+[182.3])
        np.testing.assert_allclose(o['fraction'], [.5]*3+[.8])
        self.assertEqual(report['tunnelCuts'][0]['aboveRoad'], 5)
        self.assertFalse(o['nearTunnel'].any())

    def test_reject_one_edge_ambiguous_edges_and_isolated_measurements(self):
        alternate = [0, -3.1, 177, 15, -3.1, 177, 1, 610]
        for r, rows in [(roads, edges[:1]), (roads, edges+[alternate]), (roads[:1], edges)]:
            self.assertEqual(len(sample(r, rows)[0]['route']), 0)

    def test_approach_requires_continuity_at_same_height(self):
        for height, count in [(176, 2), (171, 0)]:
            r = np.stack([section(-5, height, -1, 3), section(0, 176, 0, 1), section(5, 176, 0, 1)])
            self.assertEqual(sample(r, edges)[0]['nearTunnel'].sum(), count)


if __name__ == '__main__':
    unittest.main()
