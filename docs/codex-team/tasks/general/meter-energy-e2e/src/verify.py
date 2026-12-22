"""从合成 CSV 独立复算预期值，检查 SQLite 交付的输出和失败恢复。"""
import csv
import hashlib
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pipeline

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('day', 'zone', 'events', 'meters', 'wh', 'peak_wh', 'peak_share')


def read(name):
    with (ROOT / 'inputs' / name).open(newline='') as stream:
        return list(csv.DictReader(stream))


def expected(rows, locations):
    latest = {}
    for r in sorted(rows, key=lambda item: int(item['rev'])):
        latest[r['gateway'], r['event_id']] = r
    groups = defaultdict(list)
    for r in latest.values():
        if r['op'] == 'D':
            continue
        meter = r['gateway'], r['meter']
        utc = r['ts_utc']
        local = datetime.fromisoformat(utc.replace('Z', '+00:00')) + timedelta(hours=8)
        zone, = (d['zone'] for d in locations if meter == (d['gateway'], d['meter'])
                 and d['start_utc'] <= utc < d['end_utc'])
        groups[local.date().isoformat(), zone].append((meter, int(r['wh']), 17 <= local.hour < 20))
    results = []
    for key, values in sorted(groups.items()):
        total = sum(wh for _, wh, _ in values)
        peak = sum(wh for _, wh, high in values if high)
        ratio = float((Decimal(peak) / total).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)) if total else None
        results.append((*key, len(values), len({m for m, _, _ in values}), total, peak, ratio))
    return results


def baseline():
    groups = defaultdict(list)
    with (ROOT / 'evidence/baseline.csv').open(newline='') as stream:
        for row in csv.DictReader(stream):
            ratio = float(row['peak_share']) if row['peak_share'] else None
            groups[row['phase']].append((row['day'], row['zone'], *(int(row[f]) for f in FIELDS[2:6]), ratio))
    return groups


def equal(name, actual, target):
    if actual != target:
        raise AssertionError((name, actual, target))
    return actual


def rejected(db, batch):
    before = pipeline.report(db)
    try:
        pipeline.apply(db, batch)
    except (ValueError, sqlite3.IntegrityError) as error:
        equal('回滚', pipeline.report(db), before)
        equal('事务结束', db.in_transaction, False)
        return type(error).__name__
    raise AssertionError('异常批次未拒绝')


def main():
    rows = read('events.csv')
    locations = read('locations.csv')
    first = [r for r in rows if r['batch'] == '1']
    delta = [r for r in rows if r['batch'] == '2']
    target = expected(rows, locations)
    frozen = baseline()
    equal('初装预期', expected(first, locations), frozen['initial'])
    equal('更正预期', target, frozen['corrected'])
    result = {}
    with closing(sqlite3.connect(':memory:')) as db:
        pipeline.init(db, locations)
        for name, batch, oracle in [
            ('initial', first, expected(first, locations)),
            ('corrected', delta, target),
            ('replayed', rows[::-1], target)
        ]:
            pipeline.apply(db, batch)
            result[name] = equal(name, pipeline.report(db), oracle)
        bad = dict(first[0], wh='999')
        extra = dict(first[0], event_id='extra')
        result['conflict'] = rejected(db, [extra, bad])
        result['missing'] = rejected(db, [extra, dict(first[0], event_id='missing', meter='M9')])
        pipeline.apply(db, first)
        equal('旧版回放', pipeline.report(db), target)
        result['after_failure'] = '通过'
        result['same_batch_conflict'] = rejected(db, [extra, dict(extra, wh='200')])
        for key, value in [('wh', '-1'), ('rev', '0'), ('op', 'Z'), ('meter', ''), ('ts_utc', 'not-a-time')]:
            result['invalid_' + key] = rejected(db, [extra, dict(first[0], event_id='err', **{key: value})])
        pipeline.apply(db, [dict(extra, wh='0', rev='10'), dict(extra, rev='9')])
        equal('数字排序', pipeline.report(db), expected(rows + [dict(extra, wh='0', rev='10')], locations))
        pipeline.apply(db, [dict(extra, rev='11', op='D')])
        equal('墓碑', pipeline.report(db), target)
        result['numeric_revision'] = '通过'
    with closing(sqlite3.connect(':memory:')) as db:
        pipeline.init(db, locations + [dict(locations[0], zone='Overlap')])
        pipeline.apply(db, [rows[4]])
        result['overlap'] = rejected(db, [first[0]])
    with closing(sqlite3.connect(':memory:')) as db:
        pipeline.init(db, locations)
        pipeline.apply(db, rows[::-1])
        result['restored'] = equal('空库逆序恢复', pipeline.report(db), target)
    with closing(sqlite3.connect(':memory:')) as db:
        all_zones = [dict(item, zone='All') for item in locations]
        pipeline.init(db, all_zones)
        pipeline.apply(db, rows)
        result['daily_cross_zone'] = equal('跨区重算', pipeline.report(db), [
            ('2026-04-01', 'All', 4, 2, 1050, 750, 0.714286),
            ('2026-04-02', 'All', 3, 2, 800, 200, 0.250000)
        ])
    result['sha256'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted([*ROOT.glob('inputs/*.csv'), ROOT / 'src/pipeline.py'])}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
