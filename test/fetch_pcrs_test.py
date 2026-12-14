"""Verify PCRS extraction with synthetic GeoJSON, without network or map data."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = spec_from_file_location('fetch_pcrs', Path(__file__).resolve().parents[1] / 'scripts/fetch-pcrs.py')
fetch = module_from_spec(spec)
spec.loader.exec_module(fetch)


def feature(layer, key, kind, coordinates, **properties):
    return dict(id=f'pub_pcrs.{layer}.{key}', geometry=dict(type=kind, coordinates=coordinates),
                properties=properties)


def page(*features):
    return json.dumps(dict(features=features, numberMatched=len(features), numberReturned=len(features),
                           timeStamp='2026-01-01', crs=dict(properties=dict(name='urn:ogc:def:crs:EPSG::2154')))).encode()


class TestPCRS(unittest.TestCase):
    def test_wall_parts_and_offline_rebuild(self):
        body = page(feature('murpcrs', 42, 'MultiLineString',
                            [[[1, 2], [2, 3]], [[5, 6, 177], [6, 7, 178]]], idtypemur='04'))
        timeout = subprocess.CalledProcessError(28, ['curl'], output=body[:50])
        with tempfile.TemporaryDirectory() as folder, patch.object(fetch, 'CACHE', Path(folder)), \
                patch.object(subprocess, 'check_output', side_effect=[timeout, body]) as request:
            for args in ([], ['--offline']):
                with patch.object(sys, 'argv', ['fetch-pcrs.py', '--walls', *args]):
                    fetch.main()
                with fetch.np.load(Path(folder) / 'pcrs-walls.npz') as data:
                    self.assertEqual(data['ids'].tolist(), [42, 42])
                    self.assertEqual(data['offsets'].tolist(), [0, 2, 4])
                    self.assertEqual(data['coords'][:, 2].tolist(), [0, 0, 177, 178])
                    self.assertEqual(data['types'].tolist(), ['04', '04'])
            self.assertEqual(request.call_count, 2)
            self.assertIn('propertyName=geom,idtypemur', request.call_args.args[0][-1])

    def test_islands_and_holes(self):
        a = [[0, 0], [8, 0], [8, 8], [0, 8], [0, 0]]
        b = [[1, 1], [1, 3], [3, 1], [1, 1]]
        c = [[10, 0], [11, 0], [11, 1], [10, 0]]
        f = feature('pilepontpcrs', 10, 'MultiPolygon', [[a, b], [c]])
        counts = []
        _, lengths, ids = fetch.pack_page([f], 'pilepontpcrs', -1, polygons=counts)
        self.assertEqual(counts, [2, 1])
        self.assertEqual(lengths, [5, 4, 4])
        self.assertEqual(ids, [10, 10, 10])
        c[-1] = [11, 2]
        with self.assertRaisesRegex(ValueError, 'Invalid PCRS ring'):
            fetch.pack_page([f], 'pilepontpcrs', -1, polygons=[])

    def test_reject_duplicate_and_unrelated_pages(self):
        f = feature('railpcrs', 30, 'LineString', [[0, 0], [1, 1]])
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            fetch.pack_page([f], 'railpcrs', 30)
        with self.assertRaisesRegex(ValueError, 'Wrong PCRS layer'):
            fetch.pack_page([f], 'facadepcrs', -1)


if __name__ == '__main__':
    unittest.main()
