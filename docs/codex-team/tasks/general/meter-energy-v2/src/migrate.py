"""只读取设备能耗两版输入。在新连接中逐行核对日报并演练视图切换。"""
import csv
import importlib.util
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from metrics import COLUMNS, aggregate
from model import build

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent / 'meter-energy-e2e'
INPUTS = ROOT / 'inputs'
LEGACY = ','.join(COLUMNS[:7])


def check(value, expected, label):
    if value != expected:
        raise AssertionError((label,value,expected))
    return value


def read(path):
    with path.open(newline='') as source:
        return list(csv.DictReader(source))


def output(rows):
    return [dict(zip(COLUMNS,row,strict=True)) for row in rows]


def v1():
    spec = importlib.util.spec_from_file_location('legacy', OLD/'src/pipeline.py')
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    for name in ('events.csv','locations.csv'):
        check((INPUTS/name).read_bytes(),(OLD/'inputs'/name).read_bytes(),name)
    with closing(sqlite3.connect(':memory:')) as db:
        previous.init(db, read(INPUTS/'locations.csv'))
        for batch in ('1','2'):
            previous.apply(db,[r for r in read(INPUTS/'events.csv') if r['batch']==batch])
        legacy = previous.report(db)
        return check(legacy,parse(OLD/'evidence/daily.csv'), 'v1 CSV')


def parse(path):
    return [tuple(v if key in ('day','zone') else None if not v else float(v)
                  for key,v in row.items()) for row in read(path)]


def switch(db, name, inject):
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('DROP VIEW IF EXISTS published')
        db.execute(f'CREATE VIEW published AS SELECT {LEGACY} FROM {name}')
        if inject:
            db.execute('SELECT day FROM missing_source')


def validate_bad_inputs():
    errors = {}
    changes = {
        'mapping_missing':('assets',1,None),
        'mapping_duplicate':('assets',1,'G1,M1,ZZ'),
        'asset_duplicate':('assets',1,'G3,M4,A01'),
        'overlap':('zones_v2',1,'A01,2026-04-01T00:00:00Z,2026-04-03T00:00:00Z,Other'),
        'gap':('zones_v2',1,None),
        'segment_conflict':('runtime',1,'G1,M1,2026-04-01T08:45:00Z,s1,301'),
        'duration_over':('runtime',1,'G1,M1,2026-04-01T08:45:00Z,s3,301'),
        'negative_seconds':('runtime',1,'G1,M1,2026-04-01T08:45:00Z,s3,-1'),
        'invalid_revision':('events',1,'1,G1,Z,0,U,M1,2026-04-01T10:00:00Z,1'),
        'negative_energy':('events',1,'1,G1,Z,1,U,M1,2026-04-01T10:00:00Z,-1'),
        'version_conflict':('events',1,'1,G1,b,1,U,M1,2026-04-01T09:00:00Z,9')
    }
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for case,(table,index,addition) in changes.items():
            for name in ('assets','runtime','events','zones_v2'):
                path=INPUTS/(name+'.csv')
                lines=path.read_text().splitlines()
                if name==table:
                    if addition:
                        lines.append(addition)
                    else:
                        del lines[index]
                (folder/path.name).write_text('\n'.join(lines)+'\n')
            with closing(sqlite3.connect(':memory:')) as db:
                try:
                    build(db,folder,'v2')
                except (ValueError,sqlite3.IntegrityError) as exc:
                    check(db.execute('SELECT count(*) FROM sqlite_master').fetchone()[0],0,case)
                    errors[case]=type(exc).__name__
                else:
                    raise AssertionError(case)
    return errors


def main():
    legacy = v1()
    modes = {}
    for mode in ('keys','v2'):
        with closing(sqlite3.connect(':memory:')) as db:
            build(db,INPUTS,mode)
            rows = []
            for group in [('day','zone'),('day',),()]:
                rows.extend(db.execute(aggregate(db,'aligned',group)).fetchall())
            modes[mode]=rows
            if mode=='keys':
                check([r[:7] for r in rows[:4]],legacy,'键迁移')
                continue
            check(rows,parse(INPUTS/'expected.csv'),'独立预期')
            check(modes['keys'][4:], rows[4:], '全区不变')
            orphan=db.execute('SELECT asset,slot,seconds FROM runtime_only').fetchall()
            check(orphan,[('A02','2026-04-02T09:00:00Z',180)],'单侧')
            db.execute('CREATE TEMP TABLE raw(asset,slot,seconds)')
            keys={(r['gateway'],r['meter']):r['asset'] for r in read(INPUTS/'assets.csv')}
            db.executemany('INSERT INTO raw VALUES(?,?,?)',
                           [(keys[r['gateway'],r['meter']],r['ts_utc'],int(r['seconds']))
                            for r in read(INPUTS/'runtime.csv')])
            joins={table: db.execute(f"""SELECT count(*),sum(e.wh) FROM energy e
                    LEFT JOIN {table} r ON e.asset=r.asset AND e.slot=r.slot""").fetchone()
                   for table in ['raw','fragments','durations']}
            check(joins,dict(raw=(10,2250),fragments=(9,2150),durations=(7,1850)),'关联膨胀')
            detail=db.execute('SELECT day,zone,asset,slot,events,wh,peak_wh,seconds FROM aligned ORDER BY slot,asset').fetchall()
    check([i for i,(x,y) in enumerate(zip(modes['keys'],rows)) if x!=y],[0,1],'差异范围')
    trace=[]
    with closing(sqlite3.connect(':memory:')) as db:
        for name,report in [('original',legacy),('migrated',[r[:7] for r in rows[:4]])]:
            db.execute(f'CREATE TABLE {name} ({LEGACY},PRIMARY KEY(day,zone))')
            db.executemany(f'INSERT INTO {name} VALUES(?,?,?,?,?,?,?)',report)
        db.commit()
        for target,inject,wanted in [('original',False,legacy),('migrated',True,legacy),
                                     ('migrated',False,[r[:7] for r in rows[:4]]),
                                     ('original',True,[r[:7] for r in rows[:4]]),('original',False,legacy)]:
            try:
                switch(db,target,inject)
            except sqlite3.OperationalError as exc:
                if not inject or 'missing_source' not in str(exc):
                    raise
            current=db.execute(f'SELECT {LEGACY} FROM published ORDER BY day,zone').fetchall()
            check(current,wanted,'切换结果')
            trace.append(dict(target=target,injected=inject,north_wh=current[0][4],rows=len(current)))
    print(json.dumps(dict(legacy=legacy,keys=output(modes['keys']),v2=output(rows),detail=detail,
                          joins=joins,runtime_only=orphan,switches=trace,errors=validate_bad_inputs()),indent=2))


if __name__=='__main__':
    main()
