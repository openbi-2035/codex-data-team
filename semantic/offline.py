"""仅在本地合成快照上执行查询，复用 V3.2 的 SQLite 调度适配器。"""

import sqlite3
import sys
from contextlib import closing, contextmanager

from .assets import MC, ROOT, require
from .query import plan

sys.path.insert(0, str(ROOT / "tests/energy"))
import verify_schedule as schedule
from verify import EVENTS, initialize, overwrite, seed, translate


@contextmanager
def snapshots():
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.create_function("failif", 2, schedule.failif)
        initialize(db)
        for path in [*schedule.CONFIG.glob("*/ddl.sql"), MC / "metrics/ddl.sql"]:
            ddl = path.read_text().replace(") PARTITIONED BY (pt STRING)", ", pt STRING NOT NULL)")
            db.executescript(ddl.replace("STRING", "TEXT"))
        for mode in ["full", "incremental"]:
            params = schedule.profile(mode)
            pt = params["bizdate"]
            seed(db, pt)
            if mode == "full":
                db.execute(f"DELETE FROM {EVENTS} WHERE pt=? AND batch='2'", (pt,))
            schedule.execute(db, params)
            overwrite(db, (MC / "metrics/zone_v2.sql").read_text(), pt)
        db.commit()
        yield db


def check_relations(db, a, pt):
    for name, rel in a["relations"].items():
        left, right = [a["entities"][rel[k]] for k in ["left", "right"]]
        join = [f"l.{field}=r.{field}" for field in rel["keys"]]
        if rel["interval"]:
            point, start, end = rel["interval"]
            join.extend([f"l.{point} >= r.{start}", f"l.{point} < r.{end}"])
        group = ",".join("l." + col for col in left["grain"])
        condition = "> 1" if rel["missing"] == "preserve_left" else "<> 1"
        sql = (
            f"SELECT 1 FROM {left['table']} l LEFT JOIN {right['table']} r ON "
            + " AND ".join(join)
            + f" WHERE l.pt=? GROUP BY {group} HAVING COUNT(r.pt) {condition} LIMIT 1"
        )
        require(db.execute(sql, (pt,)).fetchone() is None, "关联基数异常 " + name)


def ready(db, a, pt):
    status = db.execute(
        "SELECT batch_id,status_code FROM ctl_energy_batch WHERE pt=?", (pt,)
    ).fetchall()
    require(len(status) == 1 and status[0]["status_code"] == "READY", "快照未就绪")
    check_relations(db, a, pt)
    rows = db.execute(
        f"SELECT DISTINCT zone_code,asset_id FROM {a['fact']} WHERE pt=?", (pt,)
    ).fetchall()
    require(
        rows and all(z in a["policy"]["zones"] and d in a["policy"]["devices"] for z, d in rows),
        "快照为空或超出授权范围",
    )
    for path in ["dqc/08_slot.sql", "dqc/13_dashboard.sql", "metrics/compare.sql"]:
        require(
            not db.execute(translate((MC / path).read_text(), pt)).fetchone(),
            "服务对账失败 " + path,
        )
    device = db.execute(
        """
        SELECT biz_day, asset_id, energy_wh, slot_cnt, paired_slot_cnt,
               matched_energy_wh, run_seconds, wh_per_hour
        FROM ads_energy_device_dashboard_1d
        WHERE pt=? ORDER BY biz_day, asset_id
    """,
        (pt,),
    ).fetchall()
    reference = db.execute(
        """
        SELECT biz_day, asset_id, SUM(energy_wh), COUNT(*),
               SUM(CASE WHEN run_seconds>0 THEN 1 ELSE 0 END),
               SUM(CASE WHEN run_seconds>0 THEN energy_wh ELSE 0 END),
               COALESCE(SUM(run_seconds),0),
               CASE WHEN SUM(run_seconds)>0 THEN
                 ROUND(3600.0*SUM(CASE WHEN run_seconds>0 THEN energy_wh ELSE 0 END)/SUM(run_seconds),6)
               END
        FROM dws_energy_device_efficiency_1d
        WHERE pt=? GROUP BY biz_day,asset_id ORDER BY biz_day,asset_id
    """,
        (pt,),
    ).fetchall()
    require(list(map(tuple, device)) == list(map(tuple, reference)), "设备日报对账失败")
    return status[0]["batch_id"]


def execute(db, a, request):
    result = plan(a, request, "sqlite")
    result["batch_id"] = ready(db, a, result["snapshot"]["pt"])
    result["rows"] = [dict(row) for row in db.execute(result["sql"])]
    result["row_count"] = len(result["rows"])
    return result
