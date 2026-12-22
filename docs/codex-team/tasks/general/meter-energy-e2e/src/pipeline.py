import csv
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path


LOCATION = ("gateway", "meter", "start_utc", "end_utc", "zone")
EVENT = ("batch", "gateway", "event_id", "rev", "op", "meter", "ts_utc", "wh")
UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

SCHEMA = """
CREATE TABLE locations (
    gateway TEXT NOT NULL, meter TEXT NOT NULL,
    start_utc TEXT NOT NULL, end_utc TEXT NOT NULL, zone TEXT NOT NULL
);
CREATE INDEX interval_lookup ON locations(gateway, meter, start_utc);
CREATE TABLE revisions (
    gateway TEXT NOT NULL, event_id TEXT NOT NULL, rev INTEGER NOT NULL,
    op TEXT NOT NULL, meter TEXT NOT NULL, ts_utc TEXT NOT NULL, wh INTEGER NOT NULL,
    PRIMARY KEY (gateway, event_id, rev)
);
CREATE TRIGGER reject_conflict BEFORE INSERT ON revisions
WHEN EXISTS (
    SELECT 1 FROM revisions
    WHERE (gateway, event_id, rev) = (NEW.gateway, NEW.event_id, NEW.rev)
      AND (op, meter, ts_utc, wh) <> (NEW.op, NEW.meter, NEW.ts_utc, NEW.wh)
)
BEGIN
    SELECT RAISE(ABORT, 'conflicting revision');
END;
CREATE VIEW live AS
WITH ranked AS (
    SELECT gateway, event_id, meter, ts_utc, wh, op,
           row_number() OVER (PARTITION BY gateway, event_id ORDER BY rev DESC) AS rn
    FROM revisions
)
SELECT gateway, event_id, meter, ts_utc, wh FROM ranked WHERE rn = 1 AND op = 'U';

CREATE VIEW intervals AS
SELECT e.gateway, e.event_id, e.meter, l.zone, e.wh,
       date(e.ts_utc, '+8 hours') AS day,
       CASE WHEN time(e.ts_utc, '+8 hours') >= '17:00:00'
             AND time(e.ts_utc, '+8 hours') < '20:00:00'
            THEN e.wh ELSE 0 END AS peak_wh
FROM live AS e LEFT JOIN locations AS l
  ON e.gateway = l.gateway AND e.meter = l.meter
 AND e.ts_utc >= l.start_utc AND e.ts_utc < l.end_utc;
"""

DAILY = """
WITH by_meter AS (
    SELECT day, zone, gateway, meter, count(*) AS events,
           sum(wh) AS wh, sum(peak_wh) AS peak_wh
    FROM intervals GROUP BY day, zone, gateway, meter
)
SELECT day, zone, sum(events), count(*), sum(wh), sum(peak_wh)
FROM by_meter GROUP BY day, zone ORDER BY day, zone
"""


def validate(row, fields):
    if row.keys() != set(fields):
        raise ValueError("unexpected columns")
    for key, value in row.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(key)
        if key.endswith("_utc"):
            timestamp = datetime.strptime(value, UTC_FORMAT)
            if timestamp.strftime(UTC_FORMAT) != value:
                raise ValueError(key)


def integer(value, minimum):
    if not value.isascii() or not value.isdecimal():
        raise ValueError(value)
    number = int(value)
    if not minimum <= number < 2**63:
        raise ValueError(value)
    return number


def init(db, locations):
    with db:
        db.executescript("BEGIN;\n" + SCHEMA)
        for row in locations:
            validate(row, LOCATION)
            if row["start_utc"] >= row["end_utc"]:
                raise ValueError("invalid location interval")
            db.execute("""
                INSERT INTO locations(gateway, meter, start_utc, end_utc, zone)
                VALUES (:gateway, :meter, :start_utc, :end_utc, :zone)
            """, row)


def apply(db, events):
    with db:
        for row in events:
            validate(row, EVENT)
            integer(row["batch"], 0)
            if row["op"] not in ("U", "D"):
                raise ValueError("op")
            db.execute("""
                INSERT INTO revisions(gateway, event_id, rev, op, meter, ts_utc, wh)
                VALUES (:gateway, :event_id, :rev, :op, :meter, :ts_utc, :wh)
                ON CONFLICT(gateway, event_id, rev) DO NOTHING
            """, dict(row, rev=integer(row["rev"], 1), wh=integer(row["wh"], 0)))
        invalid = db.execute("""
            SELECT gateway, event_id FROM intervals
            GROUP BY gateway, event_id HAVING count(zone) <> 1 OR count(day) <> 1
            LIMIT 1
        """).fetchone()
        if invalid:
            raise ValueError(f"invalid location match or local day for {invalid}")


def share(peak, total):
    if total == 0:
        return None
    units, remainder = divmod(peak * 1_000_000, total)
    return (units + (2 * remainder >= total)) / 1_000_000


def report(db):
    return [(*group, wh, peak, share(peak, wh))
            for *group, wh, peak in db.execute(DAILY)]


def read_csv(name):
    with (Path(__file__).resolve().parents[1] / "inputs" / name).open(
        encoding="utf-8", newline=""
    ) as source:
        return list(csv.DictReader(source))


def main():
    events = read_csv("events.csv")
    phases = {}
    with closing(sqlite3.connect(":memory:")) as db:
        init(db, read_csv("locations.csv"))
        for batch, phase, expected in (("1", "initial", 1550), ("2", "corrected", 1850)):
            apply(db, [row for row in events if row["batch"] == batch])
            phases[phase] = report(db)
            if sum(row[4] for row in phases[phase]) != expected:
                raise AssertionError(phase)
        apply(db, events[::-1])
        phases["replay"] = report(db)
        if phases["corrected"] != phases["replay"]:
            raise AssertionError("replay")
    print(json.dumps(phases))


if __name__ == "__main__":
    main()
