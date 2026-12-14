"""The offline laser reducer must not launch curl, even on a new checkout."""
from contextlib import chdir, redirect_stderr
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import lyon_survey as survey


class OfflineSurvey(unittest.TestCase):
    def test_missing_index_stays_offline(self):
        with tempfile.TemporaryDirectory() as folder, chdir(folder), patch.object(survey.subprocess, 'run') as run:
            with self.assertRaisesRegex(FileNotFoundError, 'lidar-index.xml'):
                survey.candidates(offline=True)
            run.assert_not_called()

    def test_empty_cache_reports_failure(self):
        stderr = StringIO()
        with (tempfile.TemporaryDirectory() as folder, redirect_stderr(stderr),
              patch.object(sys, 'argv', ['lyon_survey.py', '--offline']),
              patch.object(survey, 'raw', Path(folder)/'global_2023'),
              patch.object(survey, 'reduced', Path(folder)/'survey-1m'),
              patch.object(survey, 'candidates', return_value=[('8400-65200', 10)]),
              patch.object(survey.subprocess, 'run') as run):
            with self.assertRaisesRegex(FileNotFoundError, 'No selected tiles'):
                survey.main()
            run.assert_not_called()
            self.assertIn('8400-65200', stderr.getvalue())

    def test_offline_reports_missing_tiles_only(self):
        stderr = StringIO()
        with tempfile.TemporaryDirectory() as folder:
            raw, reduced = Path(folder)/'global_2023', Path(folder)/'survey-1m'
            raw.mkdir()
            reduced.mkdir()
            (reduced/'8400-65200.npz').touch()
            local = raw/'8405-65200.laz'
            local.write_bytes(b'local')
            tiles = [('8400-65200', 10), ('8405-65200', 5), ('8410-65200', 6)]
            with (patch.object(sys, 'argv', ['lyon_survey.py', '--offline']),
                  patch.object(survey, 'raw', raw), patch.object(survey, 'reduced', reduced),
                  patch.object(survey, 'candidates', return_value=tiles) as candidates,
                  patch.object(survey, 'reduce_cloud') as reduce_cloud,
                  patch.object(survey.subprocess, 'run') as run, redirect_stderr(stderr)):
                survey.main()
                candidates.assert_called_once_with(True)
                run.assert_not_called()
                reduce_cloud.assert_called_once_with(local)
            self.assertIn('1/3', stderr.getvalue())
            self.assertIn('8410-65200', stderr.getvalue())
            self.assertNotIn('8405-65200', stderr.getvalue())
            self.assertNotIn('8400-65200', stderr.getvalue())


if __name__ == '__main__':
    unittest.main()
