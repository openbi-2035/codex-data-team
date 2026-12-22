"""语义请求解析，查询端只接受受控 DSL。"""

import hashlib
import json
from datetime import datetime

from .assets import check, require
from .compiler import compile_query


def resolve(a, word):
    if word in a["terms"]:
        return word
    names = [key for key, term in a["terms"].items() if word in [term["name"], *term["aliases"]]]
    require(names, f"未登记术语 {word}")
    require(len(names) == 1, "术语歧义，请选择 " + ", ".join(names))
    return names[0]


def value_allowed(a, dim, value):
    spec = a["dimension_specs"][dim]
    require(value not in spec["reserved"], "禁止汇总标识")
    if spec["kind"] == "code":
        allowed = a["policy"]["zones" if dim == "energy.zone" else "devices"]
        require(value in allowed, "编码超出授权范围")
        return
    pattern = "%Y-%m-%d" if spec["kind"] == "date" else "%Y-%m-%dT%H:%M:%SZ"
    dt = datetime.strptime(value, pattern)
    require(
        dt.strftime(pattern) == value and dt.minute % 15 == 0 and dt.second == 0,
        "时间格式或粒度错误",
    )


def normalize(a, request):
    check(request, "query")
    q = {"dimensions": [], "filters": [], "order_by": [], "limit": 100}
    q.update(request)
    policy = a["policy"]
    require(q["model"] in policy["allowed_models"], "未授权的模型")
    require(q["snapshot"]["pt"] in policy["snapshots"], "未授权的快照")
    require(type(q["limit"]) is int and q["limit"] <= policy["max_rows"], "行数超限")
    model = a["models"][q["model"]]
    require(q["semantic_release"] in a["releases"], "未知语义版本")
    release = a["releases"][q["semantic_release"]]
    versions = a["catalog"]["releases"][release[model["service"]]]["metrics"]
    metrics = []
    for name in q["metrics"]:
        word, sep, version = name.partition("@")
        key = resolve(a, word)
        require(key in versions, "模型不支持指标 " + key)
        require(not sep or version == versions[key], "指标版本冲突 " + key)
        metrics.append(key)
    q["metrics"] = metrics

    def dimension(name):
        key = resolve(a, name)
        require(key in model["dimensions"], "模型不支持维度 " + key)
        return key

    q["dimensions"] = [dimension(name) for name in q["dimensions"]]
    selected = q["dimensions"] + metrics
    require(len(selected) == len(set(selected)), "语义字段重复")
    filters = []
    for f in q["filters"]:
        key = dimension(f["dimension"])
        values = [f["value"]] if f["operator"] == "eq" else f["value"]
        for value in values:
            value_allowed(a, key, value)
        if f["operator"] == "between":
            require(
                a["dimension_specs"][key]["kind"] != "code" and values[0] <= values[1], "区间错误"
            )
        filters.append(dict(f, dimension=key))
    q["filters"] = filters
    order = []
    for term in q["order_by"]:
        key = resolve(a, term["field"])
        require(key in selected and all(x["field"] != key for x in order), "排序字段不合法")
        order.append(dict(term, field=key))
    q["order_by"] = order
    return q


def plan(a, request, engine):
    q = normalize(a, request)
    version = q["semantic_release"]
    release = a["releases"][version]
    result = compile_query(q, dict(a, release=release), engine)
    model = a["models"][q["model"]]
    require(result["service_release"] == release[model["service"]], "服务绑定冲突")
    definitions = a["catalog"]["definitions"]
    refs = [k + "@" + v for k, v in result["metric_versions"].items()]
    details = {ref: definitions[ref] for ref in sorted(set(refs + result["dependencies"]))}
    result.update(
        engine=engine,
        semantic_release=version,
        compiler=release["compiler"],
        timezone=a["domain"]["timezone"],
        snapshot=q["snapshot"],
        request=q,
        upstream_relations={key: a["relations"][key] for key in model["relations"]},
        lineage=details,
        checks=["READY", "scope", "cardinality", "service_balance"],
    )
    payload = json.dumps(result, sort_keys=True, ensure_ascii=False)
    result["query_id"] = hashlib.sha256(payload.encode()).hexdigest()
    return result
