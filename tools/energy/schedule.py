import argparse
import json
import re
from datetime import date, datetime, timedelta
from graphlib import TopologicalSorter
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'warehouse/energy/maxcompute'
CONFIG = BASE / 'scheduling'
PARAM = re.compile(r'\$\{(\w+)\}')
WRITE = re.compile(r"INSERT OVERWRITE TABLE (\w+) PARTITION \(pt='\$\{bizdate\}'\)", re.I)
COUNTS = ('assets_rows', 'zones_v2_rows', 'events_rows', 'runtime_rows')
MODES = ('full', 'incremental', 'backfill')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def day(value):
    require(isinstance(value, str) and re.fullmatch('[0-9]{8}', value), '日期应为 yyyyMMdd')
    return datetime.strptime(value, '%Y%m%d').date()


def validate(params, daily):
    mode = params['run_mode']
    require(mode in MODES, '模式错误')
    require(set(params) == {'run_mode', 'bizdate', 'prev_pt', 'batch_id', 'window_start', 'window_end', *COUNTS}, '参数集合错误')
    require(re.fullmatch('[A-Za-z0-9_-]+', params['batch_id']), '批次号错误')
    for key in COUNTS:
        require(type(params[key]) is int and 0 <= params[key] < 2**63, key)
    target = day(params['bizdate'])
    if mode == 'full':
        require(params['prev_pt'] == 'NONE', '全量无需基线')
    else:
        previous = day(params['prev_pt'])
        require(previous < target, '基线必须早于目标分区')
    if mode == 'backfill':
        start, end = params['window_start'], params['window_end']
        require(start == date.fromisoformat(start).isoformat() and end == date.fromisoformat(end).isoformat()
                and start <= end, '补数日期范围错误')
    else:
        require(params['window_start'] == params['window_end'] == 'NONE', '仅补数可指定窗口')
    if daily:
        require(mode == 'incremental' and previous == target - timedelta(days=1), '日调度需要相邻分区')


def gate_sql(name, query):
    body = query.strip().removesuffix(';')
    prefix = 'WITH'
    if body.startswith('WITH '):
        head, sep, tail = body.rpartition('\n)\nSELECT ')
        require(sep, f'{name} 的 CTE 结构需要复核')
        prefix, body = head + '\n),', 'SELECT ' + tail
    return (f"{prefix} violations AS (\n{body}\n)\n"
            f"SELECT FAILIF(COUNT(*) > 0, 'energy_v32_{name}') AS check_passed FROM violations;")


def compile_plan(config, params, daily):
    validate(params, daily)
    delta = params['run_mode'] != 'full'
    nodes, producers = {}, {}
    for name, rule in config['nodes'].items():
        if rule.get('delta_only') and not delta:
            continue
        require(('check' in rule) != ('write' in rule), name)
        check = 'check' in rule
        path = rule['check' if check else 'write']
        if delta:
            path = rule.get('delta_write', path)
        if daily:
            path = rule.get('daily', path)
        source = (BASE / path).resolve()
        require(source.is_relative_to(BASE) and source.suffix == '.sql', path)
        sql = source.read_text().strip().replace('__MODE__', params['run_mode'])
        require(sql.count(';') == 1 and sql.endswith(';'), path)
        if check:
            sql = gate_sql(name, sql)
        else:
            match = WRITE.search(sql)
            require(match and match[1] not in producers, f'{name} 分区写入或唯一生产者错误')
            producers[match[1]] = name
        keys = sorted(set(PARAM.findall(sql)))
        require('bizdate' in keys and set(keys) <= params.keys(), f'{name} 参数缺失')
        needs = rule['needs'] + (rule.get('delta_needs', []) if delta else [])
        nodes[name] = dict(source=path, needs=needs, check=check, parameters=keys, sql=sql)

    graph = {n: item['needs'] for n, item in nodes.items()}
    order = list(TopologicalSorter(graph).static_order())
    require(set(order) == nodes.keys(), '未定义的上游')
    ancestors = {}
    for n in order:
        ancestors[n] = set(graph[n]).union(*(ancestors[p] for p in graph[n]))
        require(n == 'open_batch' or 'open_batch' in ancestors[n], n + ' 缺少入口检查')
    require(ancestors['ready'] == nodes.keys() - {'ready'}, '存在未纳入验收的节点')
    external = set(config['external_inputs'])
    if daily:
        external.add('ctl_energy_input')
    for n, item in nodes.items():
        inputs = re.findall(r'\b(?:FROM|JOIN)\s+((?:ods|dim|dwd|dws|ads|ctl)_\w+)', item['sql'], re.I)
        for table in set(inputs) - external:
            producer = producers.get(table)
            if table == 'ctl_energy_batch' or (delta and producer == n):
                continue
            if n == 'baseline' and table == 'dwd_energy_meter_event_version_di':
                require("FROM " + table + " WHERE pt='${prev_pt}'" in item['sql'], '基线分区错误')
                continue
            require(producer in ancestors[n], f'{n} 缺少 {table} 上游')
    return {key: nodes[key] for key in order}


