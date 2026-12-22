import re
import sqlite3
import unittest
from datetime import date, timedelta
from decimal import Decimal

from fixture import BASE, SOURCES, read_rows, seed_sql

WRITE = re.compile(r"INSERT OVERWRITE TABLE (\w+) PARTITION \(pt='(\w+)'\)", re.I)
ZONE = 'ads_energy_zone_dashboard_1d'
EVENTS = 'ods_energy_meter_event_di'
RUNTIME = 'ods_device_runtime_di'
HISTORY = 'ods_device_zone_df'
ASSETS = 'ods_device_asset_df'


def initialize(db):
    db.create_function('regexp', 2, lambda pattern, s: s is not None and bool(re.search(pattern, s)))
    db.create_function('to_date', 2, lambda s, fmt: date.fromisoformat(s).isoformat())
    db.create_function('dateadd', 3, lambda s, n, unit: (date.fromisoformat(s) + timedelta(days=n)).isoformat())
    db.create_function('to_char', 2, lambda s, fmt: s)
    for path in sorted((BASE / 'ddl').glob('*.sql')):
        ddl = re.sub(r'\) PARTITIONED BY \(pt STRING\)', ', pt STRING NOT NULL)', path.read_text())
        db.executescript(ddl.replace('STRING', 'TEXT'))


def translate(sql, bizdate):
    sql = sql.replace('${bizdate}', bizdate).strip().removesuffix(';')
    sql = re.sub(r'\bRLIKE\b', 'REGEXP', sql, flags=re.I)
    return re.sub(r'DECIMAL\(\d+,\s*\d+\)', 'REAL', sql, flags=re.I)


def overwrite(db, sql, bizdate):
    sql = translate(sql, bizdate)
    match = WRITE.search(sql)
    if not match or match[2] != bizdate:
        raise ValueError(sql)
    table = match[1]
    db.execute(f'DELETE FROM {table} WHERE pt=?', (bizdate,))
    db.execute(sql[:match.start()] + f'INSERT INTO {table} SELECT q.*, ? FROM (' + sql[match.end():] + ') q', (bizdate,))


def plan():
    files = [p for folder in ('dqc', 'etl', 'reconciliation') for p in (BASE / folder).glob('*.sql')]
    return sorted(files, key=lambda p: (int(p.name[:2]), p.parent.name, p.name))


class GateError(ValueError):
    pass


def check_snapshot(db, bizdate, counts):
    sql = (BASE / 'dqc/00_snapshot.sql').read_text()
    for source, count in counts.items():
        sql = sql.replace('${' + source + '_rows}', str(count))
    return db.execute(translate(sql, bizdate)).fetchall()


def run(db, bizdate, **overrides):
    counts = {k: len(read_rows(k)[1]) for k in SOURCES}
    counts.update(overrides)
    mismatches = check_snapshot(db, bizdate, counts)
    if mismatches:
        raise GateError('snapshot', mismatches)
    with db:
        for path in plan():
            if path.name in ('00_snapshot.sql', '15_v2_export.sql'):
                continue
            sql = path.read_text()
            if path.parent.name == 'etl':
                overwrite(db, sql, bizdate)
                continue
            problem = db.execute(translate(sql, bizdate)).fetchone()
            if problem:
                raise GateError(path.name, problem)


def seed(db, bizdate):
    for source, table in SOURCES.items():
        fields, _ = read_rows(source)
        actual = [r[1] for r in db.execute(f'PRAGMA table_info({table})')]
        if actual != fields + ['pt']:
            raise ValueError(source, actual)
        overwrite(db, seed_sql(source, table), bizdate)
    db.commit()


def expected():
    _, rows = read_rows('expected')
    return sorted(tuple(row[:2]) + tuple(Decimal(x) if x else None for x in row[2:]) for row in rows)


