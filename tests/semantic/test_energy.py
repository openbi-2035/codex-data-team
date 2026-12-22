import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import yaml

from semantic.assets import BASE, Loader, validate, verified
from semantic.offline import execute, snapshots
from semantic.query import plan, resolve
from semantic.verify import verify


def request(**options):
    return dict(
        {
            "domain": "energy",
            "semantic_release": "2.0.0",
            "model": "energy_zone",
            "metrics": ["energy.energy_wh"],
            "snapshot": {"pt": "20260402"},
        },
        **options,
    )


def eq(key, value):
    return {"dimension": key, "operator": "eq", "value": value}


class Semantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = verified()
        context = snapshots()
        cls.db = context.__enter__()
        cls.addClassCleanup(context.__exit__, None, None, None)

    def tearDown(self):
        self.db.rollback()

    def query(self, **options):
        return execute(self.db, self.a, request(**options))

    def test_baselines(self):
        for version in ["1.0.0", "2.0.0"]:
            counts = verify(self.a, version)
            self.assertEqual(sorted(counts.values()), [4, 4, 7, 7])

    def test_snapshot(self):
        for pt, old, new in [("20260401", 750, 1050), ("20260402", 950, 1250)]:
            for version, peak in [("1.0.0", old), ("2.0.0", new)]:
                result = self.query(
                    snapshot={"pt": pt}, metrics=["峰电量"], semantic_release=version
                )
                self.assertEqual(result["rows"], [{"peak_energy_wh": peak}])
                self.assertEqual(result["metric_versions"]["energy.peak_energy_wh"], version)

    def test_day_zone(self):
        q = yaml.safe_load((BASE / "validations/query.yaml").read_text())
        result = execute(self.db, self.a, q)
        self.assertEqual(result["strategy"], "materialized")
        self.assertEqual(
            [tuple(r.values()) for r in result["rows"]],
            [("North", 300, 1, 600), ("South", 750, 1, 1400)],
        )
        self.assertIn("energy.peak_energy_wh@2.0.0", result["dependencies"])
        self.assertEqual(result["query_id"], plan(self.a, q, "sqlite")["query_id"])

    def test_reaggregate(self):
        result = self.query(
            metrics=["设备数", "峰电占比", "配对率", "每运行小时耗电量"],
            filters=[
                {"dimension": "日期", "operator": "between", "value": ["2026-04-01", "2026-04-02"]}
            ],
        )
        self.assertEqual(result["strategy"], "aggregate_from_fact")
        self.assertEqual(tuple(result["rows"][0].values()), (2, 0.675676, 0.571429, 1578.947368))

    def test_historical_boundary(self):
        result = self.query(
            model="energy_efficiency",
            dimensions=["区域", "时段"],
            filters=[
                eq("设备", "A01"),
                {
                    "dimension": "时段",
                    "operator": "in",
                    "value": ["2026-04-01T08:45:00Z", "2026-04-01T09:00:00Z"],
                },
            ],
        )
        self.assertEqual(
            [(r["zone_code"], r["energy_wh"]) for r in result["rows"]],
            [("North", 100), ("South", 350)],
        )

    def test_order(self):
        result = self.query(
            dimensions=["区域"], order_by=[{"field": "电量", "direction": "desc"}], limit=1
        )
        self.assertEqual(result["rows"], [{"zone_code": "South", "energy_wh": 1550}])

    def test_missing_scope(self):
        self.assertEqual(self.query(filters=[eq("日期", "2026-04-03")])["rows"], [])
        self.assertEqual(
            self.query(model="energy_efficiency", filters=[eq("日期", "2026-04-03")])["rows"], []
        )

    def test_compile(self):
        sql = plan(
            self.a, request(model="energy_efficiency", metrics=["峰电占比", "设备数"]), "maxcompute"
        )["sql"]
        for part in [
            "pt = '20260402'",
            "DECIMAL(30,6)",
            "BETWEEN 16 AND 20",
            "COUNT(DISTINCT asset_id)",
        ]:
            self.assertIn(part, sql)

    def test_bad_dsl(self):
        for args in [
            {"join": "event"},
            {"sql": "SELECT 1"},
            {"role": "admin"},
            {"limit": 1001},
            {"metrics": ["非法"]},
            {"metrics": ["峰电占比@1.0.0"]},
            {"metrics": ["能耗"]},
            {"metrics": ["耗电量", "用电量"]},
            {"semantic_release": "9.0.0"},
            {"dimensions": ["设备"]},
            {"snapshot": {"pt": "20260403"}},
            {"filters": [eq("区域", "ALL")]},
            {"filters": [eq("区域", "East")]},
            {"filters": [eq("日期", "2026-04-31")]},
            {"filters": [eq("区域", "North' OR '1'='1")]},
            {"order_by": [{"field": "区域", "direction": "asc"}]},
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                plan(self.a, request(**args), "sqlite")

    def test_terms(self):
        self.assertEqual(resolve(self.a, "峰电量"), "energy.peak_energy_wh")
        with self.assertRaisesRegex(ValueError, "歧义"):
            resolve(self.a, "能耗")
        with self.assertRaises(ValueError):
            yaml.load("limit: 1\nlimit: 2", Loader=Loader)

    def test_contracts(self):
        for kind in ("grain", "ref", "window", "schema"):
            a = deepcopy(self.a)
            if kind == "grain":
                a["relations"]["energy_runtime"]["keys"].remove("asset_id")
            if kind == "ref":
                a["models"]["energy_zone"]["relations"].pop()
            if kind == "window":
                a["bindings"]["energy.peak_energy_wh"]["op"] = "sum"
            if kind == "schema":
                a["metadata"][a["fact"]]["columns"].pop("energy_wh")
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate(a)

    def test_readiness(self):
        for sql in [
            "UPDATE ctl_energy_batch SET status_code='PENDING'",
            "UPDATE ads_energy_zone_dashboard_v2_1d SET energy_wh=0",
            "DELETE FROM ads_energy_device_dashboard_1d",
            "INSERT INTO dim_device_zone_his SELECT * FROM dim_device_zone_his",
            "DELETE FROM dws_energy_device_efficiency_1d",
        ]:
            self.db.execute(sql + " WHERE pt='20260402'")
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                self.query()
            self.db.rollback()

    def test_restricted_model(self):
        a = deepcopy(self.a)
        a["policy"]["allowed_models"] = ["energy_zone"]
        self.assertEqual(execute(self.db, a, request())["rows"], [{"energy_wh": 1850}])
        with self.assertRaisesRegex(ValueError, "未授权"):
            execute(self.db, a, request(model="energy_device"))

    def test_lock_baseline(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "baseline.json"
            target.write_text('{"semantic/query.py":"different"}')
            with self.assertRaisesRegex(ValueError, "冻结"):
                verified(target)

    def test_scope(self):
        a = deepcopy(self.a)
        a["policy"]["zones"] = ["North"]
        with self.assertRaisesRegex(ValueError, "范围"):
            execute(self.db, a, request())
