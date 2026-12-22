import argparse
import json
from graphlib import TopologicalSorter
from pathlib import Path

from build_task_index import TASKS, folders as task_folders
from validate_agents import require

SCHEMA = json.loads((TASKS.parent / 'task-state.schema.json').read_text())


def validate(value, rule, path):
    if '$ref' in rule:
        rule = SCHEMA['$defs'][rule['$ref'].split('/')[-1]]
    kind = rule['type']
    expected = {'string': str, 'object': dict, 'array': list, 'integer': int}[kind]
    require(type(value) is expected, path + ' 类型')
    if 'enum' in rule:
        require(value in rule['enum'], path + ' 枚举')
    if kind == 'object':
        require(set(rule.get('required', [])) <= value.keys(), path + ' 缺少必填字段')
        require(value.keys() <= rule['properties'].keys(), path + ' 未知字段')
        for key, item in value.items():
            validate(item, rule['properties'][key], path + '.' + key)
    elif kind == 'array':
        for i, item in enumerate(value):
            validate(item, rule['items'], f'{path}[{i}]')
    elif kind == 'string':
        require(len(value.strip()) >= rule.get('minLength', 0), path + ' 空值')
    elif kind == 'integer':
        require(value >= rule['minimum'], path + ' 版本')


def read_state(folder):
    require((folder / 'task.md').is_file(), '缺少任务卡')
    data = json.loads((folder / 'state.json').read_text())
    validate(data, SCHEMA, folder.name)
    require(data['task_id'] == folder.name, '任务 ID 不一致')
    ids = {issue['id'] for issue in data['blockers']}
    require(len(ids) == len(data['blockers']), '阻塞编号重复')
    if data['status'] == 'blocked':
        require(ids, '缺少阻塞项')
    done = data['status'] == 'completed'
    require(not (done and ids), '完成任务仍有阻塞')
    roles = data['roles']
    graph = {r: v.get('depends_on', []) for r, v in roles.items()}
    list(TopologicalSorter(graph).static_order())
    for role, item in roles.items():
        deps = graph[role]
        require(set(deps) <= roles.keys(), role + ' 依赖未登记')
        if item['status'] in ('running', 'completed'):
            require(all(roles[r]['status'] == 'completed' for r in deps), role + ' 前置未完成')
        status = item['status']
        refs = item.get('blockers', [])
        require(set(refs) <= ids and bool(refs) == (status == 'blocked'), role + ' 阻塞引用')
        if done:
            require(status in ('completed', 'skipped'), role + ' 尚未完成')
        if status == 'completed':
            require('output' in item, role + ' 缺少交付路径')
        if 'output' in item:
            target = (folder / item['output']).resolve()
            require(target.is_relative_to(folder.resolve()) and target.is_file(), role + ' 交付引用')
    if roles.get('quality', {}).get('status') == 'completed':
        require(data.get('artifact_version') and data.get('reviewed_version') == data['artifact_version'],
                '验收版本不一致，变更后需重新界定验收范围')
    if done and data['complexity'] in ('L2', 'L3'):
        require((folder / 'acceptance.md').is_file(), '缺少验收记录')
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume')
    args = parser.parse_args()
    folders = [p for p in task_folders(TASKS) if (p / 'state.json').is_file()]
    if args.resume:
        folders = [p for p in folders if p.name == args.resume]
        require(folders, '任务缺少状态记录')
    for folder in folders:
        state = read_state(folder)
        print(folder.name, state['status'], state['current_stage'], state['next_action'])
        if args.resume:
            print(json.dumps(state, ensure_ascii=False, indent=2))
    print('已校验状态文件', len(folders))
