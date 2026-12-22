"""SQLite 半开时间区间，以 UTC+8 当地日零点为第 0 个槽。"""
import argparse
import hashlib
import json
import sqlite3
import statistics
import tempfile
import time
from contextlib import closing
from pathlib import Path

from metrics import aggregate, KEYS

ASSETS, DAYS, STEPS = 128, 90, 96
N = ASSETS * DAYS * STEPS
BASE = """
CREATE TABLE power(id INTEGER PRIMARY KEY, rev INTEGER, asset INTEGER, slot INTEGER,
                   day INTEGER, zone INTEGER, wh INTEGER, peak_wh INTEGER);
CREATE TABLE history(id INTEGER, rev INTEGER, asset INTEGER, slot INTEGER, wh INTEGER,
                     PRIMARY KEY(id,rev)) WITHOUT ROWID;
CREATE TABLE runtime(asset INTEGER, slot INTEGER, segment INTEGER, seconds INTEGER,
                     PRIMARY KEY(asset,slot,segment)) WITHOUT ROWID;
CREATE TEMP TABLE dirty(day INTEGER,zone INTEGER,PRIMARY KEY(day,zone)) WITHOUT ROWID;
CREATE TEMP TABLE affected(day INTEGER PRIMARY KEY);
CREATE TEMP TABLE aligned(day,zone,asset,slot,events,wh,peak_wh,seconds);
CREATE TEMP TABLE result AS SELECT 0 AS day,0 AS zone,0 AS events,0 AS meters,0 AS wh,
  0 AS peak_wh,0 AS peak_share,0 AS slots,0 AS paired,0 AS missing,0 AS zero,
  0 AS matched_wh,0 AS run_seconds,0 AS wh_per_hour,0 AS pair_rate WHERE 0;
CREATE UNIQUE INDEX result_key ON result(day,zone);
"""
FULL = 'power AS p'
LOCAL = 'dirty AS d CROSS JOIN power AS p INDEXED BY by_partition ON p.day=d.day AND p.zone=d.zone'
DAILY = 'affected AS d CROSS JOIN power AS p INDEXED BY by_partition ON p.day=d.day'
SLOTS = """
INSERT INTO aligned
WITH energy AS (
 SELECT p.day,p.zone,p.asset,p.slot,count(*) AS events,sum(p.wh) AS wh,sum(p.peak_wh) AS peak_wh
 FROM {source} GROUP BY p.day,p.zone,p.asset,p.slot
)
SELECT e.day,e.zone,e.asset,e.slot,e.events,e.wh,e.peak_wh,
       (SELECT SUM(r.seconds) FROM runtime r WHERE r.asset=e.asset AND r.slot=e.slot)
FROM energy e
"""


def ensure(ok, label):
    if not ok:
        raise AssertionError(label)


def init(db):
    db.executescript(BASE)
    db.execute("""
        WITH RECURSIVE assets(a) AS (VALUES(0) UNION ALL SELECT a+1 FROM assets WHERE a<127),
        times(t) AS (VALUES(0) UNION ALL SELECT t+1 FROM times WHERE t<8639)
        INSERT INTO power
        SELECT a*8640+t,1,a,t,t/96,(a%8+(a<16 AND t>=3936))%8,
               (a*31+t*13)%997,CASE WHEN t%96 BETWEEN 68 AND 79 THEN (a*31+t*13)%997 ELSE 0 END
        FROM assets CROSS JOIN times
    """)
    db.execute("INSERT INTO history SELECT id,rev,asset,slot,wh FROM power")
    db.execute("CREATE INDEX by_partition ON power(day,zone,asset,slot)")
    db.execute("""INSERT INTO runtime SELECT asset,slot,1,
               CASE WHEN id%23=0 THEN 0 ELSE 300 END FROM power WHERE id%29<>0""")
    db.execute("""INSERT INTO runtime SELECT asset,slot,2,150 FROM power
                  WHERE id%29<>0 AND id%23<>0 AND id%3=0""")
    db.commit()


def key(asset, slot):
    day = slot // STEPS
    return day, (asset % 8 + int(asset < 16 and day >= 41)) % 8


