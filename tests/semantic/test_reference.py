"""直接从四份 CSV 复算，窗口按验收契约固定，与编译器和预期文件分离。"""

import csv
import unittest
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from semantic.assets import ROOT, verified
from semantic.offline import execute, snapshots


def source(name):
    path = ROOT / "docs/codex-team/tasks/general/meter-energy-v2/inputs" / (name + ".csv")
    with path.open() as f:
        return list(csv.reader(f))[1:]


def ratio(value, total):
    if total:
        return (Decimal(value) / total).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    return None


def recompute(batch, start, end):
    devices = {(g, m): a for g, m, a in source("assets")}
    history = source("zones_v2")
    seconds = defaultdict(int)
    for g, m, stamp, segment, duration in set(map(tuple, source("runtime"))):
        seconds[devices[g, m], stamp] += int(duration)
    versions = defaultdict(dict)
    for b, g, event, rev, op, m, stamp, value in source("events"):
        if int(b) <= batch:
            versions[g, event][int(rev)] = (op, devices[g, m], stamp, int(value))
    slots = defaultdict(list)
    for changes in versions.values():
        op, asset, stamp, value = changes[max(changes)]
        if op == "U":
            slots[asset, stamp].append(value)
    groups = defaultdict(list)
    for (asset, stamp), values in slots.items():
        (zone,) = [z for a, l, r, z in history if a == asset and l <= stamp < r]
        local = datetime.fromisoformat(stamp) + timedelta(hours=8)
        day = local.date().isoformat()
        for scope in [(day, zone), (day, "ALL"), ("ALL", "ALL")]:
            groups[scope].append(
                (
                    asset,
                    len(values),
                    sum(values),
                    sum(values) if start <= local.hour < end else 0,
                    seconds.get((asset, stamp)),
                )
            )
    for scope, rows in groups.items():
        assets, events, energy, peak, durations = zip(*rows, strict=True)
        positive = [r for r in rows if r[-1]]
        total = sum(energy)
        wh = sum(r[2] for r in positive)
        runtime = sum(r[-1] for r in positive)
        yield (
            scope,
            (
                sum(events),
                len(set(assets)),
                total,
                sum(peak),
                ratio(sum(peak), total),
                len(rows),
                len(positive),
                durations.count(None),
                durations.count(0),
                wh,
                runtime,
                ratio(wh * 3600, runtime),
                ratio(len(positive), len(rows)),
            ),
        )


class RawComparison(unittest.TestCase):
    def test_two_snapshots(self):
        a = verified()
        with snapshots() as db:
            for batch in (1, 2):
                for v, left, right in [("1.0.0", 17, 20), ("2.0.0", 16, 21)]:
                    expected = dict(recompute(batch, left, right))
                    for model in ["energy_zone", "energy_efficiency"]:
                        actual = {}
                        for n in range(3):
                            q = {
                                "domain": "energy",
                                "model": model,
                                "semantic_release": v,
                                "metrics": list(a["bindings"]),
                                "dimensions": ["日期", "区域"][:n],
                                "snapshot": {"pt": f"2026040{batch}"},
                            }
                            for row in execute(db, a, q)["rows"]:
                                key = row.pop("biz_day", "ALL"), row.pop("zone_code", "ALL")
                                self.assertNotIn(key, actual)
                                actual[key] = tuple(
                                    None if x is None else Decimal(str(x)) for x in row.values()
                                )
                        self.assertEqual(actual, expected)
