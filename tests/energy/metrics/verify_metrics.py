import shutil
import sqlite3
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'tests/energy'), str(ROOT / 'tools/metrics')]
import registry
import verify_schedule as sched
from verify import EVENTS, ZONE, expected, initialize, overwrite, seed, translate

BASE = registry.DEFAULT
SQL = BASE.parent / 'maxcompute/metrics'
NEW = 'ads_energy_zone_dashboard_v2_1d'
PT = '20260402'


class Catalog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name) / 'energy/metrics'
        shutil.copytree(BASE.parent, self.base.parent)
        self.data = registry.build(self.base, False, False, None)

    def change(self, name, **changes):
        path = self.base / name
        content = registry.read(path)
        content.update(changes)
        path.write_text(registry.dump(content))

    def test_inventory(self):
        items = self.data['definitions']
        self.assertEqual((13, 15), (len({i['metric_id'] for i in items.values()}), len(items)))
        self.assertEqual(registry.compare(self.data, 'zone-1.0.0', 'zone-2.0.0'),
                         {'energy.' + key: ['1.0.0', '2.0.0'] for key in ['peak_energy_wh', 'peak_share']})
        affected = registry.impact(self.data, 'energy.peak_energy_wh@2.0.0')
        self.assertEqual(affected['consumers'], ['运营峰段试算'])
        self.assertEqual(len(affected['metrics']), 2)
        self.assertEqual(len(registry.impact(self.data, 'energy.energy_wh@1.0.0')['consumers']), 3)

    def test_frozen(self):
        self.change('definitions/peak_energy_wh/1.0.0.json', window=[15, 19])
        with self.assertRaisesRegex(ValueError, '冻结'):
            registry.build(self.base, True, True, None)

    def test_baseline(self):
        self.change('definitions/energy_wh/1.0.0.json', unit='kWh')
        (self.base / 'versions.lock.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, '冻结'):
            registry.build(self.base, True, True, BASE / 'versions.lock.json')

    def test_dependency(self):
        self.change('definitions/peak_share/2.0.0.json',
                    dependencies=['energy.peak_energy_wh@1.0.0', 'energy.energy_wh@1.0.0'])
        with self.assertRaisesRegex(ValueError, '冲突'):
            registry.load_registry(self.base)

    def test_cycle_missing_field(self):
        path = 'definitions/energy_wh/1.0.0.json'
        for change in [dict(dependencies=['energy.peak_share@1.0.0']),
                       dict(dependencies=['energy.absent@1.0.0']), dict(dependencies=[], sources=['bad'])]:
            self.change(path, **change)
            with self.assertRaises(ValueError):
                registry.load_registry(self.base)

    def test_table_conflict(self):
        rel = self.data['releases']['zone-2.0.0'].copy()
        rel.update(table=ZONE, release_id='zone-3.0.0')
        (self.base / 'releases/zone-3.0.0.json').write_text(registry.dump(rel))
        with self.assertRaisesRegex(ValueError, '同表版本冲突'):
            registry.build(self.base, True, True, None)

    def test_service(self):
        self.change('releases/device-1.0.0.json', metrics={})
        with self.assertRaisesRegex(ValueError, '服务列'):
            registry.load_registry(self.base)

    def test_switch_rollback(self):
        for release in ['zone-2.0.0', 'zone-1.0.0', 'device-1.0.0']:
            self.change('consumers.json', 经营区域日报=dict(service='zone', release=release))
            if release.startswith('device'):
                with self.assertRaisesRegex(ValueError, '绑定'):
                    registry.build(self.base, True, False, None)
                continue
            registry.build(self.base, True, False, None)
            data = registry.build(self.base, False, False, None)
            self.assertEqual(data['consumers']['经营区域日报']['release'], release)
        self.assertEqual((self.base / 'catalog.json').read_bytes(), (BASE / 'catalog.json').read_bytes())


class Services(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.create_function('failif', 2, sched.failif)
        initialize(self.db)
        for path in [*sched.CONFIG.glob('*/ddl.sql'), SQL / 'ddl.sql']:
            ddl = path.read_text().replace(') PARTITIONED BY (pt STRING)', ', pt STRING NOT NULL)')
            self.db.executescript(ddl.replace('STRING', 'TEXT'))
        for mode in ['full', 'incremental']:
            params = sched.profile(mode)
            pt = params['bizdate']
            seed(self.db, pt)
            if mode == 'full':
                self.db.execute(f"DELETE FROM {EVENTS} WHERE pt=? AND batch='2'", (pt,))
            sched.execute(self.db, params)
            self.assertEqual(self.db.execute('SELECT status_code FROM ctl_energy_batch WHERE pt=?',
                                             (pt,)).fetchall(), [('READY',)])
            self.compute(pt)

    def compute(self, pt):
        with self.db:
            overwrite(self.db, (SQL / 'zone_v2.sql').read_text(), pt)
            self.assertEqual(self.errors(pt), [])

    def errors(self, pt):
        return self.db.execute(translate((SQL / 'compare.sql').read_text(), pt)).fetchall()

    def rows(self, table, pt):
        return sorted(tuple(row[:2]) + tuple(Decimal(str(x)) if x is not None else None for x in row[2:-1])
                      for row in self.db.execute(f'SELECT * FROM {table} WHERE pt=?', (pt,)))

    def test_replay(self):
        before = self.rows(NEW, '20260401')
        self.assertEqual(self.rows(ZONE, PT), expected())
        target = []
        peaks = {('2026-04-01', 'North'): (300, '1'), ('2026-04-01', 'ALL'): (1050, '1'),
                 ('ALL', 'ALL'): (1250, '0.675676')}
        for row in expected():
            if row[:2] in peaks:
                wh, share = peaks[row[:2]]
                row = row[:5] + (wh, Decimal(share)) + row[7:]
            target.append(row)
        self.assertEqual(self.rows(NEW, PT), target)
        self.compute(PT)
        self.assertEqual(self.rows(NEW, PT), target)
        self.assertEqual(self.rows(NEW, '20260401'), before)
        self.assertEqual(self.rows(ZONE, PT), expected())

    def test_broken_rows(self):
        for table in [ZONE, NEW]:
            for statement in [f'DELETE FROM {table}', f'INSERT INTO {table} SELECT * FROM {table}',
                              f'UPDATE {table} SET peak_share=NULL', f'UPDATE {table} SET device_cnt=9']:
                self.db.execute(statement + " WHERE pt=? AND biz_day='ALL'", (PT,))
                self.assertTrue(self.errors(PT))
                self.assertFalse(self.errors('20260401'))
                self.db.rollback()

    def test_boundaries(self):
        windows = [registry.read(BASE / f'definitions/peak_energy_wh/{v}.0.0.json')['window'] for v in [1, 2]]
        for time in ['07:45', '08:00', '08:45', '09:00', '11:45', '12:00', '12:45', '13:00']:
            self.db.execute(f"UPDATE {EVENTS} SET ts_utc=? WHERE event_id='g' AND pt=?",
                            ('2026-04-02T' + time + ':00Z', PT))
            sched.run(self.db, PT)
            self.compute(PT)
            hour = int(time[:2]) + 8
            for table, (start, end) in zip([ZONE, NEW], windows, strict=True):
                value, = self.db.execute(f"SELECT peak_energy_wh FROM {table} WHERE pt=? "
                                         "AND biz_day='2026-04-02' AND zone_code='ALL'", (PT,)).fetchone()
                self.assertEqual(value, 200 if start <= hour < end else 0, time)


if __name__ == '__main__':
    unittest.main(verbosity=2)
