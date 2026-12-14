"""Directional GTFS checks and topology guards for the offline plan."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/geo'))
from tcl_osm import connected, direction, LineString, Point
from tcl_paths import project_path


class RouteMatching(unittest.TestCase):
    def test_roundabout_wraps_in_way_order(self):
        ways = {1:[4,0],2:[1,2,3,4,1],3:[7,6,2]}
        self.assertEqual(connected([1,2,3],ways),[0,4,1,2,6,7])
        self.assertIsNone(connected([1,2],ways))

    def test_no_line_across_missing_or_ambiguous_connections(self):
        self.assertIsNone(connected([1,2],{1:[0,1]}))
        self.assertIsNone(connected([1,2],{1:[0,1],2:[2,3]}))
        self.assertIsNone(connected([1,2],{1:[0,1],2:[1,0]}))
        self.assertIsNone(connected([1,2,3],{1:[0,1],2:[1,2],3:[1,3]}))

    def test_order_and_coverage(self):
        line = LineString([(0,0),(400,0)])
        stops = [Point(0,0),Point(120,1),Point(300,-3),Point(399,0)]
        self.assertEqual(direction(line,{(0,()):stops}),0)
        self.assertEqual(direction(line.reverse(),{(1,()):stops[::-1]}),1)
        for pattern in [stops[::-1],stops[:-1],[stops[i] for i in [0,2,1,3]],
                        [stops[0],Point(120,90),*stops[2:]]]:
            self.assertIsNone(direction(line,{(1,()):pattern}))
        self.assertIsNone(direction(line,{(1,()):stops,(0,()):stops}))

    def test_clip_does_not_stitch_across_missing_street(self):
        shape = LineString([(7000,0),(7500,0),(7500,10),(7000,10)])
        self.assertEqual(list(project_path(shape)),[[14000,0,400,0],[14400,20,-400,0]])


if __name__ == '__main__':
    unittest.main()
