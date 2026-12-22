"""将服务命中和时段重算结果分别与冻结样例比对。"""

import csv
from decimal import Decimal

from .assets import BASE, require
from .offline import execute, snapshots


def equal(row, expected):
    return list(row) == list(expected) and all(
        (
            value is None
            if expected[k] == ""
            else value == expected[k]
            if k in ("biz_day", "asset_id", "zone_code")
            else value is not None and Decimal(str(value)) == Decimal(expected[k])
        )
        for k, value in row.items()
    )


def verify(a, version):
    require(version in a["releases"], "语义版本不存在")
    release = a["releases"][version]
    counts = {}
    with snapshots() as db:
        for name in ["zone", "device"]:
            service = release[name]
            metrics = list(a["catalog"]["releases"][service]["metrics"])
            with (BASE / "validations/baseline_results" / (service + ".csv")).open() as f:
                rows = list(csv.DictReader(f))
            require(rows, "空基线")
            for level in [2, 1, 0] if name == "zone" else [2]:
                dims = ["energy.business_day", "energy." + name][:level]
                baseline = [
                    r for r in rows if sum(v != "ALL" for v in list(r.values())[:2]) == level
                ]
                require(baseline, "基线缺少汇总层级")
                for model in ["energy_" + name, "energy_efficiency"]:
                    q = {
                        "domain": "energy",
                        "semantic_release": version,
                        "snapshot": {"pt": "20260402"},
                        "metrics": metrics,
                        "dimensions": dims,
                        "model": model,
                    }
                    result = execute(db, a, q)
                    actual = result["rows"]
                    require(len(actual) == len(baseline), f"{model} 行数与基线不同")
                    for got, item in zip(actual, baseline, strict=True):
                        wanted = {k: v for k, v in item.items() if v != "ALL"}
                        require(equal(got, wanted), f"{service} {model} 实际 {got} 预期 {wanted}")
                    key = service + "/" + result["strategy"]
                    counts[key] = counts.get(key, 0) + len(actual)
    return counts