def event(db, row):
    ident, rev, asset, slot, wh = row
    prior = db.execute("SELECT asset,slot,wh FROM history WHERE id=? AND rev=?", row[:2]).fetchone()
    if prior:
        if prior != row[2:]:
            raise ValueError('conflict')
        return
    db.execute("INSERT INTO history VALUES(?,?,?,?,?)", row)
    if db.execute("SELECT 1 FROM history WHERE id=? AND rev>?", row[:2]).fetchone():
        return
    db.execute("INSERT OR IGNORE INTO dirty SELECT day,zone FROM power WHERE id=?", (ident,))
    db.execute("DELETE FROM power WHERE id=?", (ident,))
    if wh is not None:
        day, zone = key(asset, slot)
        peak = wh if 68 <= slot % STEPS < 80 else 0
        db.execute("INSERT INTO power VALUES(?,?,?,?,?,?,?,?)", (ident,rev,asset,slot,day,zone,wh,peak))
        db.execute("INSERT OR IGNORE INTO dirty VALUES(?,?)", (day, zone))


def change(db, rows, durations):
    db.execute('DELETE FROM dirty')
    db.execute('DELETE FROM affected')
    for row in rows:
        event(db, row)
    for asset, slot, value in durations:
        old = db.execute("SELECT seconds FROM runtime WHERE asset=? AND slot=? AND segment=1",
                         (asset,slot)).fetchone()
        if old != (value,):
            db.execute("INSERT OR REPLACE INTO runtime VALUES(?,?,1,?)", (asset,slot,value))
            db.execute("INSERT OR IGNORE INTO dirty VALUES(?,?)", key(asset,slot))
    db.execute("INSERT INTO affected SELECT DISTINCT day FROM dirty")


def refresh(db, table, local):
    zone_sql = aggregate(db, 'aligned', ('day','zone'))
    day_sql = aggregate(db, 'aligned', ('day',))
    if local:
        db.execute(f"DELETE FROM {table} WHERE (day,zone) IN (SELECT day,zone FROM dirty)")
        db.execute(f"DELETE FROM {table} WHERE zone='ALL' AND day IN (SELECT day FROM affected)")
    else:
        db.execute(f"DELETE FROM {table}")
    db.execute('DELETE FROM aligned')
    db.execute(SLOTS.format(source=LOCAL if local else FULL))
    db.execute(f'INSERT INTO {table} ' + zone_sql)
    if local:
        db.execute('DELETE FROM aligned')
        db.execute(SLOTS.format(source=DAILY))
    db.execute(f'INSERT INTO {table} ' + day_sql)


def snapshot(db, name):
    rows = db.execute(f'SELECT {KEYS} FROM {name} ORDER BY day,zone').fetchall()
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def differences(db, left, right):
    return db.execute(f"SELECT count(*) FROM (SELECT {KEYS} FROM {left} EXCEPT SELECT {KEYS} FROM {right})").fetchone()[0]


