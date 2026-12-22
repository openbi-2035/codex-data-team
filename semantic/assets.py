"""从仓库契约构建并检查能耗语义资产。"""

import hashlib
import re
from functools import lru_cache
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from tools.metrics import registry
from tools.metrics.registry import read, require

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
DOMAIN = BASE / "domains/energy"
MC = ROOT / "warehouse/energy/maxcompute"
LOCK = DOMAIN / "versions.lock.json"


class Loader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        return registry.unique(self.construct_pairs(node, deep=deep))


@lru_cache
def validator(kind):
    schema = read(BASE / "schemas" / (kind + ".schema.json"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def check(data, kind):
    error = next(validator(kind).iter_errors(data), None)
    if error:
        raise ValueError(f"{kind} {error.json_path}: {error.message}")
    return data


def load(path, kind):
    return check(yaml.load(path.read_text(), Loader=Loader), kind)


def metadata():
    tables = {}
    pattern = r"CREATE TABLE IF NOT EXISTS (\w+)\s*\((.*?)\)\s*PARTITIONED BY \(pt STRING\)"
    for path in sorted(MC.rglob("*.sql")):
        for table, body in re.findall(pattern, path.read_text(), re.DOTALL | re.IGNORECASE):
            fields = re.findall(r"`?(\w+)`?\s+(STRING|BIGINT|DECIMAL\(\d+,\s*\d+\))", body)
            tables[table] = {
                "columns": dict(fields, pt="STRING"),
                "ddl": str(path.relative_to(MC)),
                "producers": [],
            }
    for path in sorted(MC.rglob("*.sql")):
        sql = path.read_text()
        for target in re.findall(r"INSERT OVERWRITE TABLE (\w+)", sql, re.IGNORECASE):
            inputs = set(re.findall(r"\b(?:FROM|JOIN)\s+(\w+)", sql, re.IGNORECASE)) & tables.keys()
            tables[target]["producers"].append(
                {"path": str(path.relative_to(MC)), "inputs": sorted(inputs)}
            )
    return tables


def check_graph(a):
    tables = a["metadata"]
    entities = a["entities"]
    fields = {}
    for name, entity in entities.items():
        fields[name] = tables[entity["table"]]["columns"]
        require(set(entity["grain"]) <= fields[name].keys(), "粒度 " + name)
    edges = set()
    for name, rel in a["relations"].items():
        left, right = rel["left"], rel["right"]
        edge = frozenset((left, right))
        require(len(edge) == 2 and edge not in edges, "关系路径歧义 " + name)
        edges.add(edge)
        keys = set(rel["keys"])
        require(
            "pt" in keys and keys <= fields[left].keys() & fields[right].keys(), "关联字段 " + name
        )
        require(all(fields[left][k] == fields[right][k] for k in keys), "关联类型 " + name)
        keys.remove("pt")
        if rel["interval"]:
            point, start, end = rel["interval"]
            require(
                point in fields[left] and {start, end} <= fields[right].keys() and start != end,
                "有效期 " + name,
            )
            keys.add(start)
        require(keys == set(entities[right]["grain"]), "右侧关联粒度 " + name)
        optional = rel["cardinality"] == "one_to_optional_one"
        require((rel["missing"] == "preserve_left") == optional, "缺失策略 " + name)
        if optional:
            require(keys == set(entities[left]["grain"]), "多事实粒度 " + name)
    ontology = a["ontology"]
    require({o["entity"] for o in ontology["objects"].values()} == set(entities), "对象覆盖")
    require(set(ontology["relationships"].values()) == set(a["relations"]), "本体关系")
    nodes = {p.stem for p in MC.rglob("*.sql")}
    for item in [*a["rules"].values(), *a["relations"].values()]:
        require(item["node"] in nodes, "加工节点 " + item["node"])
    for model in a["models"].values():
        require(set(model["relations"]) == set(a["relations"]), "未声明完整关联路径")
        require(set(model["dimensions"]) <= a["dimensions"].keys(), "模型维度")


def validate(a):
    cat = a["catalog"]
    c = cat["contract"]
    domain = a["domain"]
    require(
        domain["catalog"] == str((registry.DEFAULT / "catalog.json").relative_to(ROOT))
        and domain["timezone"] == c["timezone"]
        and domain["owner"] == c["business_owner"]
        and domain["technical_owner"] == c["technical_owner"],
        "V4 公共契约不匹配",
    )
    require(metadata() == a["metadata"], "L0 与 DDL/SQL 不一致")
    check_graph(a)
    require(a["entities"][domain["fact"]]["grain"] == c["grain"], "公共时段粒度")
    fields = a["metadata"][a["fact"]]["columns"]
    require(set(a["dimensions"].values()) <= fields.keys(), "维度列不存在")
    require(set(a["terms"]) == a["bindings"].keys() | a["dimensions"].keys(), "术语覆盖")
    require(set(a["policy"]["allowed_models"]) <= a["models"].keys(), "未注册模型")
    for version, release in a["releases"].items():
        require(version == release["version"], "版本路径不匹配")
        for model_id, model in a["models"].items():
            service = model["service"]
            require(
                [a["dimensions"][k] for k in model["dimensions"]] == c["services"][service]["keys"]
                or model_id == "energy_efficiency",
                "模型与接口键不符",
            )
        for service in ["device", "zone"]:
            rel = cat["releases"][release[service]]
            require(service == rel["service"], "服务与版本不匹配")
            if service == "zone":
                require(set(rel["metrics"]) == set(a["bindings"]), "指标覆盖")
            for key, ver in rel["metrics"].items():
                d = cat["definitions"][key + "@" + ver]
                b = a["bindings"][key]
                op = {"distinct": "count_distinct", "ratio": "ratio", "sum": "sum"}[
                    d["aggregation"]
                ]
                if "window" in d:
                    op = "peak"
                if key == "energy.slot_cnt":
                    op = "count"
                require(
                    op == b["op"] and (op == "ratio" or b["field"] in fields), "算子或来源列 " + key
                )
                require(a["terms"][key]["name"] == d["name"], "指标名称 " + key)


def bundle():
    a = {}
    for folder, names in [
        ("l0_metadata", ["metadata"]),
        ("l1_glossary", ["terms", "rules"]),
        (
            "l2_semantics",
            ["entities", "dimensions", "relations", "models", "metrics", "dictionaries"],
        ),
    ]:
        for key in names:
            a[key] = load(DOMAIN / folder / (key + ".yaml"), key)
    a["domain"] = load(DOMAIN / "domain.yaml", "domain")
    a["ontology"] = load(DOMAIN / "l3_ontology/energy.yaml", "ontology")
    a["policy"] = load(BASE / "policies/offline.yaml", "policy")
    a["releases"] = {
        p.stem: load(p, "release") for p in sorted((DOMAIN / "releases").glob("*.yaml"))
    }
    require(a["releases"], "缺少语义清单")
    a["catalog"] = registry.build(registry.DEFAULT, False, False, None)
    a["bindings"] = a.pop("metrics")
    a["dimension_specs"] = a["dimensions"]
    a["dimensions"] = {k: v["field"] for k, v in a["dimension_specs"].items()}
    a["fact"] = a["entities"][a["domain"]["fact"]]["table"]
    validate(a)
    return a


def signature(a):
    paths = [
        *DOMAIN.rglob("*.yaml"),
        *BASE.glob("schemas/*.json"),
        *BASE.glob("compiler/*.py"),
        *BASE.glob("validations/baseline_results/*.csv"),
        BASE / "policies/offline.yaml",
        BASE / "query.py",
    ]
    locked = read(registry.DEFAULT / "versions.lock.json")
    references = {"contract.json"}
    for release in a["releases"].values():
        for service in ("zone", "device"):
            rid = release[service]
            references.add(f"releases/{rid}.json")
            for key, ver in a["catalog"]["releases"][rid]["metrics"].items():
                references.add(f"definitions/{key.split('.')[-1]}/{ver}.json")
    result = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)
    }
    for key in sorted(references):
        result["warehouse/energy/metrics/" + key] = locked[key]
    return result


def verified(baseline=None):
    a = bundle()
    lock = read(LOCK)
    require(lock == signature(a), "语义版本锁不一致")
    if baseline:
        registry.protect(lock, read(baseline))
    return a
