"""Lifecycle tests for the standalone facade acquisition runner, no network."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import mesh_pipeline as worker


class Pipeline(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)
        self.jobs = self.root / 'jobs'
        for folder in ('paired/proposals-18', 'paired/proposals-18-regional', '.geo'):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        for file in ('weights', '.geo/terrain-shared.npy'):
            (self.root / file).touch()
        overrides = patch.multiple(worker, ROOT=self.root, VISION=self.root,
                                   WEIGHTS=self.root / 'weights', RESERVE=0)
        overrides.start()
        self.addCleanup(overrides.stop)
        console = redirect_stdout(StringIO())
        console.__enter__()
        self.addCleanup(console.__exit__, None, None, None)

    def state(self):
        return json.loads((self.jobs / 'latest.json').read_text(encoding='utf8'))

    def test_plan_and_offline_modes(self):
        for mode in ('plan','detect','finish'):
            commands = list(worker.steps(mode,'cuda',self.root))
            self.assertTrue(commands)
            self.assertFalse(any('--fetch' in args for _,args in commands))
        self.assertEqual(len(list(worker.steps('plan','auto',self.root))),1)

    def test_fetch_once_audit_then_compile_into_run_folder(self):
        with patch.object(subprocess,'run') as child:
            worker.run('fetch','cuda',self.jobs)
        calls = [call.args[0] for call in child.call_args_list]
        self.assertEqual(sum('--fetch' in call for call in calls),1)
        self.assertTrue(all(call.kwargs['check'] for call in child.call_args_list))
        self.assertEqual(sum('cuda' in call for call in calls),4)
        state = self.state()
        self.assertEqual(state['result'],'ready')
        self.assertEqual(state['completed'][-1],'compile')
        self.assertEqual(Path(calls[-1][-1]), Path(state['directory'])/'apertures.js')
        self.assertIn('coverage', state['completed'])

    def test_city_uses_one_shared_cache_and_distinct_output(self):
        plan = dict(worker.steps('plan','cuda',self.root,True))['plan']
        self.assertNotIn('--fetch',plan)
        self.assertEqual(set(plan[2:12]),set(worker.LYON))
        self.assertEqual(len(worker.LYON),10)
        cmds = dict(worker.steps('fetch','cuda',self.root,True))
        scan = cmds['acquire']
        self.assertEqual(scan[:len(plan)],plan)
        self.assertGreater(int(scan[scan.index('--requests')+1]),97013)
        self.assertEqual(Path(scan[scan.index('--progress-file')+1]).parent,self.root)
        self.assertEqual(Path(cmds['compile'][-1]).parent,self.root)

    def test_pause_between_complete_observations(self):
        def pause(cmd, **kwargs):
            if '--fetch' in cmd:
                worker.inspect_worker(True,self.jobs)
                self.assertTrue(Path(cmd[cmd.index('--pause-file')+1]).exists())
        with patch.object(subprocess,'run',side_effect=pause) as child:
            worker.run('fetch','auto',self.jobs)
        self.assertEqual(self.state()['result'],'paused')
        self.assertEqual(child.call_count,3)
        with patch.object(subprocess,'run'):
            worker.run('fetch','auto',self.jobs)
        self.assertEqual(self.state()['result'],'ready')

    def test_worker_conflict_and_recovery(self):
        lock = self.root / 'test.lock'
        with worker.exclusive(lock):
            with self.assertRaises(SystemExit):
                with worker.exclusive(lock):
                    self.fail('second writer acquired the lock')
        with worker.exclusive(lock):
            pass

    def test_errors_prevent_downstream_stages(self):
        with patch.object(subprocess,'run',side_effect=subprocess.CalledProcessError(2,'review')) as child:
            with self.assertRaises(subprocess.CalledProcessError):
                worker.run('finish','auto',self.jobs)
        self.assertEqual(self.state()['result'],'error')
        self.assertEqual(child.call_count,1)
        self.assertFalse((Path(self.state()['directory'])/'apertures.js').exists())


if __name__ == '__main__':
    unittest.main()