def run(db, repeats):
    db.execute("PRAGMA temp_store=FILE")
    db.execute("PRAGMA cache_size=-32768")
    start = time.perf_counter()
    init(db)
    setup = time.perf_counter()-start
    def count(source):
        return db.execute("SELECT COUNT(*) FROM " + source).fetchone()[0]
    ensure(count('power') == N, 'base')
    before = count('runtime')
    with db:
        change(db, [(N,1,128,8640,73)], [])
        refresh(db,'result',False)
    initial = time.perf_counter()-start-setup
    ensure(count('result') == 812, 'singleton')
    db.execute("CREATE TEMP TABLE reference AS SELECT * FROM result WHERE 0")
    db.execute("CREATE UNIQUE INDEX ref_id ON reference(day,zone)")
    db.execute("CREATE TEMP TABLE original AS SELECT * FROM result")
    updates = [(a*8640+40*96+i,2,a,40*96+i,100+i) for a in range(8) for i in range(64)]
    updates += [(3935,2,0,3936,1001),(N,2,128,8640,None),(N+1,1,25,3950,83),
                (N,1,128,8640,73),updates[0]]
    durations = [(31,50*96+1,410)]
    ensure(len(set(updates))==len(updates)-1,'duplicate')
    t = time.perf_counter()
    with db:
        change(db,updates,durations)
        refresh(db,'result',True)
    apply_time = time.perf_counter()-t
    dirty = db.execute('SELECT day,zone FROM dirty ORDER BY day,zone').fetchall()
    ensure((40,0) in dirty and (41,1) in dirty and (90,0) in dirty and (50,7) in dirty,'dirty')
    ensure(not count('result WHERE day=90'), 'empty group')
    ensure(count('result') == 810,'new snapshot')
    ensure(count('power WHERE id=3935 AND day=41 AND zone=1')==1,'move')
    ensure(count(f'power WHERE id={N}')==0,'delete')
    ensure(count('power') == N+1,'insert')
    ensure(count("result WHERE day=50 AND zone=7 AND run_seconds <> (SELECT run_seconds FROM original WHERE day=50 AND zone=7)")==1,'runtime-only')
    digest = snapshot(db,'result')
    elapsed = {'local':[], 'full':[]}
    deltas = []
    for i in range(repeats):
        for mode in (['local','full'] if i%2==0 else ['full','local']):
            t = time.perf_counter()
            with db:
                refresh(db, 'result' if mode=='local' else 'reference', mode=='local')
            elapsed[mode].append(round(time.perf_counter()-t,6))
        delta = [differences(db,'result','reference'),differences(db,'reference','result')]
        ensure(delta == [0,0] and snapshot(db,'reference')==digest,'same snapshot')
        deltas.append(delta)
    plans = {k:[r[3] for r in db.execute('EXPLAIN QUERY PLAN '+SLOTS.format(source=v))]
             for k,v in [('zone',LOCAL),('day',DAILY),('full',FULL)]}
    access = [count(LOCAL),count(DAILY),count(FULL)]
    db.execute("""CREATE TEMP VIEW rebuilt AS
        WITH ranked AS (
          SELECT id,asset,slot,wh,row_number() OVER(PARTITION BY id ORDER BY rev DESC) AS n FROM history
        )
        SELECT id,asset,slot,wh FROM ranked WHERE n=1 AND wh IS NOT NULL""")
    observed = db.execute("""SELECT count(*) FROM rebuilt b LEFT JOIN power p ON b.id=p.id
                          WHERE p.asset IS NOT b.asset OR p.slot IS NOT b.slot OR p.wh IS NOT b.wh""").fetchone()[0]
    ensure(observed == 0 and count('rebuilt') == count('power'), 'rebuild from history')
    fragments = []
    for source in (LOCAL, DAILY, FULL):
        fragments.append(db.execute(f"""
          WITH slots AS (SELECT DISTINCT p.asset,p.slot FROM {source})
          SELECT count(*) FROM slots s CROSS JOIN runtime r ON r.asset=s.asset AND r.slot=s.slot
        """).fetchone()[0])
    changed_groups = differences(db,'result','original')
    history = count('history')
    with db:
        change(db,updates[::-1],durations)
        ensure(count('dirty')==0 and count('history')==history and snapshot(db,'result')==digest,'replay')
    try:
        with db:
            change(db,[(N+2,1,5,1,45),(N,1,128,8640,9)],[])
    except ValueError as exc:
        ensure(str(exc)=='conflict','conflict type')
    else:
        raise AssertionError('conflict not rejected')
    ensure(count('history')==history and count('power')==N+1 and count('dirty')==0,'rollback')
    return dict(rebuilt_mismatch=observed,runtime_rows=fragments,sqlite=sqlite3.sqlite_version,base=N,segments=before,initial_rows=812,
                power_deliveries=len(updates),duration_changes=len(durations),snapshot_events=count('power'),
                snapshot_segments=count('runtime'),history=history,dirty=dirty,changed_groups=changed_groups,
                setup_s=setup,initial_s=initial,apply_and_refresh_s=apply_time,refresh_s=elapsed,
                median_s={k:statistics.median(v) for k,v in elapsed.items()},
                local_zone_input=access[0],local_day_input=access[1],full_input=access[2],
                rows=count('result'),columns=len(KEYS.split(',')),bidirectional_diff=deltas,
                digest=digest,reverse_replay_dirty=0,conflict_rollback=True,empty_day_removed=True,
                plans=plans,db_bytes=db.execute('PRAGMA page_count').fetchone()[0]*db.execute('PRAGMA page_size').fetchone()[0])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--repeats',type=int,default=3)
    args=parser.parse_args()
    if args.repeats<1:
        parser.error('repeats >= 1')
    with tempfile.TemporaryDirectory() as directory:
        with closing(sqlite3.connect(Path(directory)/'energy.db')) as conn:
            print(json.dumps(run(conn,args.repeats),indent=2))
