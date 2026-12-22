"""本地指标目录、版本锁定与消费影响分析。"""
import argparse
import hashlib
import json
import re
from graphlib import TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / 'warehouse/energy/metrics'
VERSION = r'(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f'重复键 {key}')
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + '\n'


def schemas(mc):
    tables = {}
    for path in [*sorted((mc / 'ddl').glob('*.sql')), mc / 'metrics/ddl.sql']:
        pattern = r'CREATE TABLE IF NOT EXISTS (\w+)\s*\((.*?)\)\s*PARTITIONED BY'
        for table, body in re.findall(pattern, path.read_text(), re.S | re.I):
            tables[table] = dict(re.findall(r'\x60?(\w+)\x60?\s+(STRING|BIGINT|DECIMAL\(\d+,\s*\d+\))', body))
    return tables


def validate_definition(item, fields, nodes):
    ref = item['metric_id'] + '@' + item['version']
    for key in ('name', 'unit', 'formula', 'quality'):
        require(isinstance(item[key], str) and item[key].strip(), ref + ' 缺少 ' + key)
    require(item['nodes'] and set(item['nodes']) <= nodes, ref + ' 未知节点')
    require(set(item['sources']) <= fields, ref + ' 未知字段')
    require(item['kind'] in ('原子', '派生', '复合'), ref + ' 类型')
    deps = item['dependencies']
    require(isinstance(deps, list) and len(set(deps)) == len(deps), ref + ' 依赖重复')
    if item['kind'] == '复合':
        require(item['aggregation'] == 'ratio' and len(deps) == 2 and
                item['multiplier'] > 0 and item['data_type'] == 'DECIMAL(30,6)', ref + ' 比率')
    else:
        require(item['aggregation'] in ('sum', 'distinct') and item['sources']
                and item['data_type'] == 'BIGINT', ref + ' 组件')
    if 'window' in item:
        start, end = item['window']
        require(type(start) is type(end) is int and 0 <= start < end <= 24, ref + ' 窗口')


def load_registry(base):
    contract = read(base / 'contract.json')
    domain = contract['domain']
    mc = base.parent / 'maxcompute'
    tables = schemas(mc)
    fields = {f'{table}.{col}' for table, cols in tables.items() for col in cols}
    nodes = {p.stem for folder in ('etl', 'metrics') for p in (mc / folder).glob('*.sql')}
    require(set(contract['dimension_sources']) <= fields, '维度字段')
    definitions, graph = {}, {}
    for path in sorted((base / 'definitions').glob('*/*.json')):
        item = read(path)
        code, version = path.parent.name, path.stem
        require(re.fullmatch(r'[a-z][a-z0-9_]*', code) and re.fullmatch(VERSION, version)
                and item['metric_id'] == f'{domain}.{code}' and item['version'] == version, str(path))
        validate_definition(item, fields, nodes)
        ref = item['metric_id'] + '@' + version
        definitions[ref] = item
        graph[ref] = item['dependencies']
    require(definitions, '目录为空')
    for ref in TopologicalSorter(graph).static_order():
        require(ref in definitions, '缺失依赖 ' + ref)
    releases, bindings = {}, {}
    for path in sorted((base / 'releases').glob('*.json')):
        rel = read(path)
        rid, service = path.stem, rel['service']
        require(rid == rel['release_id'] and rel['status'] == 'OFFLINE'
                and re.fullmatch(re.escape(service) + '-' + VERSION, rid), rid)
        spec = contract['services'][service]
        require(set(spec['nodes']) <= nodes, service)
        cols = tables[rel['table']]
        keys = spec['keys']
        require(list(cols)[:len(keys)] == keys and list(rel['metrics']) ==
                [domain + '.' + col for col in list(cols)[len(keys):]], rid + ' 服务列顺序')
        for metric, version in rel['metrics'].items():
            ref = metric + '@' + version
            require(ref in definitions, '未知版本 ' + ref)
            item = definitions[ref]
            require(cols[metric.split('.')[-1]] == item['data_type'], ref + ' 字段类型')
            for dep in graph[ref]:
                name, ver = dep.split('@')
                require(rel['metrics'].get(name) == ver, rid + ' 依赖冲突 ' + dep)
        signature = service, rel['metrics']
        require(bindings.setdefault(rel['table'], signature) == signature,
                rid + ' 同表版本冲突 ' + rel['table'])
        releases[rid] = rel
    consumers = read(base / 'consumers.json')
    require(consumers and releases, '缺少服务或绑定')
    for name, binding in consumers.items():
        rid = binding['release']
        require(rid in releases and releases[rid]['service'] == binding['service'], name + ' 绑定无效')
    return dict(contract=contract, definitions=definitions, releases=releases, consumers=consumers)


