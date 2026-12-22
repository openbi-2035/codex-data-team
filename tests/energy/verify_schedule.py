import sqlite3
import sys
import unittest
from contextlib import closing
from decimal import Decimal
from graphlib import CycleError, TopologicalSorter

from fixture import ROOT
from verify import EVENTS, HISTORY, RUNTIME, ZONE, expected, initialize, overwrite, run, seed, translate

sys.path.insert(0, str(ROOT / 'tools/energy'))
from schedule import CONFIG, PARAM, build_spec, compile_plan, read, render


def profile(mode):
    return read(CONFIG / 'profiles' / f'{mode}.json')


def spec_for(params, daily):
    config = read(CONFIG / 'workflow.json')
    plan = compile_plan(config, params, daily)
    return build_spec(config, plan, params, read(CONFIG / 'bindings.example.json'), daily)['spec']


def failif(condition, message):
    if condition:
        raise ValueError(message)
    return True


def execute(db, params, daily=False, stop_after=None):
    spec = spec_for(params, daily)
    nodes = {item['id']: item for item in spec['nodes']}
    producer = {n['outputs']['nodeOutputs'][0]['data']: i for i, n in nodes.items()}
    graph = {e['nodeId']: [producer[d['output']] for d in e['depends']
                           if d['type'] == 'Normal' and d['output'] in producer] for e in spec['flow']}
    for i in TopologicalSorter(graph).static_order():
        node = nodes[i]
        script = node['script']
        values = {p['name']: params[p['name']] if p['type']=='System' else p['value'] for p in script['parameters']}
        if set(PARAM.findall(script['content'])) != set(values):
            raise ValueError(node['name'])
        sql = render(script['content'], values)
        try:
            with db:
                if 'FAILIF(' in sql:
                    db.execute(translate(sql, params['bizdate'])).fetchall()
                else:
                    overwrite(db, sql, params['bizdate'])
        except sqlite3.OperationalError as error:
            if 'user-defined function raised exception' not in str(error):
                raise
            raise RuntimeError(node['name']) from error
        if node['name'].endswith('_' + str(stop_after)):
            raise InterruptedError(node['name'])


