"""设备能耗语义工具。"""

import argparse
import sys
from pathlib import Path

import yaml

from tools.metrics.registry import compare, dump, impact

from .assets import bundle, load, metadata, signature, verified
from .query import plan, resolve


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="action", required=True)
    commands.add_parser("validate").add_argument("--baseline", type=Path)
    commands.add_parser("catalog")
    commands.add_parser("diff").add_argument("versions", nargs=2)
    commands.add_parser("metadata")
    commands.add_parser("manifest")
    commands.add_parser("impact").add_argument("--metric", required=True)
    commands.add_parser("resolve").add_argument("term")
    verify = commands.add_parser("verify")
    verify.add_argument("--domain", choices=["energy"], default="energy")
    verify.add_argument("--release")
    for name in ["compile", "query"]:
        p = commands.add_parser(name)
        p.add_argument("--file", type=Path)
        p.add_argument(
            "--engine", choices=["sqlite", "maxcompute"] if name == "compile" else ["sqlite"]
        )
        p.add_argument("--domain", choices=["energy"])
        p.add_argument("--model")
        p.add_argument("--release")
        p.add_argument("--metrics", nargs="+")
        p.add_argument("--dimensions", nargs="+")
        p.add_argument("--biz-day")
        p.add_argument("--pt")
        p.add_argument("--limit", type=int)
    return root


def request(args):
    if args.file:
        if any(
            v is not None for k, v in vars(args).items() if k not in ("action", "file", "engine")
        ):
            raise ValueError("文件不能与查询参数混用")
        return load(args.file, "query")
    filters = []
    if args.biz_day:
        filters.append(
            {"dimension": "energy.business_day", "operator": "eq", "value": args.biz_day}
        )
    return {
        "domain": args.domain or "energy",
        "model": args.model or "energy_zone",
        "filters": filters,
        "semantic_release": args.release,
        "metrics": args.metrics,
        "dimensions": args.dimensions or [],
        "snapshot": {"pt": args.pt},
        "limit": 100 if args.limit is None else args.limit,
    }


def run(args):
    if args.action == "metadata":
        return yaml.safe_dump(metadata(), sort_keys=False)
    if args.action == "manifest":
        return signature(bundle())
    a = verified(getattr(args, "baseline", None))
    if args.action == "validate":
        return {
            "tables": len(a["metadata"]),
            "metrics": len(a["bindings"]),
            "releases": list(a["releases"]),
        }
    if args.action == "diff":
        left, right = [a["releases"][v] for v in args.versions]
        return {k: compare(a["catalog"], left[k], right[k]) for k in ("zone", "device")}
    if args.action == "catalog":
        return a
    if args.action == "resolve":
        key = resolve(a, args.term)
        return {
            "id": key,
            "term": a["terms"][key],
            "versions": {
                ref: d["formula"]
                for ref, d in a["catalog"]["definitions"].items()
                if d["metric_id"] == key
            },
        }
    if args.action == "impact":
        result = impact(a["catalog"], args.metric)
        result["semantic_releases"] = [
            v
            for v, r in a["releases"].items()
            if {r["zone"], r["device"]}.intersection(result["releases"])
        ]
        return result
    if args.action == "verify":
        from .verify import verify

        return {v: verify(a, v) for v in ([args.release] if args.release else a["releases"])}
    q = request(args)
    if args.action == "compile":
        return plan(a, q, args.engine or "maxcompute")
    from .offline import execute, snapshots

    with snapshots() as db:
        return execute(db, a, q)


if __name__ == "__main__":
    try:
        output = run(parser().parse_args())
        sys.stdout.write(output if isinstance(output, str) else dump(output))
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
        sys.exit(f"语义请求失败 {exc}")