class Energy(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        initialize(self.db)
        seed(self.db, '20260402')

    def dashboard(self, bizdate):
        sql = (BASE / 'reconciliation/15_v2_export.sql').read_text()
        rows = self.db.execute(translate(sql, bizdate) + ' ORDER BY biz_day,zone_code')
        self.assertEqual([c[0] for c in rows.description], read_rows('expected')[0])
        return [r[:2] + tuple(Decimal(str(x)) if x is not None else None for x in r[2:]) for r in rows]

    def test_rebuild(self):
        run(self.db, '20260402')
        self.assertEqual(self.dashboard('20260402'), expected())
        tables = [r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        before = {t: sorted(self.db.execute(f'SELECT * FROM {t}')) for t in tables}
        run(self.db, '20260402')
        for t in tables:
            self.assertEqual(before[t], sorted(self.db.execute(f'SELECT * FROM {t}')), t)
        self.assertEqual(self.db.execute('SELECT issue_code,energy_wh,run_seconds FROM ads_energy_quality_1d ORDER BY 1,2').fetchall(),
                         [('MISSING', 200, None), ('RUNTIME_ONLY', None, 180), ('ZERO', 0, 0), ('ZERO', 400, 0)])
        self.assertEqual(self.db.execute('SELECT biz_day,asset_id,energy_wh,wh_per_hour FROM ads_energy_device_dashboard_1d ORDER BY 1,2').fetchall(),
                         [('2026-04-01', 'A01', 850, 1080), ('2026-04-01', 'A02', 200, None),
                          ('2026-04-02', 'A01', 800, 2133.333333), ('2026-04-02', 'A02', 0, None)])

    def test_revision_and_isolation(self):
        seed(self.db, '20260401')
        self.db.execute(f"DELETE FROM {EVENTS} WHERE pt='20260401' AND batch='2'")
        run(self.db, '20260401', events=8)
        initial = self.dashboard('20260401')
        self.assertEqual([r[4] for r in initial if r[1]=='ALL'], [1550, 0, 1550])
        run(self.db, '20260402')
        self.assertEqual(self.dashboard('20260402'), expected())
        self.assertEqual(self.dashboard('20260401'), initial)
        self.assertEqual(self.db.execute("SELECT event_id,biz_day,energy_wh FROM dwd_energy_meter_event_di WHERE pt='20260402' AND event_id IN ('d','f')").fetchall(),
                         [('d', '2026-04-02', 600)])

    def test_two_events_one_slot(self):
        self.db.execute(f"INSERT INTO {EVENTS} VALUES ('2','G1','extra','1','U','M1','2026-04-01T08:45:00Z','1','20260402')")
        run(self.db, '20260402', events=14)
        self.assertEqual(self.db.execute(f"SELECT event_cnt,slot_cnt,energy_wh,run_seconds FROM {ZONE} WHERE biz_day='ALL'").fetchone(),
                         (8, 7, 1851, 2850))

    def test_missing_batch(self):
        self.db.execute(f"DELETE FROM {EVENTS} WHERE batch='2'")
        with self.assertRaisesRegex(GateError, 'snapshot'):
            run(self.db, '20260402')

    def test_balance_failure(self):
        run(self.db, '20260402')
        self.db.execute(f"UPDATE {ZONE} SET energy_wh=0 WHERE zone_code='South'")
        sql = (BASE / 'reconciliation/14_balance.sql').read_text()
        self.assertEqual(len(self.db.execute(translate(sql, '20260402')).fetchall()), 2)

    def test_invalid_inputs(self):
        cases = {
            'DUPLICATE_SOURCE': f"INSERT INTO {ASSETS} VALUES ('G1','M1','A03','20260402')",
            'DUPLICATE_ASSET': f"INSERT INTO {ASSETS} VALUES ('G3','M1','A01','20260402')",
            'INVALID_ZONE_HISTORY': f"UPDATE {HISTORY} SET end_utc='2026-04-01T09:15:00Z' WHERE zone='North' AND asset='A01'",
            'ZONE_MATCH': f"DELETE FROM {HISTORY} WHERE zone='South'",
            'INVALID_UTC': f"UPDATE {EVENTS} SET ts_utc='2026-02-29T09:00:00Z'",
            'INVALID_EVENT': f"UPDATE {EVENTS} SET gateway='UNKNOWN'",
            'VERSION_CONFLICT': f"UPDATE {EVENTS} SET rev='1' WHERE event_id='b'",
            'INVALID_SEGMENT': f"UPDATE {RUNTIME} SET seconds='-1'",
            'SEGMENT_CONFLICT': f"INSERT INTO {RUNTIME} VALUES ('G1','M1','2026-04-01T08:45:00Z','s1','250','20260402')",
            'DURATION_OVERFLOW': f"UPDATE {RUNTIME} SET seconds='601' WHERE segment='s2'",
        }
        for code, change in cases.items():
            with self.subTest(code=code):
                seed(self.db, '20260402')
                self.db.execute(change)
                counts = {
                    'DUPLICATE_SOURCE': {'assets': 3}, 'DUPLICATE_ASSET': {'assets': 3},
                    'ZONE_MATCH': {'zones_v2': 2}, 'SEGMENT_CONFLICT': {'runtime': 11},
                }.get(code, {})
                with self.assertRaisesRegex(GateError, code):
                    run(self.db, '20260402', **counts)


if __name__ == '__main__':
    unittest.main(verbosity=2)