class Scheduling(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.create_function('failif', 2, failif)
        initialize(self.db)
        for path in CONFIG.glob('*/ddl.sql'):
            ddl = path.read_text().replace(') PARTITIONED BY (pt STRING)', ', pt STRING NOT NULL)')
            self.db.executescript(ddl.replace('STRING', 'TEXT'))
        self.full, self.delta, self.backfill = map(profile, ('full', 'incremental', 'backfill'))
        for p in [self.full, self.delta, self.backfill]:
            seed(self.db, p['bizdate'])
        self.db.execute(f"DELETE FROM {EVENTS} WHERE pt='20260401' AND batch='2'")
        self.db.commit()

    def rows(self, table, pt):
        return sorted(self.db.execute(f'SELECT * FROM {table} WHERE pt=?', (pt,)))

    def days(self, pt):
        return [r[0] for r in self.rows('ctl_energy_affected_date', pt)]

    def same_as_full(self, params):
        pt = params['bizdate']
        names = [r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")
                 if r[0].startswith(('ads_', 'dws_'))]
        self.assertEqual(len(names), 7)
        self.db.commit()
        with closing(sqlite3.connect(':memory:')) as reference:
            initialize(reference)
            self.db.backup(reference)
            for table in names:
                reference.execute(f'DELETE FROM {table} WHERE pt=?', (pt,))
            run(reference, pt, events=params['events_rows'], runtime=params['runtime_rows'])
            for name in names:
                rebuilt = sorted(reference.execute(f'SELECT * FROM {name} WHERE pt=?', (pt,)))
                self.assertEqual(self.rows(name, pt), rebuilt, name)

    def test_no_changes(self):
        execute(self.db, self.full)
        execute(self.db, self.delta)
        params = dict(self.delta, bizdate='20260403', prev_pt='20260402', batch_id='third')
        execute(self.db, params)
        self.assertFalse(self.days('20260403'))
        self.same_as_full(params)

    def test_all_deleted(self):
        execute(self.db, self.full)
        execute(self.db, self.delta)
        self.db.execute(f"""INSERT INTO {EVENTS}
            SELECT '2',gateway,event_id,'3','D',meter,ts_utc,wh,pt
            FROM {EVENTS} WHERE pt='20260403' AND batch='1' AND event_id <> 'f'
            UNION ALL
            SELECT '2','G1','g','3','D','M1','2026-04-02T09:00:00Z','200','20260403'""")
        params = dict(self.delta, bizdate='20260403', prev_pt='20260402', batch_id='third', events_rows=21)
        execute(self.db, params)
        self.assertFalse(self.rows(ZONE,'20260403'))
        self.assertEqual(len(self.rows('ads_energy_quality_1d','20260403')), 7)
        self.same_as_full(params)

    def test_daily_and_backfill(self):
        execute(self.db, self.full)
        before = self.rows(ZONE, '20260401')
        self.db.execute("INSERT INTO ctl_energy_input VALUES ('energy_02',2,3,13,10,'20260402')")
        execute(self.db, self.delta, daily=True)
        self.assertEqual(self.days('20260402'), ['2026-04-01','2026-04-02'])
        self.assertEqual(len(self.rows('ctl_energy_event_change', '20260402')), 6)
        self.assertEqual(before, self.rows(ZONE, '20260401'))
        actual = [r[:2]+tuple(Decimal(str(x)) if x is not None else None for x in r[2:-1])
                  for r in self.rows(ZONE, '20260402')]
        self.assertEqual(actual, expected())
        self.same_as_full(self.delta)
        execute(self.db, self.backfill)
        self.assertEqual(self.days('20260403'), ['2026-04-02'])
        self.assertEqual(len(self.rows('ctl_energy_batch', '20260403')), 1)
        self.same_as_full(self.backfill)

    def test_guard_and_restart(self):
        with self.assertRaisesRegex(RuntimeError, 'baseline'):
            execute(self.db, self.delta)
        execute(self.db, self.full)
        with self.assertRaisesRegex(RuntimeError, 'window_check'):
            execute(self.db, dict(self.backfill, prev_pt='20260401'))
        self.assertFalse(self.rows('ctl_energy_batch', '20260403'))
        with self.assertRaises(InterruptedError):
            execute(self.db, self.delta, stop_after='zone_ads')
        self.assertTrue(self.rows(ZONE,'20260402'))
        self.assertFalse(self.rows('ctl_energy_batch','20260402'))
        execute(self.db, self.delta)
        with self.assertRaisesRegex(RuntimeError, 'open_batch'):
            execute(self.db, self.delta)
        self.same_as_full(self.delta)

    def test_manifest_and_dqc(self):
        execute(self.db, self.full)
        with self.assertRaisesRegex(RuntimeError, 'open_batch'):
            execute(self.db, self.delta, daily=True)
        self.db.execute("INSERT INTO ctl_energy_input VALUES ('bad',2,3,12,10,'20260402')")
        self.db.commit()
        with self.assertRaisesRegex(RuntimeError, 'snapshot'):
            execute(self.db, self.delta, daily=True)
        self.db.execute(f"UPDATE {EVENTS} SET rev='1' WHERE event_id='b' AND pt='20260402'")
        self.db.commit()
        with self.assertRaisesRegex(RuntimeError, 'event_check'):
            execute(self.db, self.delta)
        self.assertFalse(self.rows('ctl_energy_batch','20260402'))

    def test_incomplete_baseline(self):
        execute(self.db, self.full)
        execute(self.db, self.delta)
        self.db.execute(f"DELETE FROM {EVENTS} WHERE pt='20260403' AND op='D'")
        self.db.commit()
        for table in ['dwd_energy_meter_event_version_di', EVENTS]:
            with self.subTest(table=table):
                with closing(sqlite3.connect(':memory:')) as damaged:
                    self.db.backup(damaged)
                    damaged.create_function('failif', 2, failif)
                    initialize(damaged)
                    damaged.execute(f"DELETE FROM {table} WHERE pt='20260402'")
                    damaged.commit()
                    with self.assertRaisesRegex(RuntimeError, 'baseline'):
                        execute(damaged, dict(self.backfill, events_rows=12, window_start='2026-04-01'))
                    self.assertEqual(damaged.execute("SELECT COUNT(*) FROM ctl_energy_batch WHERE pt='20260403'").fetchone(), (0,))

    def test_missing_tombstone(self):
        execute(self.db, self.full)
        execute(self.db, self.delta)
        self.db.execute(f"DELETE FROM {EVENTS} WHERE pt='20260403' AND op='D'")
        self.db.commit()
        with self.assertRaisesRegex(RuntimeError, 'history_check'):
            execute(self.db, dict(self.backfill, events_rows=12))

    def test_unchanged_and_corrupt_baseline(self):
        execute(self.db, self.full)
        execute(self.db, self.delta)
        params = dict(self.delta, bizdate='20260403', prev_pt='20260402', batch_id='third')
        self.db.execute("DELETE FROM dws_runtime_device_slot_1d WHERE pt='20260402' AND run_seconds=0")
        self.db.commit()
        with self.assertRaisesRegex(RuntimeError, 'slot_balance'):
            execute(self.db, params)
        self.assertFalse(self.days('20260403'))
        self.assertFalse(self.rows('ctl_energy_batch', '20260403'))

    def test_runtime_change(self):
        execute(self.db, self.full)
        execute(self.db, self.delta)
        self.db.execute(f"UPDATE {RUNTIME} SET seconds='200' WHERE pt='20260403' AND ts_utc='2026-04-01T08:45:00Z'")
        execute(self.db, dict(self.delta, bizdate='20260403', prev_pt='20260402', batch_id='third'))
        self.assertEqual(self.days('20260403'), ['2026-04-01'])
        self.same_as_full(self.backfill)

    def test_history_change(self):
        execute(self.db, self.full)
        execute(self.db, self.delta)
        self.db.execute(f"UPDATE {HISTORY} SET zone='West' WHERE pt='20260403' AND zone='North' AND asset='A01'")
        execute(self.db, dict(self.delta, bizdate='20260403', prev_pt='20260402', batch_id='third'))
        self.assertEqual(self.days('20260403'), ['2026-04-01'])
        self.same_as_full(self.backfill)

    def test_config(self):
        manual, daily = spec_for(self.full, False), spec_for(self.delta, True)
        self.assertEqual((len(manual['nodes']), len(daily['nodes'])), (25, 30))
        self.assertEqual(daily['flow'][0]['depends'][-1]['type'], 'CrossCycleDependsOnOtherNode')
        self.assertEqual(daily['flow'][0]['depends'][-1]['output'], daily['nodes'][-1]['outputs']['nodeOutputs'][0]['data'])
        self.assertEqual(manual['nodes'][0]['trigger']['type'], 'Manual')
        for change in [dict(window_start='2026-02-30'),dict(prev_pt='20260403'),dict(batch_id="bad'"),dict(events_rows=-1)]:
            with self.assertRaises(ValueError):
                spec_for(dict(self.backfill, **change), False)
        config = read(CONFIG / 'workflow.json')
        config['nodes']['asset']['needs'] = ['ready']
        with self.assertRaises(CycleError):
            compile_plan(config, self.full, False)


if __name__ == '__main__':
    unittest.main(verbosity=2)
