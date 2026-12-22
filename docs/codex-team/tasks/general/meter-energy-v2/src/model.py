import csv
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path


def rows(inputs, name, header):
    with (inputs / name).open(encoding="utf-8", newline="") as source:
        reader = csv.reader(source)
        fields = header.split()
        if next(reader, None) != fields:
            raise ValueError(f"{name} 表头不符")
        for record in reader:
            if len(record) != len(fields) or any(not value.strip() for value in record):
                raise ValueError(f"{name} 第 {reader.line_num} 行字段缺失或多余")
            yield record


def utc(value):
    instant = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    if instant.isoformat() + "Z" != value:
        raise ValueError(f"UTC 格式异常 {value}")
    return instant


def slot(value):
    instant = utc(value)
    if instant.minute % 15 or instant.second:
        raise ValueError(f"时段未对齐 {value}")
    return value


def integer(value, field, minimum, maximum):
    if not value.isascii() or not value.isdecimal():
        raise ValueError(f"{field} 需要 ASCII 数字")
    number = int(value)
    if not minimum <= number <= maximum:
        raise ValueError(f"{field} 越界")
    return number


def unique_payload(records, key, payload):
    if records.setdefault(key, payload) != payload:
        raise ValueError(f"同键载荷冲突 {key}")


def load(inputs, mode):
    devices = {}
    assets = set()
    for gateway, meter, asset in rows(inputs, "assets.csv", "gateway meter asset"):
        if (gateway, meter) in devices or asset in assets:
            raise ValueError("设备映射重复")
        devices[gateway, meter] = asset
        assets.add(asset)

    def resolve(gateway, meter):
        if (gateway, meter) not in devices:
            raise ValueError(f"缺少设备映射 {gateway}/{meter}")
        return devices[gateway, meter]

    if mode == "keys":
        zones = [(resolve(g, m), start, end, zone) for g, m, start, end, zone in
                 rows(inputs, "locations.csv", "gateway meter start_utc end_utc zone")]
    elif mode == "v2":
        zones = list(rows(inputs, "zones_v2.csv", "asset start_utc end_utc zone"))
    else:
        raise ValueError(f"未知模式 {mode}")
    for asset, start, end, zone in zones:
        if asset not in assets or utc(start) >= utc(end):
            raise ValueError(f"区位记录无效 {asset}")

    versions = {}
    header = "batch gateway event_id rev op meter ts_utc wh"
    for batch, g, event, rev, op, m, ts, wh in rows(inputs, "events.csv", header):
        if batch not in ("1", "2") or op not in ("U", "D"):
            raise ValueError("批次或事件操作无效")
        version = integer(rev, "rev", 1, 2**63 - 1)
        energy = integer(wh, "wh", 0, 2**63 - 1)
        unique_payload(versions, (g, event, version), (op, resolve(g, m), slot(ts), energy))

    segments = {}
    for g, m, ts, segment, seconds in rows(inputs, "runtime.csv", "gateway meter ts_utc segment seconds"):
        duration = integer(seconds, "seconds", 0, 900)
        unique_payload(segments, (resolve(g, m), slot(ts), segment), duration)
    return zones, versions, segments


def build(db, inputs, mode):
    zones, versions, segments = load(inputs, mode)
    with db:
        db.execute("BEGIN")
        db.execute("CREATE TABLE history(asset TEXT, start_utc TEXT, end_utc TEXT, zone TEXT)")
        db.executemany("INSERT INTO history(asset,start_utc,end_utc,zone) VALUES (?,?,?,?)", zones)
        db.execute("""CREATE TABLE revisions(
            gateway TEXT, event_id TEXT, rev INTEGER, op TEXT, asset TEXT, slot TEXT,
            wh INTEGER, PRIMARY KEY(gateway,event_id,rev))""")
        db.executemany("""INSERT INTO revisions(gateway,event_id,rev,op,asset,slot,wh)
                          VALUES (?,?,?,?,?,?,?)""", (k + v for k, v in versions.items()))
        db.execute("""CREATE TABLE fragments(
            asset TEXT, slot TEXT, segment TEXT, seconds INTEGER,
            PRIMARY KEY(asset,slot,segment))""")
        db.executemany("INSERT INTO fragments(asset,slot,segment,seconds) VALUES (?,?,?,?)",
                       (k + (v,) for k, v in segments.items()))
        db.execute("""CREATE TABLE durations(
            asset TEXT, slot TEXT, seconds INTEGER CHECK(seconds BETWEEN 0 AND 900),
            PRIMARY KEY(asset,slot))""")
        db.execute("""INSERT INTO durations(asset,slot,seconds)
                      SELECT asset,slot,sum(seconds) FROM fragments GROUP BY asset,slot""")
        db.execute("""CREATE TABLE energy AS
            WITH ranked AS (
                SELECT asset,slot,wh,op,row_number() OVER (
                    PARTITION BY gateway,event_id ORDER BY rev DESC
                ) AS position FROM revisions
            )
            SELECT asset,slot,count(*) AS events,sum(wh) AS wh
            FROM ranked WHERE position=1 AND op='U' GROUP BY asset,slot""")
        db.execute("""CREATE TABLE aligned(
            day TEXT NOT NULL, zone TEXT NOT NULL, asset TEXT, slot TEXT, events INTEGER,
            wh INTEGER, peak_wh INTEGER, seconds INTEGER, PRIMARY KEY(asset,slot))""")
        db.execute("""INSERT INTO aligned(day,zone,asset,slot,events,wh,peak_wh,seconds)
            SELECT date(e.slot,'+8 hours'),h.zone,e.asset,e.slot,e.events,e.wh,
                   CASE WHEN strftime('%H',e.slot,'+8 hours') BETWEEN '17' AND '19'
                        THEN e.wh ELSE 0 END,d.seconds
            FROM energy e LEFT JOIN history h
              ON h.asset=e.asset AND e.slot>=h.start_utc AND e.slot<h.end_utc
            LEFT JOIN durations d ON d.asset=e.asset AND d.slot=e.slot""")
        db.execute("""CREATE VIEW runtime_only AS
            SELECT d.asset,d.slot,d.seconds FROM durations d
            WHERE NOT EXISTS (SELECT 1 FROM aligned a
                              WHERE a.asset=d.asset AND a.slot=d.slot)""")


def check(inputs, mode):
    with closing(sqlite3.connect(":memory:")) as db:
        build(db, inputs, mode)
        totals = db.execute("""SELECT count(*),sum(wh),sum(peak_wh),sum(seconds IS NULL),
            sum(seconds=0),sum(seconds>0),sum(wh) FILTER (WHERE seconds>0),sum(seconds)
            FROM aligned""").fetchone()
        orphan = db.execute("SELECT asset,slot,seconds FROM runtime_only").fetchall()
        north = db.execute("SELECT sum(wh) FROM aligned WHERE day='2026-04-01' AND zone='North'").fetchone()[0]
        if totals != (7, 1850, 950, 1, 2, 4, 1250, 2850) or north != {"keys": 650, "v2": 300}[mode]:
            raise AssertionError((mode, totals, north))
        if orphan != [("A02", "2026-04-02T09:00:00Z", 180)]:
            raise AssertionError(orphan)
        fields = "slots wh peak_wh missing zero positive paired_wh paired_seconds".split()
        return dict(zip(fields, totals), runtime_only=orphan, first_day_north_wh=north)


if __name__ == "__main__":
    directory = Path(__file__).resolve().parents[1] / "inputs"
    print(json.dumps({mode: check(directory, mode) for mode in ("keys", "v2")}))