def artifact(output):
    return {'artifactType': 'NodeOutput', 'data': output}


def build_spec(config, plan, params, bindings, daily):
    schedule = config['schedule']
    workflow = 'energy_v32_' + ('daily' if daily else params['run_mode'])
    names = {key: workflow + '_' + key for key in plan}
    outputs = {key: bindings['namespace'] + '.' + value for key, value in names.items()}
    upstream = list(config['external_inputs'])
    if daily:
        upstream.append('ctl_energy_input')
    roots = [bindings['inputs'][table] for table in upstream]
    require(all(roots) and not set(roots).intersection(outputs.values()), '外部依赖错误')
    nodes, flow = [], []
    cross = schedule['previous_cycle']
    for i, (key, item) in enumerate(plan.items(), 1):
        node_id = str(i)
        inputs = [outputs[k] for k in item['needs']] or list(dict.fromkeys(roots))
        deps = [{'type': 'Normal', 'output': x} for x in inputs]
        if daily and key == cross['node']:
            deps.append({'type': 'CrossCycleDependsOnOtherNode', 'output': outputs[cross['depends_on']]})
        flow.append({'nodeId': node_id, 'depends': deps})
        variables = []
        for k in item['parameters']:
            system = daily and k in schedule['daily_parameters']
            value = schedule['daily_parameters'][k] if system else str(params[k])
            variables.append(dict(artifactType='Variable', name=k, scope='NodeParameter',
                                  type='System' if system else 'Constant', value=value))
        nodes.append({
            'id': node_id, 'name': names[key], 'owner': bindings['owner'],
            'recurrence': 'Normal', 'instanceMode': schedule['instance_mode'],
            'rerunMode': 'Allowed', 'rerunTimes': schedule['automatic_retries'],
            'datasource': {'name': bindings['datasource'], 'type': 'odps'},
            'runtimeResource': {'resourceGroup': bindings['resource_group']},
            'script': {'path': bindings['folder'] + '/' + names[key], 'language': 'odps-sql',
                       'runtime': {'command': config['node_type']}, 'parameters': variables,
                       'content': item['sql']},
            'inputs': {'nodeOutputs': [artifact(x) for x in inputs]},
            'outputs': {'nodeOutputs': [artifact(outputs[key])]},
            'trigger': {'type': 'Scheduler', 'cron': schedule['cron'], 'timezone': schedule['timezone'],
                        'startTime': '1970-01-01 00:00:00', 'endTime': '9999-01-01 00:00:00', 'delaySeconds': 0}
        })
    kind = 'CycleWorkflow' if daily else 'ManualWorkflow'
    if not daily:
        for node in nodes:
            node['trigger'] = {'type': 'Manual'}
            del node['recurrence'], node['instanceMode']
    return {'version': '1.1.0', 'kind': kind,
            'spec': {'name': workflow, 'type': kind, 'owner': bindings['owner'], 'nodes': nodes, 'flow': flow}}


def render(sql, params):
    return PARAM.sub(lambda m: str(params[m[1]]), sql)


def main():
    parser = argparse.ArgumentParser(description='离线生成设备能耗 DataWorks 节点与依赖')
    parser.add_argument('profile', type=Path)
    parser.add_argument('--daily', action='store_true')
    parser.add_argument('--bindings', type=Path, default=CONFIG / 'bindings.example.json')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    config, params = read(CONFIG / 'workflow.json'), read(args.profile)
    plan = compile_plan(config, params, args.daily)
    spec = build_spec(config, plan, params, read(args.bindings), args.daily)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / 'flowspec.json').write_text(json.dumps(spec, indent=2, ensure_ascii=False) + '\n')
        for name, item in plan.items():
            (args.out / f'{name}.sql').write_text(item['sql'] + '\n')
    for name, node in plan.items():
        print(name, '<-', ','.join(node['needs']) or 'ODS', '|', node['source'], '|', ','.join(node['parameters']))


if __name__ == '__main__':
    main()
