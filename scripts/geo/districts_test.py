"""Offline tests. Run python -B scripts/geo/districts_test.py from the repository root."""
import sys
import unittest
from pathlib import Path

from districts import CITY, LYON, PLAY, districts, name, _records
from pyproj import Transformer
import shapely as geo
from shapely.geometry import shape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lyon_sources


class DistrictTests(unittest.TestCase):
    def test_exact_partition(self):
        self.assertEqual(PLAY.bounds, lyon_sources.bounds)
        for split, count in [(True, 37), (False, 29)]:
            parts = districts(split)
            self.assertEqual(len(parts), count)
            self.assertEqual(list(parts), sorted(parts))
            self.assertTrue(all(g.is_valid and g.area > 0 for g in parts.values()))
            self.assertTrue(geo.union_all(list(parts.values())).equals(PLAY))
            self.assertAlmostEqual(sum(g.area for g in parts.values()), PLAY.area, places=4)
        self.assertEqual(name('01275'), 'Neyron')
        self.assertEqual(name('69266'), 'Villeurbanne')

    def test_aggregate_uses_same_perimeter(self):
        for clip in [True, False]:
            areas = districts(clip=clip)
            self.assertNotIn(CITY, areas)
            city = districts(False, clip=clip)[CITY]
            self.assertTrue(geo.union_all([areas[c] for c in LYON]).equals(city))
        for code in (*LYON, '69266'):
            self.assertTrue(districts(clip=False)[code].equals(districts()[code]))
        self.assertGreater(districts(clip=False)['69029'].area, districts()['69029'].area)

    def test_vertices_match_ign_building_projection(self):
        project = Transformer.from_crs(2154, 4326, always_xy=True)
        for code, polygon in districts(clip=False).items():
            points = geo.get_coordinates(shape(_records()[code][1]))
            expected = [lyon_sources.local(*ll) for ll in zip(*project.transform(*points.T))]
            self.assertEqual(expected, list(map(tuple, geo.get_coordinates(polygon))), code)

    def test_game_frame(self):
        # Terreaux, Bellecour, Part-Dieu, Croix-Rousse, Fourvière, Brotteaux,
        # Gerland, Monplaisir, Vaise, Villeurbanne. See src/furniture.js.
        markers = [(140, -1140), (0, 0), (1357, -391), (-325, -2260), (-921, -542),
                   (1400, -1360), (-150, 3420), (2875, 1400), (-2100, -1910), (3720, -990)]
        for code, xy in zip((*LYON, '69266'), markers):
            self.assertTrue(districts()[code].contains(geo.Point(xy)), (code, xy))


if __name__ == '__main__':
    unittest.main()
