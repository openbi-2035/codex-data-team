import argparse
import json
from pathlib import Path
from urllib.parse import quote

TASKS = Path(__file__).resolve().parents[2] / 'docs/codex-team/tasks'
START = '<!-- task-index:start -->'
END = '<!-- task-index:end -->'


def folders(root):
    base = root / 'general'
    if base.is_symlink():
        raise ValueError('通用任务根目录不能是符号链接')
    for path in sorted(base.iterdir()):
        if path.is_symlink() or path.name.startswith('.') or not path.is_dir():
            continue
        if any((path / name).is_symlink() for name in ('task.md', 'state.json', 'acceptance.md')):
            raise ValueError('任务入口不能指向其他目录')
        if (path / 'task.md').is_file():
            yield path
        elif (path / 'state.json').exists():
            raise ValueError(f'{path.name} 缺少任务卡')


def entries(root):
    for path in folders(root):
        record = path / 'state.json'
        state = json.loads(record.read_text()) if record.is_file() else {}
        if record.is_file() and state.get('task_id') != path.name:
            raise ValueError('任务 ID 与目录不一致')
        yield dict(task_id=path.name, entry=f'general/{path.name}/task.md', status=state.get('status', '待核实'),
                   stage=state.get('current_stage', ''), next_action=state.get('next_action', ''),
                   blockers=[item['id'] for item in state.get('blockers', [])])


def outputs(root):
    items = list(entries(root))
    readme = root / 'README.md'
    original = readme.read_text()
    if original.count(START) != 1 or original.count(END) != 1 or original.index(END) < original.index(START):
        raise ValueError('索引标记缺失或重复')
    rows = [START, '', '| 任务与入口 | 状态 | 当前阶段 | 阻塞项 | 下一步 |',
            '| --- | --- | --- | --- | --- |']
    for item in items:
        name = item['task_id']
        link = f"[{name}]({quote(item['entry'])})"
        cells = [link, item['status'], item['stage'], ', '.join(item['blockers']), item['next_action']]
        rows.append('| ' + ' | '.join(s.replace('|', '&#124;').replace('\n', ' ') for s in cells) + ' |')
    rows += ['', END]
    return {readme: original.split(START)[0] + '\n'.join(rows) + original.split(END)[1],
            root / 'task-index.json': json.dumps(items, ensure_ascii=False, indent=2) + '\n'}


def build(root, check):
    for path, content in outputs(root).items():
        if path.exists() and path.read_text() == content:
            continue
        if check:
            raise ValueError(f'索引需更新 {path.name}')
        path.write_text(content)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    build(TASKS, parser.parse_args().check)
    print('任务目录', len(list(entries(TASKS))))
