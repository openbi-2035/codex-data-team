"""从已校验并绑定版本的能耗语义请求生成只读计划。"""

import re


def identifier(name):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        raise ValueError("无效物理标识")
    return name


def literal(value):
    if not isinstance(value, str) or re.search(r"['\\\x00-\x1f]", value):
        raise ValueError("无效过滤值")
    return f"'{value}'"


def predicate(condition, columns):
    field = columns[condition["dimension"]]
    op, value = condition["operator"], condition["value"]
    if op == "eq":
        return f"{field} = {literal(value)}"
    if op == "in" and isinstance(value, list) and value:
        return f"{field} IN ({', '.join(map(literal, value))})"
    if op == "between" and isinstance(value, list) and len(value) == 2:
        return f"{field} BETWEEN {literal(value[0])} AND {literal(value[1])}"
    raise ValueError("过滤条件不支持")


def materialization(q, columns):
    """物化粒度必须与分组相同；等值限定的键可以省略。"""
    groups = {columns[key] for key in q["dimensions"]}
    filters = {columns[c["dimension"]] for c in q["filters"]}
    fixed = {columns[c["dimension"]] for c in q["filters"] if c["operator"] == "eq"}
    keys = groups | fixed
    if q["model"] == "energy_device" and keys == {"biz_day", "asset_id"} and filters <= keys:
        return []
    if q["model"] != "energy_zone" or not filters <= keys:
        return None
    if keys == {"biz_day", "zone_code"}:
        return ["biz_day <> 'ALL'", "zone_code <> 'ALL'"]
    if keys == {"biz_day"}:
        return ["biz_day <> 'ALL'", "zone_code = 'ALL'"]
    if not keys:
        return ["biz_day = 'ALL'", "zone_code = 'ALL'"]
    return None


def resolve(metrics, release, definitions):
    versions = release["metrics"]
    pending = [key + "@" + versions[key] for key in metrics]
    refs = {}
    while pending:
        ref = pending.pop()
        if ref in refs:
            continue
        key, version = ref.split("@")
        if versions.get(key) != version:
            raise ValueError("指标依赖与服务版本不一致")
        refs[ref] = definitions[ref]
        pending.extend(refs[ref]["dependencies"])
    return refs


def aggregate(ref, bindings, refs, engine):
    item = refs[ref]
    binding = bindings[item["metric_id"]]
    op = binding["op"]
    if op == "count":
        return "COUNT(*)"
    if op == "ratio":
        top, bottom = [aggregate(dep, bindings, refs, engine) for dep in item["dependencies"]]
        factor = item["multiplier"]
        if type(factor) is not int or factor <= 0:
            raise ValueError("指标倍率无效")
        arg, result = (
            ("REAL", "REAL") if engine == "sqlite" else ("DECIMAL(30,10)", "DECIMAL(30,6)")
        )
        ratio = f"CAST({top} AS {arg}) * {factor} / {bottom}"
        return f"CASE WHEN {bottom} > 0 THEN CAST(ROUND({ratio}, 6) AS {result}) END"
    field = identifier(binding["field"])
    if op == "sum":
        return f"SUM(COALESCE({field}, 0))"
    if op == "count_distinct":
        return f"COUNT(DISTINCT {field})"
    if op == "peak":
        start, end = item["window"]
        hour = "CAST(SUBSTR(slot_utc, 12, 2) AS BIGINT)"
        local = f"(({hour} + 8) % 24)"
        return f"SUM(CASE WHEN {local} BETWEEN {start} AND {end - 1} THEN {field} ELSE 0 END)"
    raise ValueError("不支持的指标算子")


def compile_query(q, assets, engine):
    if engine not in ("maxcompute", "sqlite"):
        raise ValueError("不支持的引擎")
    service = assets["models"][q["model"]]["service"]
    rid = assets["release"][service]
    catalog = assets["catalog"]
    release = catalog["releases"][rid]
    versions = {key: release["metrics"][key] for key in q["metrics"]}
    refs = resolve(q["metrics"], release, catalog["definitions"])
    columns = {key: identifier(col) for key, col in assets["dimensions"].items()}
    groups = [columns[key] for key in q["dimensions"]]
    scope = materialization(q, columns)
    source = identifier(assets["fact"] if scope is None else release["table"])
    conditions = ["pt = " + literal(q["snapshot"]["pt"]), *(scope or [])]
    conditions.extend(predicate(c, columns) for c in q["filters"])
    outputs = {key: columns[key] for key in q["dimensions"]}
    projection = list(groups)
    for key, version in versions.items():
        alias = identifier(key.split(".")[-1])
        outputs[key] = alias
        if scope is None:
            expr = aggregate(key + "@" + version, assets["bindings"], refs, engine)
            projection.append(f"{expr} AS {alias}")
        else:
            projection.append(alias)

    sql = [
        "SELECT " + ",\n       ".join(projection),
        "FROM " + source,
        "WHERE " + "\n  AND ".join(conditions),
    ]
    if scope is None:
        if groups:
            sql.append("GROUP BY " + ", ".join(groups))
        else:
            sql.append("HAVING COUNT(*) > 0")

    order = {}
    for term in q["order_by"]:
        direction = {"asc": "ASC", "desc": "DESC"}[term["direction"]]
        order[outputs[term["field"]]] = direction
    for group in groups:
        order.setdefault(group, "ASC")
    if order:
        sql.append(
            "ORDER BY " + ", ".join(f"{field} {direction}" for field, direction in order.items())
        )
    if type(q["limit"]) is not int or q["limit"] <= 0:
        raise ValueError("行数限制无效")
    sql.append(f"LIMIT {q['limit']};")
    dependencies = sorted({dep for item in refs.values() for dep in item["dependencies"]})
    return {
        "sql": "\n".join(sql),
        "strategy": "aggregate_from_fact" if scope is None else "materialized",
        "source": source,
        "metric_versions": versions,
        "dependencies": dependencies,
        "service_release": rid,
    }