def impact(registry, ref):
    require(ref in registry['definitions'], ref)
    affected = {ref}
    graph = {key: d['dependencies'] for key, d in registry['definitions'].items()}
    for key in TopologicalSorter(graph).static_order():
        if affected.intersection(graph[key]):
            affected.add(key)
    releases = [k for k, rel in registry['releases'].items()
                if any(m + '@' + v in affected for m, v in rel['metrics'].items())]
    return dict(metrics=sorted(affected), releases=releases,
                consumers=[k for k, v in registry['consumers'].items() if v['release'] in releases])


def compare(registry, left, right):
    a, b = (registry['releases'][k] for k in (left, right))
    require(a['service'] == b['service'], '服务不同')
    return {m: [a['metrics'].get(m), b['metrics'].get(m)]
            for m in sorted(a['metrics'].keys() | b['metrics'].keys())
            if a['metrics'].get(m) != b['metrics'].get(m)}


def lock_files(base, registry):
    paths = [base / 'contract.json']
    for rid, rel in registry['releases'].items():
        paths.append(base / 'releases' / (rid + '.json'))
        paths.extend(base / 'definitions' / m.split('.')[-1] / (v + '.json')
                     for m, v in rel['metrics'].items())
    return {str(path.relative_to(base)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(set(paths))}


def dictionary(registry):
    c = registry['contract']
    lines = ['# 指标目录与版本血缘', '', '[维护说明](README.md) · [服务清单](releases/) · [消费绑定](consumers.json)',
             '', f"{c['business_owner']}负责业务定义，{c['technical_owner']}负责计算实现。{c['scope']}。时区 {c['timezone']}。",
             '', '依赖列按分子、分母顺序展示比率组件。sum 仅限互斥集合，distinct 重新去重，ratio 合并组件后重算。', '',
             '| 指标版本 | 名称 | 类别 | 单位 | 汇总 | 口径 | 上游版本 |',
             '| --- | --- | --- | --- | --- | --- | --- |']
    lineage = []
    for ref, d in registry['definitions'].items():
        code = d['metric_id'].split('.')[-1]
        path = f"definitions/{code}/{d['version']}.json"
        window = ' [%02d:00, %02d:00)' % tuple(d['window']) if 'window' in d else ''
        lines.append(f"| [{ref}]({path}) | {d['name']} | {d['kind']} | {d['unit']} | {d['aggregation']} | "
                     f"{d['formula']}{window} | {', '.join(d['dependencies']) or '—'} |")
        lineage.append(f"| {ref} | {', '.join(d['sources']) or '见上游版本'} | {' → '.join(d['nodes'])} |")
    lines += ['', '## 来源与加工', '', '| 版本 | 来源字段 | 相关节点 |', '| --- | --- | --- |', *lineage,
              '', '## 消费接口', '', '| 消费者 | 清单 | 物理表 | 粒度 |', '| --- | --- | --- |']
    for name, binding in registry['consumers'].items():
        rid = binding['release']
        rel = registry['releases'][rid]
        levels = c['services'][rel['service']]['levels']
        lines.append(f"| {name} | [{rid}](releases/{rid}.json) | {rel['table']} | {'、'.join(levels)} |")
    return '\n'.join(lines) + '\n'


def protect(current, baseline):
    for key, digest in baseline.items():
        require(current.get(key) == digest, '冻结文件变化 ' + key)


def build(base, write, extend, baseline):
    registry = load_registry(base)
    path = base / 'versions.lock.json'
    locked = read(path) if path.exists() else {}
    current = lock_files(base, registry)
    protect(current, locked)
    if baseline:
        protect(current, read(baseline))
    require(current == locked or extend, '存在未冻结的清单或定义')
    outputs = {'catalog.json': dump(registry), 'dictionary.md': dictionary(registry)}
    if extend:
        outputs['versions.lock.json'] = dump(current)
    for name, content in outputs.items():
        target = base / name
        if write:
            target.write_text(content)
        else:
            require(target.exists() and target.read_text() == content, '需重新生成 ' + name)
    return registry


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=DEFAULT)
    parser.add_argument('--baseline', type=Path, help='目标分支已审核版本锁')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--build', action='store_true')
    mode.add_argument('--freeze', action='store_true')
    mode.add_argument('--impact')
    mode.add_argument('--compare', nargs=2)
    args = parser.parse_args()
    data = build(args.base, args.build or args.freeze, args.freeze, args.baseline)
    if args.impact:
        print(dump(impact(data, args.impact)), end='')
    elif args.compare:
        print(dump(compare(data, *args.compare)), end='')
    else:
        print(f"指标版本 {len(data['definitions'])}，服务清单 {len(data['releases'])}，消费绑定 {len(data['consumers'])}")
