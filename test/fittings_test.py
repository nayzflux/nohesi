"""Offline confidence and WFS integrity tests for scripts/geo/fittings.py."""
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,'scripts/geo')
import fittings as f


class Patterns(unittest.TestCase):
    def test_three_collinear_points_provide_both_ends(self):
        points=f.np.array([[-2.,0.],[0.,0.],[2.,0.],[20.,0.],[22.,0.]])
        spacing,bearing=f.furniture_rows(points)
        f.np.testing.assert_allclose(spacing,[2,2,2,0,0])
        f.np.testing.assert_allclose(bearing[:3],f.np.pi/2)

    def test_crossing_corner_and_irregular_pitch_do_not_qualify(self):
        for points in [
                [[0.,0.],[1.,0.],[1.,1.]],
                [[0.,0.],[1.,0.],[3.,0.]],
                [[0.,0.],[3.,.14],[6.,0.]],
                [[0.,0.],[.42,0.],[.84,0.]]]:
            spacing,_=f.furniture_rows(f.np.array(points))
            self.assertFalse(spacing.any())

    def test_separate_rings_never_create_a_connecting_edge(self):
        paths=f.geo.linestrings([[[0,0],[1,1]],[[2,2],[4,4]]])
        seg,index=f.as_segments(paths)
        self.assertEqual(len(seg),2)
        self.assertEqual(index.tolist(),[0,1])


class Snapshot(unittest.TestCase):
    def test_offline_never_calls_network(self):
        with tempfile.TemporaryDirectory() as root, patch.object(f,'CACHE',Path(root)), \
                patch.object(f.requests.Session,'get') as request:
            with self.assertRaises(FileNotFoundError):
                list(f.read('point'))
            request.assert_not_called()

    def test_rejects_duplicate_ids_truncated_page_and_wrong_crs(self):
        with tempfile.TemporaryDirectory() as root, patch.object(f,'CACHE',Path(root)):
            def read(ids,crs='2154',matched=2):
                block=dict(features=[dict(properties=dict(gid=i)) for i in ids],
                           numberMatched=matched,numberReturned=len(ids),timeStamp='test',
                           crs=dict(properties=dict(name='EPSG::'+crs)))
                (Path(root)/'point-0.json.gz').write_bytes(gzip.compress(json.dumps(block).encode()))
                return list(f.read('point'))
            self.assertEqual(len(read([1,2])),2)
            for args in [([1,1],),([1,2],'4326'),([1],)]:
                with self.assertRaises(ValueError):
                    read(*args)


if __name__=='__main__':
    unittest.main()
