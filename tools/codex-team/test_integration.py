import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from build_task_index import TASKS, build, entries, folders
from validate_agents import ROOT, check
from validate_task import read_state

HERE = Path(__file__).resolve().parent
TEAM = TASKS.parent
EXPECTED = json.loads((TEAM / 'evaluation/expected/v1.json').read_text())


def run_script(name, *args):
    return subprocess.check_output([sys.executable, '-B', HERE / name, *args], text=True)


class WarehouseTests(unittest.TestCase):
    def test_sql_replay_and_metrics(self):
        actual = json.loads(run_script('warehouse_cases.py'))
        for key in ['initial', 'late', 'delete', 'reverse_1', 'reverse_2']:
            self.assertEqual(actual['stages'][key]['daily'], EXPECTED[key])
        self.assertTrue(actual['conflict_rollback'])
        for key in ['balance', 'tags', 'rate', 'history']:
            self.assertEqual(actual['metrics'][key]['v2'], EXPECTED[key])
            self.assertNotEqual(actual['metrics'][key]['v1'], EXPECTED[key])

    def test_cross_domain(self):
        with closing(sqlite3.connect(':memory:')) as db:
            rows = db.execute("""
                WITH dim(src,id,start,stop) AS (VALUES ('a',7,1,3),('a',7,3,5),('b',7,1,5)),
                     facts(domain,src,id,day,amount) AS
                       (VALUES ('trade','a',7,3,100),('inventory','b',7,3,90))
                SELECT domain, COUNT(*), SUM(amount),
                       SUM(f.src=d.src), SUM(CASE WHEN f.src=d.src THEN amount END)
                FROM facts f JOIN dim d ON f.id=d.id AND start<=day AND day<stop
                GROUP BY domain ORDER BY domain
            """).fetchall()
            self.assertEqual([list(row) for row in rows], EXPECTED['cross_domain'])
            counts = db.execute("""
                WITH events(entity,month) AS (VALUES ('A',1),('A',2))
                SELECT COUNT(*), COUNT(DISTINCT entity),
                       COUNT(DISTINCT CASE WHEN month=2 THEN entity END),
                       (SELECT COUNT(*) FROM (SELECT entity FROM events GROUP BY entity HAVING MIN(month)=2))
                FROM events
            """).fetchone()
            self.assertEqual(counts, (2, 1, 1, 0))

    def test_index(self):
        check(ROOT)
        build(TASKS, True)
        items = list(entries(TASKS))
        self.assertEqual({item['task_id'] for item in items},
                         {p.name for p in (TASKS / 'general').iterdir() if not p.is_symlink() and not p.name.startswith('.') and (p / 'task.md').is_file()})

    def test_record_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / 'same-id'
            current = root / 'general/same-id'
            for folder in (outside, current):
                folder.mkdir(parents=True)
                (folder / 'task.md').write_text('记录隔离验证')
            (outside / 'state.json').write_text('invalid')
            (root / 'general/alias').symlink_to(outside, target_is_directory=True)
            self.assertEqual(list(folders(root)), [current])
            self.assertEqual([item['entry'] for item in entries(root)], ['general/same-id/task.md'])
            (current / 'state.json').symlink_to(outside / 'state.json')
            with self.assertRaisesRegex(ValueError, '任务入口'):
                list(entries(root))

    def test_resume(self):
        sample = (TEAM / 'agent-improvement-plan.md').read_text().split('```json')[1].split('```')[0]
        state = json.loads(sample)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / state['task_id']
            (folder / 'roles').mkdir(parents=True)
            (folder / 'task.md').write_text('离线恢复测试')
            for role in ['analyst', 'architect']:
                (folder / f'roles/{role}.md').write_text('示例交付')
            file = folder / 'state.json'
            file.write_text(sample)
            code = 'import sys,json;from validate_task import read_state,Path;print(json.dumps(read_state(Path(sys.argv[1]))))'
            restored = json.loads(subprocess.check_output([sys.executable, '-B', '-c', code, folder], cwd=HERE))
            self.assertEqual(restored, state)
            for changes in [dict(status='completed'), dict(blockers=[]), dict(status='invalid'),
                            dict(contract_version=0), dict(task_id='wrong')]:
                file.write_text(json.dumps(state | changes))
                with self.assertRaises(ValueError):
                    read_state(folder)
            for role, dependency in [('analyst', 'analyst'), ('analyst', 'engineer')]:
                altered = json.loads(sample)
                altered['roles'][role]['depends_on'] = [dependency]
                file.write_text(json.dumps(altered))
                with self.assertRaises(ValueError):
                    read_state(folder)
            altered = json.loads(sample)
            altered['roles']['quality'] = dict(status='completed', output='roles/quality.md')
            (folder / 'roles/quality.md').write_text('验收示例')
            altered.update(artifact_version='v2', reviewed_version='v1')
            file.write_text(json.dumps(altered))
            with self.assertRaisesRegex(ValueError, '验收版本'):
                read_state(folder)
            file.write_text(sample)
            (folder / 'roles/architect.md').unlink()
            with self.assertRaises(ValueError):
                read_state(folder)


if __name__ == '__main__':
    unittest.main(verbosity=2)
