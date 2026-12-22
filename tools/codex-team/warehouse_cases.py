"""离线仓库合成数据 v1。直接运行输出开发自检 JSON。"""

import json
import sqlite3
from contextlib import closing

EVENTS = (
    ("a", 7, 1, 1, 1, 100, 0),
    ("a", 7, 1, 1, 1, 100, 0),
    ("b", 7, 1, 1, 1, 50, 0),
    ("a", 7, 1, 2, 2, 120, 0),
    ("b", 7, 2, 1, 1, 0, 1),
)

SCHEMA = """
CREATE TABLE events (
    source TEXT NOT NULL, id INTEGER NOT NULL, version INTEGER NOT NULL,
    seq INTEGER NOT NULL, day INTEGER NOT NULL, amount INTEGER NOT NULL,
    deleted INTEGER NOT NULL CHECK (deleted IN (0, 1)),
    PRIMARY KEY (source, id, version, seq)
);
CREATE TRIGGER reject_conflict BEFORE UPDATE ON events
WHEN (old.day, old.amount, old.deleted) <> (new.day, new.amount, new.deleted)
BEGIN
    SELECT RAISE(ABORT, 'conflicting payload');
END;
CREATE VIEW active AS
SELECT source, id, day, amount FROM (
    SELECT source, id, day, amount, deleted,
           ROW_NUMBER() OVER (PARTITION BY source, id ORDER BY version DESC, seq DESC) AS rn
    FROM events
) WHERE rn = 1 AND deleted = 0;
"""
UPSERT = """
INSERT INTO events (source, id, version, seq, day, amount, deleted)
VALUES (?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (source, id, version, seq) DO UPDATE
SET day = excluded.day, amount = excluded.amount, deleted = excluded.deleted
"""


def check(name, actual, expected):
    if actual != expected:
        raise AssertionError(f"{name}: {actual!r} != {expected!r}")


def apply_batch(db, batch):
    active = "SELECT source, id, day, amount FROM active"
    before = set(db.execute(active))
    with db:
        db.executemany(UPSERT, batch)
    changed = before ^ set(db.execute(active))
    daily = dict(db.execute("SELECT day, SUM(amount) FROM active GROUP BY day ORDER BY day"))
    return daily, sorted({row[2] for row in changed})


def replay(db):
    stages = {}
    for name, batch, totals, days in (
        ("initial", EVENTS[:3], {1: 150}, [1]),
        ("late", EVENTS[3:4], {1: 50, 2: 120}, [1, 2]),
        ("delete", EVENTS[4:], {2: 120}, [1]),
        ("reverse_1", EVENTS[::-1], {2: 120}, []),
        ("reverse_2", EVENTS[::-1], {2: 120}, []),
    ):
        actual, affected = apply_batch(db, batch)
        check(name, (actual, affected), (totals, days))
        stages[name] = {"daily": actual, "affected_days": affected}
    try:
        apply_batch(db, [("c", 7, 1, 1, 1, 10, 0), ("a", 7, 1, 1, 1, 999, 0)])
    except sqlite3.IntegrityError as exc:
        check("conflict", str(exc), "conflicting payload")
    else:
        raise AssertionError("同键冲突未拒绝")
    check("rollback", db.execute("SELECT COUNT(*) FROM events").fetchone(), (4,))
    check("final", db.execute("SELECT source, id, day, amount FROM active").fetchall(),
          [("a", 7, 2, 120)])
    return stages


def metrics(db):
    queries = {
        "balance": ("""
            WITH snapshot(day, balance) AS (VALUES (1,80),(2,90))
            SELECT SUM(balance), (SELECT balance FROM snapshot WHERE day=2) FROM snapshot
        """, (170, 90)),
        "rate": ("""
            WITH counts(n,d) AS (VALUES (1,2),(9,10))
            SELECT AVG(1.0*n/d), 1.0*SUM(n)/SUM(d) FROM counts
        """, (0.7, 10 / 12)),
        "history": ("""
            WITH dim(name, start, stop) AS (VALUES ('A',1,3),('B',3,5))
            SELECT GROUP_CONCAT(name) FILTER (WHERE 3 BETWEEN start AND stop),
                   GROUP_CONCAT(name) FILTER (WHERE start<=3 AND 3<stop)
            FROM (SELECT name,start,stop FROM dim ORDER BY start)
        """, ("A,B", "B")),
        "tags": ("""
            WITH fact(id,amount) AS (VALUES (7,100)), tags(id,tag) AS (VALUES (7,'x'),(7,'y'))
            SELECT (SELECT SUM(amount) FROM fact JOIN tags USING(id)),
                   (SELECT SUM(amount) FROM fact WHERE EXISTS
                       (SELECT 1 FROM tags WHERE tags.id=fact.id))
        """, (200, 100)),
    }
    result = {}
    for name, (query, expected) in queries.items():
        actual = db.execute(query).fetchone()
        check(name, actual, expected)
        result[name] = {"v1": actual[0], "v2": actual[1]}
    return result


def main():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        result = {"stages": replay(db), "conflict_rollback": True, "metrics": metrics(db)}
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
